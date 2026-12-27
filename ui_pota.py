from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from bands import BANDS, band_for
from services import pota_spots


class PotaTab(QWidget):
    chosen = Signal(dict)
    updated = Signal(list)
    COLS = ["UTC", "Activator", "kHz", "Band", "Mode", "Park", "Park name",
            "Location", "Comments"]

    def __init__(self, tasks):
        super().__init__()
        self.tasks = tasks
        self.spots = []
        self.band = QComboBox()
        self.band.addItems(["All bands"] + [b[0] for b in BANDS])
        self.mode = QComboBox()
        self.mode.addItems(["All modes", "SSB", "CW", "FT8", "FT4"])
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search call, park or state")
        refresh = QPushButton("Refresh")
        self.status = QLabel()
        bar = QHBoxLayout()
        for w in (self.band, self.mode, self.search, refresh, self.status):
            bar.addWidget(w)

        self.table = QTableWidget(0, len(self.COLS))
        self.table.setHorizontalHeaderLabels(self.COLS)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(
            6, QHeaderView.ResizeMode.Stretch)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Click a spot to tune the radio and fill in the log."))
        layout.addLayout(bar)
        layout.addWidget(self.table)

        refresh.clicked.connect(self.refresh)
        self.band.currentTextChanged.connect(self.fill)
        self.mode.currentTextChanged.connect(self.fill)
        self.search.textChanged.connect(self.fill)
        self.table.cellClicked.connect(self.pick)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(60000)
        self.refresh()

    def refresh(self):
        self.status.setText("Updating...")
        self.tasks.run(pota_spots, self.loaded)

    def loaded(self, spots, error):
        if error:
            self.status.setText(f"POTA unavailable: {error}")
            return
        self.spots = []
        for s in spots:
            try:
                s["hz"] = round(float(s.get("frequency")) * 1000)
            except (TypeError, ValueError):
                continue
            self.spots.append(s)
        self.fill()
        self.updated.emit(self.spots)

    def fill(self, *_):
        text = self.search.text().upper()
        rows = []
        for s in self.spots:
            band = band_for(s["hz"])
            mode = (s.get("mode") or "").upper()
            values = [(s.get("spotTime") or "")[11:16], s.get("activator") or "",
                      f"{s['hz'] / 1000:g}", band, mode, s.get("reference") or "",
                      s.get("name") or s.get("parkName") or "",
                      s.get("locationDesc") or "", s.get("comments") or ""]
            if self.band.currentIndex() and band != self.band.currentText():
                continue
            wanted = self.mode.currentText()
            if self.mode.currentIndex() and mode != wanted and not (
                    wanted == "SSB" and mode in ("USB", "LSB")):
                continue
            if text and text not in " ".join(values).upper():
                continue
            rows.append((s, values))
        self.table.setRowCount(len(rows))
        for r, (spot, values) in enumerate(rows):
            for c, value in enumerate(values):
                item = QTableWidgetItem(value)
                if c == 0:
                    item.setData(Qt.ItemDataRole.UserRole, spot)
                self.table.setItem(r, c, item)
        self.status.setText(f"{len(rows)} spots")

    def pick(self, row, _):
        self.chosen.emit(self.table.item(row, 0).data(Qt.ItemDataRole.UserRole))