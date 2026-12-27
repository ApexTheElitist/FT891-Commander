from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QInputDialog, QWidget

from bands import raw_to_db, s_text


class FreqDisplay(QWidget):
    """Scroll over a digit to tune; double-click to type a frequency."""
    tuned = Signal(int)
    STEPS = [100000000, 10000000, 1000000, 0, 100000, 10000, 1000, 0, 100, 10, 1]

    def __init__(self):
        super().__init__()
        self.hz = 14250000
        self.color = QColor("#35b6ff")
        self.setMinimumSize(330, 62)
        self.setToolTip("Scroll over a digit to tune. Double-click to type kHz.")

    def set_hz(self, hz):
        if hz != self.hz:
            self.hz = hz
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setFont(QFont("Consolas", 32, QFont.Weight.Bold))
        p.setPen(self.color)
        text = f"{self.hz // 1000000:03d}.{self.hz // 1000 % 1000:03d}.{self.hz % 1000:03d}"
        w = self.width() / len(text)
        for i, ch in enumerate(text):
            p.drawText(QRectF(i * w, 0, w, self.height()),
                       Qt.AlignmentFlag.AlignCenter, ch)

    def wheelEvent(self, event):
        index = int(event.position().x() / (self.width() / len(self.STEPS)))
        step = self.STEPS[max(0, min(index, len(self.STEPS) - 1))]
        if step and event.angleDelta().y():
            self.tuned.emit(self.hz + (step if event.angleDelta().y() > 0 else -step))

    def mouseDoubleClickEvent(self, _):
        khz, ok = QInputDialog.getDouble(self, "Frequency", "Frequency in kHz:",
                                         self.hz / 1000, 30, 56000, 3)
        if ok:
            self.tuned.emit(round(khz * 1000))


class SMeter(QWidget):
    def __init__(self):
        super().__init__()
        self.raw = 0
        self.color = QColor("#35b6ff")
        self.setMinimumSize(230, 48)

    def set_raw(self, raw):
        self.raw = raw
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        w = self.width() - 70
        p.fillRect(0, 22, w, 16, QColor(128, 128, 128, 60))
        fraction = (raw_to_db(self.raw) + 54) / 114
        s9 = int(w * 54 / 114)
        fill = int(w * fraction)
        p.fillRect(0, 22, min(fill, s9), 16, self.color)
        if fill > s9:
            p.fillRect(s9, 22, fill - s9, 16, QColor("#ff5050"))
        p.setPen(self.palette().text().color())
        p.setFont(QFont("Segoe UI", 8))
        for db, label in ((-48, "1"), (-36, "3"), (-24, "5"), (-12, "7"),
                          (0, "9"), (20, "+20"), (40, "+40")):
            p.drawText(int(w * (db + 54) / 114) - 6, 15, label)
        p.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        p.drawText(w + 6, 37, s_text(self.raw))