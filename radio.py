import threading
import time
from datetime import datetime, timezone

import serial
from PySide6.QtCore import QObject, Signal

import menus
from tasks import Tasks

MODES = {"1": "LSB", "2": "USB", "3": "CW-U", "4": "FM", "5": "AM",
         "6": "RTTY-L", "7": "CW-L", "8": "DATA-L", "9": "RTTY-U",
         "B": "FM-N", "C": "DATA-U", "D": "AM-N"}
MODE_CODES = {v: k for k, v in MODES.items()}


class RadioError(Exception):
    pass


class Radio(QObject):
    state = Signal(dict)
    link = Signal(bool, str)
    notice = Signal(str)

    def __init__(self):
        super().__init__()
        self.lock = threading.RLock()
        self.ser = None
        self.tasks = Tasks(1)        # ordered control commands
        self.long_tasks = Tasks(1)   # scans, backups and restores
        self.stop_poll = threading.Event()
        self.s = {"freq": 14250000, "mode": "USB", "tx": False, "smeter": 0,
                  "power": 0, "alc": 0, "po": 0, "swr": 0, "tuning": False}
        self.tx_limit = 180
        self._deadline = 0
        self._saved = None
        self._want_freq = None
        self._set_time = 0

    # ---------- low level ----------
    def query(self, cmd):
        with self.lock:
            if not self.ser:
                raise RadioError("Radio is not connected")
            self.ser.reset_input_buffer()
            self.ser.write((cmd + ";").encode("ascii"))
            reply = self.ser.read_until(b";")
        if not reply.endswith(b";"):
            raise RadioError(f"No reply to {cmd}")
        text = reply[:-1].decode("ascii", "replace")
        if text == "?":
            raise RadioError(f"Radio rejected {cmd}")
        if not text.startswith(cmd[:2]):
            raise RadioError(f"Unexpected reply to {cmd}: {text}")
        return text

    def write(self, cmd):
        with self.lock:
            if not self.ser:
                raise RadioError("Radio is not connected")
            self.ser.write((cmd + ";").encode("ascii"))
            self.ser.flush()
            time.sleep(0.04)
            if self.ser.in_waiting and b"?" in self.ser.read(self.ser.in_waiting):
                raise RadioError(f"Radio rejected {cmd}")

    def submit(self, fn, cb=None):
        self.tasks.run(fn, cb)

    # ---------- connection ----------
    def connect_port(self, port, baud, stopbits):
        self.disconnect_port()
        try:
            ser = serial.Serial()
            ser.port = port
            ser.baudrate = int(baud)
            ser.stopbits = int(stopbits)
            ser.timeout = 0.3
            ser.write_timeout = 0.5
            ser.rts = True    # needed if CAT RTS is enabled
            ser.dtr = False
            ser.open()
            self.ser = ser
            time.sleep(0.1)
            try:
                ident = self.query("ID")
            except RadioError:
                ident = self.query("ID")
            self.s["freq"] = int(self.query("FA")[2:])
            self.s["mode"] = MODES.get(self.query("MD0")[3:4], "USB")
        except Exception as exc:
            self._close()
            self.link.emit(False, f"Connection failed: {exc}")
            return
        self.stop_poll = threading.Event()
        threading.Thread(target=self._poll, args=(self.stop_poll,),
                         daemon=True).start()
        note = "" if ident == "ID0650" else f" (unexpected radio ID {ident})"
        self.link.emit(True, f"Connected on {port}{note}")

    def _close(self):
        with self.lock:
            if self.ser:
                try:
                    self.ser.close()
                except Exception:
                    pass
            self.ser = None
            self._deadline = 0
            self._saved = None
            self.s.update(tx=False, tuning=False)

    def disconnect_port(self):
        self.stop_poll.set()
        if self.ser:
            if self._deadline or self._saved:
                try:
                    self.unkey()
                except Exception:
                    pass
            self._close()
            self.link.emit(False, "Disconnected")

    def _poll(self, stop):
        count = fails = 0
        while not stop.wait(0.12):
            count += 1
            try:
                if self._deadline and time.monotonic() > self._deadline:
                    self.unkey()
                    self.notice.emit("Transmit time limit reached; radio returned to receive")
                s = self.s
                s["tx"] = self.query("TX")[2:3] != "0"
                if s["tx"]:
                    for key, num in (("alc", 4), ("po", 5), ("swr", 6)):
                        s[key] = int(self.query(f"RM{num}")[3:6])
                else:
                    s["smeter"] = int(self.query("SM0")[3:6])
                    freq = int(self.query("FA")[2:])
                    if time.monotonic() - self._set_time > 0.5:
                        s["freq"] = freq
                    if count % 5 == 0 and not s["tuning"]:
                        s["mode"] = MODES.get(self.query("MD0")[3:4], s["mode"])
                        s["power"] = int(self.query("PC")[2:])
                fails = 0
                self.state.emit(dict(s))
            except Exception as exc:
                if stop.is_set():
                    return
                fails += 1
                if fails >= 8:
                    stop.set()
                    self._close()
                    self.link.emit(False, f"Radio link lost: {exc}")
                    return

    # ---------- control ----------
    def set_freq(self, hz):
        """Queue a frequency change; rapid changes are combined."""
        self._want_freq = int(hz)
        self.s["freq"] = int(hz)
        self._set_time = time.monotonic()
        self.submit(self._apply_freq)

    def _apply_freq(self):
        hz, self._want_freq = self._want_freq, None
        if hz is not None:
            self.set_freq_now(hz)

    def set_freq_now(self, hz):
        self._set_time = time.monotonic()
        self.write(f"FA{int(hz):09d}")
        self.s["freq"] = int(hz)

    def set_mode(self, mode):
        self.write("MD0" + MODE_CODES[mode])
        self.s["mode"] = mode

    def key(self, on):
        if not on:
            self.unkey()
            return
        with self.lock:
            if self._saved:
                raise RadioError("Tune is active")
            self._deadline = time.monotonic() + self.tx_limit
            self.write("TX1")
            self.s["tx"] = True

    def unkey(self):
        with self.lock:
            error = None
            for _ in range(3):
                try:
                    self.write("TX0")
                    error = None
                    break
                except Exception as exc:
                    error = exc
            if error:
                raise error
            self._deadline = 0
            self.s["tx"] = False
            if self._saved:
                mode, freq, power = self._saved
                time.sleep(0.15)
                if power:
                    self.write("PC" + power)
                self.write("MD0" + mode)
                self.write("FA" + freq)
                self._saved = None
                self.s["tuning"] = False

    def tune_start(self, watts, seconds):
        """Send a low-power RTTY carrier for an external tuner."""
        with self.lock:
            if self.s["tx"]:
                raise RadioError("Already transmitting")
            mode = self.query("MD0")[3:4]
            freq = self.query("FA")[2:]
            self._saved = (mode, freq, None)
            self.s["tuning"] = True
            try:
                self.write("MD06")
                power = self.query("PC")[2:]
                self._saved = (mode, freq, power)
                self.write(f"PC{int(watts):03d}")
                if int(self.query("PC")[2:]) != int(watts):
                    raise RadioError("Could not set tune power; tune cancelled")
                self.write("FA" + freq)
                self._deadline = time.monotonic() + seconds
                self.write("TX1")
                self.s["tx"] = True
            except Exception:
                self.unkey()
                raise

    # ---------- menus and backup ----------
    def read_menu(self, num):
        return self.query("EX" + num)[6:]

    def write_menu(self, num, value):
        self.write(f"EX{num}{value}")
        got = self.read_menu(num)
        if got != value:
            raise RadioError(f"Menu {num}: wrote {value}, radio reports {got}")

    def scan_menus(self):
        found = {}
        for num in menus.SCAN_IDS:
            try:
                found[num] = self.read_menu(num)
            except RadioError:
                if not self.ser:
                    raise
            time.sleep(0.01)
        return found

    def setup_signalink(self):
        for num, value in menus.SIGNALINK_SETUP.items():
            self.write_menu(num, value)

    def backup(self):
        data = {"radio": "FT-891", "format": 1,
                "created": datetime.now(timezone.utc).isoformat(),
                "menus": self.scan_menus(), "state": {}, "memories": {}}
        for cmd in menus.STATE_CMDS:
            try:
                data["state"][cmd] = self.query(cmd)
            except RadioError:
                pass
        for ch in range(1, 100):
            try:
                data["memories"][f"{ch:03d}"] = self.query(f"MT{ch:03d}")
            except RadioError:
                pass
            time.sleep(0.01)
        return data

    def restore(self, data, memories=False):
        if data.get("radio") != "FT-891":
            raise RadioError("This is not an FT-891 Commander backup")
        problems = []
        for num, value in data["menus"].items():
            if num not in menus.SCAN_IDS or num in menus.NO_RESTORE:
                continue
            try:
                current = self.read_menu(num)
                if current == value:
                    continue
                if len(current) != len(value) and not num.startswith("04"):
                    raise RadioError(f"Menu {num}: value width differs")
                self.write_menu(num, value)
            except RadioError as exc:
                problems.append(str(exc))
        if memories:
            for text in data.get("memories", {}).values():
                try:
                    if text.startswith("MT") and len(text) > 23:
                        self.write(text[:22] + "0" + text[23:])
                except RadioError as exc:
                    problems.append(str(exc))
        for cmd in menus.STATE_CMDS:
            text = data["state"].get(cmd, "")
            if text.startswith(cmd):
                if cmd == "GT0" and text[3:4] in ("5", "6"):
                    text = "GT04"
                try:
                    self.write(text)
                except RadioError as exc:
                    problems.append(str(exc))
        return problems