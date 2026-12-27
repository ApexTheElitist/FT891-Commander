import json
from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFileDialog,
                               QFormLayout, QGroupBox, QHBoxLayout, QHeaderView,
                               QInputDialog, QLabel, QLineEdit, QMessageBox,
                               QPlainTextEdit, QPushButton, QSlider, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

import menus

SLIDERS = [("AF gain (speaker)", "AG0", 3, 0, 255), ("RF gain", "RG0", 3, 0, 30),
           ("Squelch", "SQ0", 3, 0, 100), ("Power (W)", "PC", 3, 5, 100),
           ("Mic gain", "MG", 3, 0, 100), ("NB level", "NL0", 3, 0, 10),
           ("NR level", "RL0", 2, 1, 15), ("Keyer WPM", "KS", 3, 4, 60)]
ONOFF = [("Off", "0"), ("On", "1")]
CHOICES = [("Preamp", "PA0", [("IPO", "0"), ("AMP", "1")]), ("Attenuator", "RA0", ONOFF),
           ("Noise blanker", "NB0", ONOFF), ("Noise reduction", "NR0", ONOFF),
           ("Auto notch", "BC0", ONOFF),
           ("AGC", "GT0", [("Off", "0"), ("Fast", "1"), ("Mid", "2"),
                           ("Slow", "3"), ("Auto", "4")]),
           ("Narrow", "NA0", ONOFF), ("Break-in", "BI", ONOFF),
           ("VOX", "VX", ONOFF), ("Split", "ST", ONOFF), ("Dial lock", "LK", ONOFF)]


class ControlsTab(QWidget):
    def __init__(self, radio, notify):
        super().__init__()
        self.radio, self.notify = radio, notify
        self.widgets = {}
        self.pending = {}
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.flush)

        levels = QGroupBox("Levels")
        lf = QFormLayout(levels)
        for label, cmd, digits, lo, hi in SLIDERS:
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(lo, hi)
            value = QLabel("-")
            value.setMinimumWidth(35)
            row = QHBoxLayout()
            row.addWidget(slider)
            row.addWidget(value)
            slider.valueChanged.connect(lambda v, w=value: w.setText(str(v)))
            slider.valueChanged.connect(
                lambda v, c=cmd, d=digits: self.queue(c, f"{v:0{d}d}"))
            lf.addRow(label, row)
            self.widgets[cmd] = slider

        switches = QGroupBox("Functions")
        sf = QFormLayout(switches)
        for label, cmd, options in CHOICES:
            box = QComboBox()
            for text, data in options:
                box.addItem(text, data)
            box.activated.connect(lambda _, c=cmd, b=box: self.queue(c, b.currentData()))
            sf.addRow(label, box)
            self.widgets[cmd] = box

        vfo = QGroupBox("VFO")
        vb = QHBoxLayout(vfo)
        for text, cmd in (("Swap A/B", "SV"), ("A to B", "AB"), ("B to A", "BA")):
            b = QPushButton(text)
            b.clicked.connect(lambda _, c=cmd: self.send(c))
            vb.addWidget(b)
        reread = QPushButton("Read from radio")
        reread.clicked.connect(self.refresh)
        vb.addWidget(reread)

        console = QGroupBox("CAT console (advanced)")
        cl = QVBoxLayout(console)
        self.entry = QLineEdit()
        self.entry.setPlaceholderText("Example: FA;")
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMaximumHeight(100)
        cl.addWidget(self.entry)
        cl.addWidget(self.output)
        self.entry.returnPressed.connect(self.raw)

        top = QHBoxLayout()
        top.addWidget(levels)
        top.addWidget(switches)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(vfo)
        layout.addWidget(console)
        layout.addStretch()

    def queue(self, cmd, value):
        self.pending[cmd] = cmd + value
        self.timer.start(120)

    def flush(self):
        for full in self.pending.values():
            self.send(full)
        self.pending.clear()

    def send(self, cmd):
        self.radio.submit(lambda: self.radio.write(cmd),
                          lambda _, e: self.notify(str(e)) if e else None)

    def refresh(self):
        def read():
            values = {}
            for cmd in self.widgets:
                try:
                    values[cmd] = self.radio.query(cmd)[len(cmd):]
                except Exception:
                    values[cmd] = None
            return values
        self.radio.long_tasks.run(read, self.show_values)

    def show_values(self, values, error):
        if error:
            self.notify(str(error))
            return
        for cmd, value in values.items():
            w = self.widgets[cmd]
            w.setEnabled(value is not None)
            if value is None:
                continue
            w.blockSignals(True)
            if isinstance(w, QSlider):
                try:
                    w.setValue(int(value))
                    w.parentWidget()
                except ValueError:
                    pass
            else:
                if cmd == "GT0" and value in ("5", "6"):
                    value = "4"
                index = w.findData(value[:1])
                if index >= 0:
                    w.setCurrentIndex(index)
            w.blockSignals(False)
        # Refresh labels without sending commands back to the radio.
        for cmd, w in self.widgets.items():
            if isinstance(w, QSlider):
                w.setToolTip(str(w.value()))

    def raw(self):
        cmd = self.entry.text().strip().rstrip(";").upper()
        if not cmd:
            return
        if cmd.startswith(("TX1", "TX2", "EX17", "MX1")):
            self.output.appendPlainText("Blocked: use the PTT/TUNE buttons; reset is not allowed.")
            return

        def job():
            with self.radio.lock:
                if not self.radio.ser:
                    raise RuntimeError("Radio is not connected")
                self.radio.ser.reset_input_buffer()
                self.radio.ser.write((cmd + ";").encode("ascii"))
                return self.radio.ser.read_until(b";").decode("ascii", "replace")
        self.radio.submit(job, lambda r, e: self.output.appendPlainText(
            f"> {cmd};  {e if e else (r or 'sent (no reply)')}"))
        self.entry.clear()


class MenuTab(QWidget):
    def __init__(self, radio, notify):
        super().__init__()
        self.radio, self.notify = radio, notify
        self.values = {}
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search menus")
        bar = QHBoxLayout()
        bar.addWidget(self.search, 1)
        self.buttons = []
        for text, fn in (("Read all menus", self.scan), ("Backup to file", self.backup),
                         ("Restore from file", self.restore),
                         ("Set up for SignaLink", self.signalink),
                         ("Use hand mic (SSB)", self.handmic)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            bar.addWidget(b)
            self.buttons.append(b)
        self.memories = QCheckBox("Also restore memory channels (experimental)")
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Menu", "Name", "Raw value", "Known values"])
        self.table.verticalHeader().hide()
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        layout = QVBoxLayout(self)
        note = QLabel("Double-click a row to change it. Values are raw CAT values; see Yaesu's "
                      "FT-891 CAT Operation Reference. Make a backup first.")
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addLayout(bar)
        layout.addWidget(self.memories)
        layout.addWidget(self.table)
        self.search.textChanged.connect(self.fill)
        self.table.cellDoubleClicked.connect(self.edit)

    def work(self, message, fn, cb):
        self.notify(message)
        for b in self.buttons:
            b.setEnabled(False)

        def done(result, error):
            for b in self.buttons:
                b.setEnabled(True)
            if error:
                self.notify(str(error))
                QMessageBox.warning(self, "Radio", str(error))
            else:
                cb(result)
        self.radio.long_tasks.run(fn, done)

    def scan(self):
        self.work("Reading menus...", self.radio.scan_menus, self.scanned)

    def scanned(self, values):
        self.values = values
        self.fill()
        self.notify(f"Read {len(values)} menu settings")

    def fill(self, *_):
        text = self.search.text().upper()
        rows = [(n, menus.NAMES.get(n, "(unlabelled)"), v, menus.HINTS.get(n, ""))
                for n, v in sorted(self.values.items())]
        rows = [r for r in rows if text in " ".join(r).upper()]
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                shown = f"{value[:2]}-{value[2:]}" if c == 0 else value
                item = QTableWidgetItem(shown)
                item.setData(Qt.ItemDataRole.UserRole, row[0])
                self.table.setItem(r, c, item)

    def edit(self, row, _):
        num = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        old = self.values[num]
        if num == "0506":
            QMessageBox.information(self, "CAT rate",
                                    "Change CAT RATE on the radio, then match it in Settings.")
            return
        new, ok = QInputDialog.getText(
            self, f"Menu {num[:2]}-{num[2:]}",
            f"{menus.NAMES.get(num, '')}\n{menus.HINTS.get(num, '')}\nRaw value:", text=old)
        if not ok or new == old:
            return
        if ";" in new or not new.isascii() or (len(new) != len(old) and not num.startswith("04")):
            QMessageBox.warning(self, "Value", f"The value must be {len(old)} characters.")
            return

        def done(_):
            self.values[num] = new
            self.fill()
            self.notify(f"Menu {num} saved")
        self.work("Writing menu...", lambda: self.radio.write_menu(num, new), done)

    def backup(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save backup", f"FT891_{datetime.now():%Y%m%d_%H%M}.json", "Backup (*.json)")
        if not path:
            return

        def done(data):
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            self.scanned(data["menus"])
            QMessageBox.information(self, "Backup", f"Saved {len(data['menus'])} menus and "
                                    f"{len(data['memories'])} memory channels.")
        self.work("Backing up radio...", self.radio.backup, done)

    def restore(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open backup", "", "Backup (*.json)")
        if not path or QMessageBox.question(
                self, "Restore", "Overwrite the radio's current settings?"
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Restore", str(exc))
            return
        memories = self.memories.isChecked()

        def done(problems):
            text = "Restore complete." if not problems else (
                f"Finished with {len(problems)} item(s) not restored:\n" + "\n".join(problems[:20]))
            QMessageBox.information(self, "Restore", text)
            self.scan()
        self.work("Restoring...", lambda: self.radio.restore(data, memories), done)

    def signalink(self):
        text = "\n".join(f"{n[:2]}-{n[2:]} {menus.NAMES[n]} = {v} ({menus.HINTS[n]})"
                         for n, v in menus.SIGNALINK_SETUP.items())
        if QMessageBox.question(
                self, "SignaLink setup", "This changes:\n\n" + text +
                "\n\nThe hand mic may not work until you switch back. Continue?"
        ) == QMessageBox.StandardButton.Yes:
            self.work("Configuring...", self.radio.setup_signalink, lambda _: self.scan())

    def handmic(self):
        self.work("Selecting hand mic...", lambda: self.radio.write_menu("1105", "0"),
                  lambda _: self.scan())