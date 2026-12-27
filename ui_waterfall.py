import os
import time

from PySide6.QtCore import QTimer, QUrl, Signal
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QLineEdit, QPushButton,
                               QVBoxLayout, QWidget)

from bands import band_for, zoom_for

# Help Chromium enable WebGL (important for KiwiSDR waterfall)
os.environ.setdefault(
    "QTWEBENGINE_CHROMIUM_FLAGS",
    "--enable-webgl --ignore-gpu-blocklist --enable-gpu-rasterization --enable-native-gpu-memory-buffers"
)

READ_JS = """(function(){try{
  var f = Number(freq_displayed_Hz);
  return (isFinite(f) && f > 0) ? f : null;
}catch(e){return null;}})()"""

KIWI_MODES = {"LSB": "lsb", "DATA-L": "lsb", "CW-U": "cw", "CW-L": "cw",
              "AM": "am", "AM-N": "am", "FM": "nbfm", "FM-N": "nbfm"}


class Page(QWebEnginePage):
    def createWindow(self, _):
        return self  # open directory links in this view


class WaterfallTab(QWidget):
    tuned = Signal(int)

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.rig = 14250000
        self.mode = "USB"
        self.pushed = None
        self.pushed_band = ""
        self.last_sdr = None
        self.ignore_until = 0

        self.url = QLineEdit(cfg["sdr_url"])
        go = QPushButton("Load")
        find = QPushButton("Find a receiver")
        save = QPushButton("Use current page")
        self.follow = QCheckBox("Follow radio")
        self.follow.setChecked(True)
        self.click = QCheckBox("Click tunes radio")
        self.click.setChecked(True)
        self.sound = QCheckBox("Web SDR audio")

        bar = QHBoxLayout()
        bar.addWidget(self.url, 1)
        for w in (go, find, save, self.follow, self.click, self.sound):
            bar.addWidget(w)

        self.view = QWebEngineView()
        self.page = Page(self.view)
        self.view.setPage(self.page)

        # --- Critical settings for waterfall / WebGL ---
        settings = self.page.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.AllowRunningInsecureContent, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture, False)
        settings.setAttribute(QWebEngineSettings.WebAttribute.WebGLEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.Accelerated2dCanvasEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.PluginsEnabled, True)

        self.page.setAudioMuted(True)

        layout = QVBoxLayout(self)
        layout.addLayout(bar)
        layout.addWidget(self.view, 1)

        go.clicked.connect(self.load)
        self.url.returnPressed.connect(self.load)
        find.clicked.connect(
            lambda: self.view.load(QUrl("http://kiwisdr.com/.public/")))
        save.clicked.connect(self.save_current)
        self.sound.toggled.connect(lambda on: self.page.setAudioMuted(not on))
        self.page.loadStarted.connect(self.reset)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(350)
        self.load()

    def reset(self):
        self.pushed = self.last_sdr = None
        self.pushed_band = ""

    def load(self):
        base = self.url.text().strip().split("?")[0].rstrip("/")
        if not base:
            return
        if "://" not in base:
            base = "http://" + base
        self.cfg["sdr_url"] = base
        self.cfg.save()
        mode = KIWI_MODES.get(self.mode, "usb")
        self.view.load(QUrl(
            f"{base}/?f={self.rig / 1000:.2f}{mode}z{zoom_for(self.rig)}"))

    def save_current(self):
        url = self.view.url()
        self.url.setText(f"{url.scheme()}://{url.authority()}")
        self.load()

    def set_rig(self, hz, mode):
        self.rig, self.mode = hz, mode

    def poll(self):
        self.page.runJavaScript(READ_JS, 0, self.on_read)

    def on_read(self, value):
        if not value:
            return
        sdr = round(float(value))
        now = time.monotonic()
        if now < self.ignore_until:
            self.last_sdr = sdr
            return
        # A change on the SDR side is a user click.
        if self.last_sdr is not None and abs(sdr - self.last_sdr) > 5:
            self.last_sdr = sdr
            if self.click.isChecked():
                self.rig = sdr
                self.pushed = (sdr, self.mode)
                self.pushed_band = band_for(sdr)
                self.tuned.emit(sdr)
            return
        self.last_sdr = sdr
        wanted = (self.rig, self.mode)
        if self.follow.isChecked() and wanted != self.pushed and self.rig < 30000000:
            self.push()

    def push(self):
        band = band_for(self.rig)
        zoom = (f"ext_zoom.ABS, {zoom_for(self.rig)}"
                if band != self.pushed_band else "ext_zoom.CUR")
        mode = KIWI_MODES.get(self.mode, "usb")
        self.page.runJavaScript(
            f"try{{ext_tune({self.rig / 1000:.3f}, '{mode}', {zoom});}}catch(e){{}}")
        self.pushed = (self.rig, self.mode)
        self.pushed_band = band
        self.ignore_until = time.monotonic() + 1.2