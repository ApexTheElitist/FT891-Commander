import json
import re
import subprocess
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView, QLabel,
                               QMessageBox, QPushButton, QSplitter, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from bands import grid_to_latlon

MAP_HTML = """<!doctype html><html><head>
<meta name="referrer" content="origin">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>html,body,#map{height:100%;margin:0}</style></head><body><div id="map"></div>
<script>
var map=L.map('map').setView([39,-97],4);
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',
 {maxZoom:18,attribution:'&copy; OpenStreetMap contributors'}).addTo(map);
var pota=L.layerGroup().addTo(map), heard=L.layerGroup().addTo(map), stations={}, home=null;
L.control.layers(null,{'POTA':pota,'Heard':heard}).addTo(map);
function dot(a,b,t,c){var e=document.createElement('span');e.textContent=t;
 return L.circleMarker([a,b],{radius:6,color:c,fillOpacity:.7}).bindPopup(e);}
function setPota(x){pota.clearLayers();x.forEach(function(p){dot(p[0],p[1],p[2],'#16a34a').addTo(pota);});}
function addHeard(k,a,b,t){if(stations[k])heard.removeLayer(stations[k]);
 stations[k]=dot(a,b,t,'#2563eb').addTo(heard);}
function setHome(a,b){if(home)map.removeLayer(home);home=dot(a,b,'My station','#dc2626').addTo(map);}
</script></body></html>"""

GRID = re.compile(r"^[A-R]{2}\d{2}$")


class DigitalTab(QWidget):
    def __init__(self, cfg, link):
        super().__init__()
        self.cfg, self.link = cfg, link
        self.ready = False
        self.pending = []
        launch = QPushButton("Launch WSJT-X")
        clear = QPushButton("Clear decodes")
        info = QLabel(f"WSJT-X: Rig 'Hamlib NET rigctl', server 127.0.0.1:{cfg['rig_port']}, "
                      f"PTT CAT. UDP 127.0.0.1:{cfg['wsjtx_udp']}. "
                      + ("" if link.ok else "UDP PORT IS IN USE!"))
        info.setWordWrap(True)
        bar = QHBoxLayout()
        bar.addWidget(launch)
        bar.addWidget(clear)
        bar.addWidget(info, 1)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["UTC", "dB", "DT", "Hz", "Message"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.table.setToolTip("Double-click a CQ to answer it through WSJT-X")
        self.map = QWebEngineView()
        self.map.loadFinished.connect(self.loaded)
        self.map.setHtml(MAP_HTML, QUrl("https://localhost/"))
        split = QSplitter()
        split.addWidget(self.table)
        split.addWidget(self.map)
        split.setSizes([400, 600])
        layout = QVBoxLayout(self)
        layout.addLayout(bar)
        layout.addWidget(split, 1)

        launch.clicked.connect(self.launch)
        clear.clicked.connect(lambda: self.table.setRowCount(0))
        self.table.cellDoubleClicked.connect(self.answer)
        link.decode.connect(self.add)
        self.set_home()

    def js(self, code):
        if self.ready:
            self.map.page().runJavaScript(code)
        else:
            self.pending.append(code)

    def loaded(self, ok):
        self.ready = ok
        if ok:
            for code in self.pending:
                self.map.page().runJavaScript(code)
            self.pending.clear()

    def set_home(self):
        pos = grid_to_latlon(self.cfg["grid"])
        if pos:
            self.js(f"setHome({pos[0]},{pos[1]})")

    def set_pota(self, spots):
        points = [[s["latitude"], s["longitude"],
                   f"{s.get('activator')} {s.get('reference')} {s.get('frequency')} {s.get('mode')}"]
                  for s in spots if s.get("latitude") is not None
                  and s.get("longitude") is not None]
        self.js(f"setPota({json.dumps(points)})")

    def add(self, d):
        sec = d["time"] // 1000
        self.table.insertRow(0)
        values = [f"{sec // 3600:02d}:{sec // 60 % 60:02d}:{sec % 60:02d}",
                  str(d["snr"]), f"{d['dt']:.1f}", str(d["df"]), d["message"]]
        for c, value in enumerate(values):
            item = QTableWidgetItem(value)
            item.setData(Qt.ItemDataRole.UserRole, d)
            if d["message"].startswith("CQ"):
                font = item.font()
                font.setBold(True)
                item.setFont(font)
            self.table.setItem(0, c, item)
        if self.table.rowCount() > 500:
            self.table.removeRow(500)
        words = d["message"].split()
        if len(words) >= 3 and GRID.match(words[-1]) and words[-1] != "RR73":
            pos = grid_to_latlon(words[-1])
            call = words[-2]
            if pos:
                text = f"{call} {words[-1]} {d['snr']} dB"
                self.js(f"addHeard({json.dumps(call)},{pos[0]},{pos[1]},{json.dumps(text)})")

    def answer(self, row, _):
        self.link.reply(self.table.item(row, 0).data(Qt.ItemDataRole.UserRole))

    def launch(self):
        path = Path(self.cfg["wsjtx_path"])
        if not path.is_file():
            QMessageBox.warning(self, "WSJT-X",
                                "WSJT-X was not found. Install it or correct its path in Settings.")
            return
        subprocess.Popen([str(path)], cwd=str(path.parent))