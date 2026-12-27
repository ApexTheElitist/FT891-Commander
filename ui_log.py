from datetime import datetime, timezone

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFileDialog,
                               QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                               QLineEdit, QMessageBox, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from bands import band_for, s_number, s_text
from logbook import parse_adif


class QuickLog(QGroupBox):
    submit = Signal(dict)

    def __init__(self, cfg, book):
        super().__init__("Log contact")
        self.cfg, self.book = cfg, book
        self.st = {"freq": 14250000, "mode": "USB", "power": 0}
        self.peak = 0
        self.started = None
        self.rst_edited = False
        self.setFixedWidth(270)

        self.mine = QLabel()
        self.mine.setWordWrap(True)
        self.call = QLineEdit()
        self.call.setStyleSheet("font-size:16pt; font-weight:bold;")
        self.before = QLabel()
        self.info = QLabel()
        self.mode = QComboBox()
        self.mode.addItems(["Auto", "SSB", "CW", "AM", "FM", "FT8", "FT4", "RTTY"])
        self.sent = QLineEdit("59")
        self.rcvd = QLineEdit("59")
        self.signal = QLabel("-")
        self.name, self.qth, self.state = QLineEdit(), QLineEdit(), QLineEdit()
        self.grid, self.park, self.comment = QLineEdit(), QLineEdit(), QLineEdit()

        form = QFormLayout(self)
        form.addRow(self.mine)
        for label, w in (("Their call", self.call), ("", self.before),
                         ("Radio", self.info), ("Mode", self.mode),
                         ("RST sent", self.sent), ("RST rcvd", self.rcvd),
                         ("Signal", self.signal), ("Name", self.name),
                         ("QTH", self.qth), ("State", self.state),
                         ("Grid", self.grid), ("POTA park", self.park),
                         ("Comment", self.comment)):
            form.addRow(label, w)
        log, clear = QPushButton("Log QSO"), QPushButton("Clear")
        row = QHBoxLayout()
        row.addWidget(log)
        row.addWidget(clear)
        form.addRow(row)

        log.clicked.connect(self.log)
        clear.clicked.connect(self.clear)
        self.call.textChanged.connect(self.call_changed)
        self.sent.textEdited.connect(lambda: setattr(self, "rst_edited", True))
        for w in (self.call, self.sent, self.rcvd, self.comment):
            w.returnPressed.connect(self.log)
        self.refresh_identity()

    def refresh_identity(self):
        c = self.cfg
        self.mine.setText(f"Station: {c['station_call'] or 'set in Settings'}\n"
                          f"Operator: {c['operator_call'] or c['station_call'] or '-'}"
                          f"   Grid: {c['grid'] or '-'}")

    def call_changed(self, text):
        call = text.strip().upper()
        if call and not self.started:
            self.started = datetime.now(timezone.utc)
        if not call:
            self.started = None
        n = self.book.worked(call) if len(call) >= 3 else 0
        self.before.setText(f"Worked before: {n}" if n else "")

    def update_state(self, st, peak):
        self.st, self.peak = st, peak
        self.info.setText(f"{st['freq'] / 1000:.3f} kHz {st['mode']}")
        self.signal.setText(s_text(peak))
        if not self.rst_edited:
            rst = f"5{s_number(peak)}"
            self.sent.setText(rst + "9" if st["mode"].startswith("CW") else rst)

    def prefill(self, call, park="", state=""):
        self.clear()
        self.call.setText(call)
        self.park.setText(park)
        self.state.setText(state)

    def clear(self):
        for w in (self.call, self.name, self.qth, self.state, self.grid,
                  self.park, self.comment):
            w.clear()
        self.rcvd.setText("599" if self.st["mode"].startswith("CW") else "59")
        self.rst_edited = False
        self.started = None

    def log(self):
        call = self.call.text().strip().upper()
        if not call:
            self.call.setFocus()
            return
        if not self.cfg["station_call"]:
            QMessageBox.warning(self, "Callsign needed",
                                "Enter your Station Callsign in Settings first.")
            return
        now = datetime.now(timezone.utc)
        start = self.started or now
        rig, mode, sub = self.st["mode"], self.mode.currentText(), ""
        if mode == "Auto":
            mode = ("SSB" if rig in ("USB", "LSB") else
                    "FT8" if rig.startswith("DATA") else rig.split("-")[0])
        if mode == "SSB" and rig in ("USB", "LSB"):
            sub = rig
        if mode == "FT4":
            mode, sub = "MFSK", "FT4"
        c, park, mine = self.cfg, self.park.text().strip().upper(), self.cfg["my_park"]
        self.submit.emit({
            "call": call, "qso_date": start.strftime("%Y%m%d"),
            "time_on": start.strftime("%H%M%S"), "time_off": now.strftime("%H%M%S"),
            "band": band_for(self.st["freq"]), "freq": f"{self.st['freq'] / 1e6:.6f}",
            "mode": mode, "submode": sub, "rst_sent": self.sent.text(),
            "rst_rcvd": self.rcvd.text(), "name": self.name.text(),
            "qth": self.qth.text(), "state": self.state.text().upper(),
            "gridsquare": self.grid.text().upper(), "comment": self.comment.text(),
            "station_callsign": c["station_call"],
            "operator": c["operator_call"] or c["station_call"],
            "my_gridsquare": c["grid"], "sig": "POTA" if park else "",
            "sig_info": park, "my_sig": "POTA" if mine else "", "my_sig_info": mine,
            "tx_pwr": str(self.st.get("power") or ""), "smeter": s_text(self.peak)})
        self.clear()
        self.call.setFocus()


class LogTab(QWidget):
    upload = Signal(list)
    COLS = ["qso_date", "time_on", "call", "band", "freq", "mode", "submode",
            "rst_sent", "rst_rcvd", "smeter", "name", "qth", "state",
            "gridsquare", "sig_info", "comment", "station_callsign", "operator"]

    def __init__(self, book):
        super().__init__()
        self.book = book
        self.loading = False
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search logbook")
        bar = QHBoxLayout()
        bar.addWidget(self.search, 1)
        for text, fn in (("Export ADIF", self.export), ("Import ADIF", self.import_),
                         ("Upload unsent to QRZ", self.send), ("Delete selected", self.delete)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            bar.addWidget(b)
        self.table = QTableWidget(0, len(self.COLS) + 1)
        self.table.setHorizontalHeaderLabels(
            [c.replace("_", " ").title() for c in self.COLS] + ["QRZ"])
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.count = QLabel()
        layout = QVBoxLayout(self)
        layout.addLayout(bar)
        layout.addWidget(self.table)
        layout.addWidget(self.count)
        self.search.textChanged.connect(self.reload)
        self.table.itemChanged.connect(self.edited)
        self.reload()

    def reload(self, *_):
        self.loading = True
        text = self.search.text().upper()
        rows = [q for q in self.book.all()
                if text in " ".join(str(q[c] or "") for c in self.COLS).upper()]
        self.table.setRowCount(len(rows))
        for r, q in enumerate(rows):
            for c, name in enumerate(self.COLS):
                item = QTableWidgetItem(str(q[name] or ""))
                item.setData(Qt.ItemDataRole.UserRole, q["id"])
                self.table.setItem(r, c, item)
            sent = QTableWidgetItem("Yes" if q["qrz"] else "")
            sent.setFlags(sent.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(r, len(self.COLS), sent)
        self.count.setText(f"{len(rows)} contacts. Double-click a cell to edit it.")
        self.loading = False

    def edited(self, item):
        if not self.loading and item.column() < len(self.COLS):
            self.book.update(item.data(Qt.ItemDataRole.UserRole),
                             self.COLS[item.column()], item.text().strip())

    def export(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export logbook", "ft891_log.adi",
                                              "ADIF (*.adi)")
        if path:
            n = self.book.export(path)
            QMessageBox.information(self, "Export", f"Exported {n} contacts.")

    def import_(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import ADIF", "",
                                              "ADIF (*.adi *.adif)")
        if path:
            with open(path, encoding="utf-8", errors="replace") as f:
                records = parse_adif(f.read())
            added = sum(self.book.add(q) is not None for q in records)
            self.reload()
            QMessageBox.information(self, "Import",
                                    f"Added {added}; skipped {len(records) - added} duplicates.")

    def send(self):
        self.upload.emit([q for q in self.book.all() if not q["qrz"]])

    def delete(self):
        rows = {i.row() for i in self.table.selectedIndexes()}
        ids = [self.table.item(r, 0).data(Qt.ItemDataRole.UserRole) for r in rows]
        if ids and QMessageBox.question(
                self, "Delete", f"Delete {len(ids)} contact(s)?"
        ) == QMessageBox.StandardButton.Yes:
            for qid in ids:
                self.book.delete(qid)
            self.reload()