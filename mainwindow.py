import os
import time
from collections import deque
from datetime import datetime, timezone

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import (QCheckBox, QComboBox, QGridLayout, QHBoxLayout,
                               QLabel, QMainWindow, QMessageBox, QProgressBar,
                               QPushButton, QTabWidget, QVBoxLayout, QWidget)

from audio import AudioEngine
from bands import BANDS, band_for, radio_mode, sideband
from config import Config
from logbook import Logbook, parse_adif
from radio import MODE_CODES, Radio
from rigserver import RigServer
from services import qrz_upload
from tasks import Tasks
from themes import accent, qss
from ui_digital import DigitalTab
from ui_help import HelpTab
from ui_log import LogTab, QuickLog
from ui_pota import PotaTab
from ui_radio import ControlsTab, MenuTab
from ui_settings import SettingsTab
from ui_waterfall import WaterfallTab
from widgets import FreqDisplay, SMeter
from wsjtx import WsjtxLink


class MainWindow(QMainWindow):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.cfg = Config()
        self.book = Logbook()
        self.tasks = Tasks()
        self.radio = Radio()
        self.radio.tx_limit = self.cfg["tx_limit"]
        self.audio = AudioEngine()
        self.wsjtx = WsjtxLink(self.cfg["wsjtx_udp"])
        self.server = None
        self.connected = False
        self.want_tx = False
        self.key_held = False
        self.voice_wanted = False
        self.st = dict(self.radio.s)
        self.signals = deque()
        self.setWindowTitle("FT-891 Commander")
        self.resize(1400, 880)

        # Custom window icon (taskbar + title bar)
        icon_path = os.path.join(os.path.dirname(__file__), "images", "ft891_commander.ico")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        self.waterfall = WaterfallTab(self.cfg)
        self.pota = PotaTab(self.tasks)
        self.logtab = LogTab(self.book)
        self.digital = DigitalTab(self.cfg, self.wsjtx)
        self.controls = ControlsTab(self.radio, self.notify)
        self.menus = MenuTab(self.radio, self.notify)
        self.settings = SettingsTab(self.cfg)
        self.quick = QuickLog(self.cfg, self.book)

        tabs = QTabWidget()
        for widget, name in ((self.waterfall, "Waterfall"), (self.pota, "POTA"),
                             (self.logtab, "Logbook"), (self.digital, "Digital && Map"),
                             (self.controls, "Radio Controls"), (self.menus, "Radio Menus"),
                             (self.settings, "Settings"), (HelpTab(), "Help")):
            tabs.addTab(widget, name)
        body = QHBoxLayout()
        body.addWidget(tabs, 1)
        body.addWidget(self.quick)
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.addLayout(self.build_header())
        layout.addLayout(self.build_bands())
        layout.addLayout(body, 1)
        self.setCentralWidget(root)

        self.radio.state.connect(self.on_state)
        self.radio.link.connect(self.on_link)
        self.radio.notice.connect(self.notify)
        self.waterfall.tuned.connect(self.tune)
        self.pota.chosen.connect(self.on_spot)
        self.pota.updated.connect(self.digital.set_pota)
        self.quick.submit.connect(self.save_qso)
        self.logtab.upload.connect(self.upload)
        self.wsjtx.logged.connect(self.on_wsjtx_log)
        self.settings.saved.connect(self.on_settings)

        self.clock = QTimer(self)
        self.clock.timeout.connect(self.tick)
        self.clock.start(200)
        app.installEventFilter(self)
        app.applicationStateChanged.connect(self.on_app_state)
        self.apply_theme()
        try:
            self.server = RigServer(self.radio, self.cfg["rig_port"])
        except OSError as exc:
            self.notify(f"WSJT-X rig sharing unavailable: {exc}")
        if self.cfg["auto_connect"]:
            self.toggle_connection()

    # ---------- layout ----------
    def build_header(self):
        self.freq = FreqDisplay()
        self.freq.tuned.connect(self.tune)
        self.mode = QComboBox()
        self.mode.addItems(list(MODE_CODES))
        self.mode.setCurrentText("USB")
        self.mode.activated.connect(self.choose_mode)
        self.meter = SMeter()
        self.connect_btn = QPushButton("Connect")
        self.connect_btn.clicked.connect(self.toggle_connection)
        self.audio_btn = QPushButton("Start voice audio")
        self.audio_btn.clicked.connect(self.toggle_audio)
        self.ptt = QPushButton("PTT")
        self.ptt.setObjectName("ptt")
        self.ptt.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.ptt.pressed.connect(self.ptt_down)
        self.ptt.released.connect(self.ptt_up)
        self.latch = QCheckBox("Latch")
        self.tune_btn = QPushButton("TUNE")
        self.tune_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tune_btn.clicked.connect(self.toggle_tune)

        bars = QGridLayout()
        self.bars = {}
        for i, (key, label) in enumerate((("po", "Power"), ("swr", "SWR"), ("alc", "ALC"),
                                          ("mic", "Mic"), ("rx", "RX audio"))):
            bar = QProgressBar()
            bar.setRange(0, 100 if key in ("mic", "rx") else 255)
            bar.setTextVisible(False)
            bar.setFixedWidth(110)
            bars.addWidget(QLabel(label), i % 3, i // 3 * 2)
            bars.addWidget(bar, i % 3, i // 3 * 2 + 1)
            self.bars[key] = bar

        self.time = QLabel()
        self.time.setStyleSheet("font-size:12pt; font-weight:bold;")
        head = QHBoxLayout()
        head.addWidget(self.freq)
        head.addWidget(self.mode)
        head.addWidget(self.meter)
        head.addLayout(bars)
        col = QVBoxLayout()
        col.addWidget(self.connect_btn)
        col.addWidget(self.audio_btn)
        head.addLayout(col)
        head.addWidget(self.ptt)
        col = QVBoxLayout()
        col.addWidget(self.latch)
        col.addWidget(self.tune_btn)
        head.addLayout(col)
        head.addStretch()
        head.addWidget(self.time)
        return head

    def build_bands(self):
        row = QHBoxLayout()
        self.band_buttons = {}
        for name, _, _, default, _ in BANDS:
            b = QPushButton(name)
            b.setCheckable(True)
            b.clicked.connect(lambda _, hz=default: self.tune(hz, sideband(hz)))
            row.addWidget(b)
            self.band_buttons[name] = b
        return row

    def apply_theme(self):
        self.app.setStyleSheet(qss(self.cfg["theme"]))
        color = QColor(accent(self.cfg["theme"]))
        for w in (self.freq, self.meter):
            w.color = color
            w.update()

    def notify(self, text):
        self.statusBar().showMessage(text, 12000)

    def error_only(self, _, error):
        if error:
            self.notify(str(error))

    # ---------- radio ----------
    def toggle_connection(self):
        if self.connected:
            self.set_ptt(False)
            self.radio.submit(self.radio.disconnect_port)
        else:
            c = self.cfg
            self.connect_btn.setEnabled(False)
            self.notify(f"Connecting to {c['port']}...")
            self.radio.submit(lambda: self.radio.connect_port(
                c["port"], c["baud"], c["stopbits"]), self.error_only)

    def on_link(self, ok, text):
        self.connected = ok
        self.connect_btn.setEnabled(True)
        self.connect_btn.setText("Disconnect" if ok else "Connect")
        self.notify(text)
        if ok:
            self.controls.refresh()
        else:
            self.want_tx = False
            self.audio.transmit(False)
            self.show_tx(False, False)

    def on_state(self, st):
        previous, self.st = self.st, st
        self.freq.set_hz(st["freq"])
        if not self.mode.view().isVisible() and not st["tuning"]:
            self.mode.setCurrentText(st["mode"])
        if st["tx"]:
            for key in ("po", "swr", "alc"):
                self.bars[key].setValue(st[key])
        else:
            self.meter.set_raw(st["smeter"])
            now = time.monotonic()
            self.signals.append((now, st["smeter"]))
            while self.signals and self.signals[0][0] < now - 15:
                self.signals.popleft()
            for key in ("po", "swr", "alc"):
                self.bars[key].setValue(0)
            if previous["tx"] and self.want_tx:
                self.want_tx = False   # radio or timer ended the transmission
                self.audio.transmit(False)
        self.audio.mute_rx(st["tx"])
        self.show_tx(st["tx"], st["tuning"])
        if not st["tuning"]:
            self.waterfall.set_rig(st["freq"], st["mode"])
            peak = max((s for _, s in self.signals), default=0)
            self.quick.update_state(st, peak)
        band = band_for(st["freq"])
        for name, b in self.band_buttons.items():
            b.setChecked(name == band)
        if st["mode"].startswith("DATA") and self.audio.running:
            self.audio.stop()
            self.notify("Voice audio paused for digital mode")
        elif (previous["mode"].startswith("DATA") and not st["mode"].startswith("DATA")
              and self.voice_wanted and not st["tuning"]):
            self.start_audio()

    def show_tx(self, tx, tuning):
        for button, live in ((self.ptt, tx and not tuning), (self.tune_btn, tuning)):
            if button.property("live") != live:
                button.setProperty("live", live)
                button.style().unpolish(button)
                button.style().polish(button)
        self.ptt.setText("ON AIR" if tx and not tuning else "PTT")
        self.tune_btn.setText("STOP TUNE" if tuning else "TUNE")

    def tune(self, hz, mode=None):
        if not self.connected or self.st["tx"] or self.st["tuning"]:
            return
        hz = int(hz)
        if not 30000 <= hz <= 56000000:
            return
        current = self.st["mode"]
        if (mode is None and current in ("USB", "LSB")
                and band_for(hz) != band_for(self.st["freq"])):
            mode = sideband(hz)
        if mode and mode != current:
            self.radio.submit(lambda: self.radio.set_mode(mode), self.error_only)
        self.radio.set_freq(hz)
        self.freq.set_hz(hz)
        self.signals.clear()

    def choose_mode(self, _):
        mode = self.mode.currentText()
        if self.connected and not self.st["tx"]:
            self.radio.submit(lambda: self.radio.set_mode(mode), self.error_only)

    def ptt_down(self):
        self.set_ptt(not self.want_tx if self.latch.isChecked() else True)

    def ptt_up(self):
        if not self.latch.isChecked():
            self.set_ptt(False)

    def set_ptt(self, on):
        if on:
            if not self.connected or self.st["tuning"] or self.want_tx:
                return
            if self.st["mode"] in ("USB", "LSB", "AM", "FM") and not self.audio.running:
                self.notify("Start voice audio before transmitting")
                return
            self.want_tx = True

            def keyed(_, error):
                if error:
                    self.want_tx = False
                    self.notify(str(error))
                elif self.want_tx:
                    self.audio.mute_rx(True)
                    self.audio.transmit(True)
            self.radio.submit(lambda: self.radio.key(True), keyed)
        elif self.want_tx:
            self.want_tx = False
            self.audio.transmit(False)
            self.radio.submit(self.radio.unkey, self.error_only)

    def toggle_tune(self):
        if not self.connected:
            self.notify("Connect to the radio first")
        elif self.st["tuning"]:
            self.radio.submit(self.radio.unkey, self.error_only)
        elif not self.st["tx"]:
            c = self.cfg
            self.notify(f"Tuning at {c['tune_watts']} W. Press Tune on the AT-100ProII now.")
            self.radio.submit(lambda: self.radio.tune_start(
                c["tune_watts"], c["tune_seconds"]), self.error_only)

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease) and event.key() == Qt.Key.Key_F12:
            if not event.isAutoRepeat():
                down = kind == QEvent.Type.KeyPress
                if down != self.key_held:
                    self.key_held = down
                    self.set_ptt(down)
            return True
        return super().eventFilter(obj, event)

    def on_app_state(self, state):
        if state != Qt.ApplicationState.ApplicationActive and self.key_held:
            self.key_held = False
            self.set_ptt(False)

    # ---------- audio ----------
    def toggle_audio(self):
        if self.voice_wanted:
            self.voice_wanted = False
            self.set_ptt(False)
            self.audio.stop()
        else:
            self.voice_wanted = True
            if self.st["mode"].startswith("DATA"):
                self.notify("Voice audio will start when you leave digital mode")
            else:
                self.start_audio()
        self.audio_btn.setText("Stop voice audio" if self.voice_wanted else "Start voice audio")

    def start_audio(self):
        try:
            self.audio.start(self.cfg)
            self.notify("Voice audio running")
        except Exception as exc:
            self.voice_wanted = False
            self.audio_btn.setText("Start voice audio")
            QMessageBox.warning(self, "Audio", str(exc))

    # ---------- logging ----------
    def on_spot(self, spot):
        hz = spot["hz"]
        self.tune(hz, radio_mode(spot.get("mode"), hz))
        location = spot.get("locationDesc") or ""
        state = location[3:] if location.startswith("US-") and "," not in location else ""
        self.quick.prefill(spot.get("activator") or "", spot.get("reference") or "", state)
        if not self.connected:
            self.notify("Call filled in. Connect the radio to tune spots.")

    def save_qso(self, q):
        qid = self.book.add(q)
        if qid is None:
            self.notify("Duplicate contact was not added")
            return
        self.logtab.reload()
        self.notify(f"Logged {q['call']}")
        if self.cfg["qrz_auto"]:
            self.upload([self.book.get(qid)])

    def on_wsjtx_log(self, text):
        for q in parse_adif(text):
            q.setdefault("station_callsign", self.cfg["station_call"])
            q.setdefault("operator", self.cfg["operator_call"] or self.cfg["station_call"])
            q.setdefault("my_gridsquare", self.cfg["grid"])
            if self.cfg["my_park"]:
                q.update(my_sig="POTA", my_sig_info=self.cfg["my_park"])
            self.save_qso(q)

    def upload(self, qsos):
        if not qsos:
            self.notify("Nothing to upload")
            return
        key = self.cfg["qrz_key"]

        def job():
            sent = []
            for q in qsos:
                try:
                    qrz_upload(key, q)
                    sent.append(q["id"])
                except Exception as exc:
                    return sent, f"{q['call']}: {exc}"
            return sent, ""

        def done(result, error):
            sent, problem = result if result else ([], str(error))
            for qid in sent:
                self.book.mark_qrz(qid)
            self.logtab.reload()
            self.notify(f"QRZ: {len(sent)} uploaded. {problem}")
        self.tasks.run(job, done)

    # ---------- misc ----------
    def on_settings(self):
        self.radio.tx_limit = self.cfg["tx_limit"]
        self.apply_theme()
        self.quick.refresh_identity()
        self.digital.set_home()
        if self.audio.running and not self.st["tx"]:
            self.start_audio()
        self.notify("Settings saved. Reconnect if you changed the port or baud rate.")

    def tick(self):
        utc = datetime.now(timezone.utc)
        self.time.setText(f"UTC  {utc:%H:%M:%S}\nLocal {datetime.now():%H:%M:%S}\n{utc:%Y-%m-%d}")
        for key, link in (("mic", self.audio.tx), ("rx", self.audio.rx)):
            self.bars[key].setValue(int(min(1, link.level) * 100) if link else 0)

    def closeEvent(self, event):
        self.app.removeEventFilter(self)
        self.audio.stop()
        self.radio.disconnect_port()   # also returns the radio to receive
        if self.server:
            self.server.close()
        self.cfg.save()
        for t in (self.tasks, self.radio.tasks, self.radio.long_tasks):
            t.shutdown()
        event.accept()