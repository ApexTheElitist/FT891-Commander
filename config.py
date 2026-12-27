import json
import os
from pathlib import Path

APP_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "FT891Commander"
APP_DIR.mkdir(parents=True, exist_ok=True)
CONFIG_FILE = APP_DIR / "config.json"
DB_FILE = APP_DIR / "logbook.sqlite"

DEFAULTS = {
    "station_call": "",
    "operator_call": "",
    "grid": "",
    "my_park": "",
    "port": "COM6",
    "baud": 9600,
    "stopbits": 1,
    "auto_connect": False,
    "mic": "",
    "headphones": "",
    "radio_in": "",
    "radio_out": "",
    "mic_gain": 100,
    "rx_gain": 100,
    "tx_limit": 180,
    "tune_watts": 10,
    "tune_seconds": 20,
    "theme": "Midnight",
    "sdr_url": "http://kiwisdr1.sdrutah.org:8073",
    "qrz_key": "",
    "qrz_auto": False,
    "wsjtx_path": r"C:\WSJT\wsjtx\bin\wsjtx.exe",
    "wsjtx_udp": 2237,
    "rig_port": 4532,
}


class Config(dict):
    def __init__(self):
        super().__init__(DEFAULTS)
        try:
            self.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass

    def save(self):
        CONFIG_FILE.write_text(json.dumps(self, indent=2), encoding="utf-8")