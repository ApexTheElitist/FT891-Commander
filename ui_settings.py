from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QGroupBox,
                               QHBoxLayout, QLineEdit, QMessageBox, QPushButton,
                               QScrollArea, QSpinBox, QVBoxLayout, QWidget)
from serial.tools import list_ports

import audio
from bands import grid_to_latlon
from themes import THEMES


class SettingsTab(QScrollArea):
    saved = Signal()

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.w = {}
        self.setWidgetResizable(True)
        body = QWidget()
        self.setWidget(body)
        columns = QHBoxLayout(body)
        left, right = QVBoxLayout(), QVBoxLayout()
        columns.addLayout(left)
        columns.addLayout(right)

        f = self.group(left, "Station")
        self.line(f, "station_call", "Station callsign")
        self.line(f, "operator_call", "Operator callsign")
        self.line(f, "grid", "Grid square")
        self.line(f, "my_park", "My POTA park (if activating)")

        f = self.group(left, "Radio")
        self.combo(f, "port", "CAT port (Enhanced COM)", [], editable=True)
        self.combo(f, "baud", "Baud rate", ["4800", "9600", "19200", "38400"])
        self.combo(f, "stopbits", "Stop bits", ["1", "2"])
        self.check(f, "auto_connect", "Connect at startup")
        self.spin(f, "tx_limit", "Maximum transmit (seconds)", 10, 600)
        self.spin(f, "tune_watts", "Tune power (watts)", 5, 25)
        self.spin(f, "tune_seconds", "Maximum tune (seconds)", 5, 60)

        f = self.group(left, "Appearance")
        self.combo(f, "theme", "Theme", list(THEMES))

        f = self.group(right, "Audio")
        self.combo(f, "mic", "My microphone", [])
        self.combo(f, "headphones", "My headphones", [])
        self.combo(f, "radio_in", "From radio (SignaLink input)", [])
        self.combo(f, "radio_out", "To radio (SignaLink output)", [])
        self.spin(f, "mic_gain", "Microphone gain %", 0, 400)
        self.spin(f, "rx_gain", "Headphone gain %", 0, 400)
        rescan = QPushButton("Refresh ports and audio devices")
        rescan.clicked.connect(self.load_devices)
        f.addRow(rescan)

        f = self.group(right, "QRZ Logbook")
        key = self.line(f, "qrz_key", "API key")
        key.setEchoMode(QLineEdit.EchoMode.Password)
        self.check(f, "qrz_auto", "Upload each contact automatically")

        f = self.group(right, "WSJT-X (restart app after port changes)")
        self.line(f, "wsjtx_path", "Program path")
        self.spin(f, "wsjtx_udp", "UDP port", 1024, 65535)
        self.spin(f, "rig_port", "Rig sharing port", 1024, 65535)

        save = QPushButton("Save settings")
        save.clicked.connect(self.save)
        right.addWidget(save)
        left.addStretch()
        right.addStretch()
        self.load_devices()

    def group(self, column, title):
        box = QGroupBox(title)
        column.addWidget(box)
        return QFormLayout(box)

    def line(self, form, key, label):
        w = QLineEdit(str(self.cfg[key]))
        form.addRow(label, w)
        self.w[key] = w
        return w

    def spin(self, form, key, label, lo, hi):
        w = QSpinBox()
        w.setRange(lo, hi)
        w.setValue(int(self.cfg[key]))
        form.addRow(label, w)
        self.w[key] = w

    def check(self, form, key, label):
        w = QCheckBox(label)
        w.setChecked(bool(self.cfg[key]))
        form.addRow(w)
        self.w[key] = w

    def combo(self, form, key, label, items, editable=False):
        w = QComboBox()
        w.setEditable(editable)
        w.addItems(items)
        w.setCurrentText(str(self.cfg[key]))
        form.addRow(label, w)
        self.w[key] = w

    def load_devices(self):
        port = self.w["port"]
        current = port.currentText() or self.cfg["port"]
        port.clear()
        for p in list_ports.comports():
            port.addItem(f"{p.device} - {p.description}")
        match = next((port.itemText(i) for i in range(port.count())
                      if port.itemText(i).split(" - ")[0] == current.split(" - ")[0]), current)
        port.setCurrentText(match)
        try:
            ins, outs = list(audio.devices("input")), list(audio.devices("output"))
        except Exception as exc:
            QMessageBox.warning(self, "Audio", str(exc))
            return
        for key, names in (("mic", ins), ("radio_in", ins),
                           ("headphones", outs), ("radio_out", outs)):
            w = self.w[key]
            chosen = w.currentText() or self.cfg[key]
            if not chosen and key.startswith("radio"):
                chosen = next((n for n in names if "USB Audio CODEC" in n), "")
            w.clear()
            w.addItems([""] + names)
            w.setCurrentText(chosen)

    def save(self):
        grid = self.w["grid"].text().strip()
        if grid and not grid_to_latlon(grid):
            QMessageBox.warning(self, "Grid", "Enter a grid such as EM12 or EM12ab.")
            return
        for key, w in self.w.items():
            if isinstance(w, QSpinBox):
                self.cfg[key] = w.value()
            elif isinstance(w, QCheckBox):
                self.cfg[key] = w.isChecked()
            elif isinstance(w, QComboBox):
                self.cfg[key] = w.currentText()
            else:
                self.cfg[key] = w.text().strip()
        self.cfg["port"] = self.cfg["port"].split(" - ")[0].strip()
        self.cfg["baud"] = int(self.cfg["baud"])
        self.cfg["stopbits"] = int(self.cfg["stopbits"])
        for key in ("station_call", "operator_call", "my_park", "grid"):
            self.cfg[key] = self.cfg[key].upper()
        self.cfg.save()
        self.saved.emit()