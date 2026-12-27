"""Small Hamlib NET rigctl server so WSJT-X can share the radio."""
import socketserver
import threading

TO_HAMLIB = {"USB": "USB", "LSB": "LSB", "CW-U": "CW", "CW-L": "CWR",
             "RTTY-L": "RTTY", "RTTY-U": "RTTYR", "AM": "AM", "AM-N": "AM",
             "FM": "FM", "FM-N": "FM", "DATA-U": "PKTUSB", "DATA-L": "PKTLSB"}
FROM_HAMLIB = {"USB": "USB", "LSB": "LSB", "CW": "CW-U", "CWR": "CW-L",
               "RTTY": "RTTY-L", "RTTYR": "RTTY-U", "AM": "AM", "FM": "FM",
               "PKTUSB": "DATA-U", "PKTLSB": "DATA-L"}
LONG = {"\\get_freq": "f", "\\set_freq": "F", "\\get_mode": "m",
        "\\set_mode": "M", "\\get_ptt": "t", "\\set_ptt": "T",
        "\\get_vfo": "v", "\\set_vfo": "V", "\\get_split_vfo": "s",
        "\\set_split_vfo": "S"}
DUMP = "\n".join([
    "0", "2", "0",
    "30000.000000 56000000.000000 0xdff -1 -1 0x3 0x1", "0 0 0 0 0 0 0",
    "1800000.000000 54000000.000000 0xdff 5000 100000 0x3 0x1", "0 0 0 0 0 0 0",
    "0xdff 10", "0 0", "0xdff 3000", "0 0",
    "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"]) + "\n"


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.keyed = False
        try:
            for raw in self.rfile:
                words = raw.decode("ascii", "ignore").split()
                if not words:
                    continue
                if words[0] in ("q", "\\quit"):
                    break
                try:
                    reply = self.command(LONG.get(words[0], words[0]), words[1:])
                except Exception:
                    reply = "RPRT -6\n"
                self.wfile.write(reply.encode("ascii"))
        except OSError:
            pass
        finally:
            if self.keyed:
                try:
                    self.server.radio.unkey()
                except Exception:
                    pass

    def command(self, c, args):
        radio, ok = self.server.radio, "RPRT 0\n"
        if c == "\\chk_vfo":
            return "0\n"
        if c == "\\dump_state":
            return DUMP
        if c == "\\get_powerstat":
            return "1\n" if radio.ser else "0\n"
        if c == "\\set_powerstat":
            return ok
        if c in "fmtFMT" and not radio.ser:
            return "RPRT -6\n"
        if c == "f":
            return f"{radio.s['freq']}\n"
        if c == "F":
            radio.set_freq_now(round(float(args[-1])))
            return ok
        if c == "m":
            return f"{TO_HAMLIB.get(radio.s['mode'], 'USB')}\n3000\n"
        if c == "M":
            mode = FROM_HAMLIB.get(args[0])
            if not mode:
                return "RPRT -1\n"
            radio.set_mode(mode)
            return ok
        if c == "t":
            return f"{int(radio.s['tx'])}\n"
        if c == "T":
            on = args[-1] != "0"
            radio.key(on)
            self.keyed = on
            return ok
        if c == "v":
            return "VFOA\n"
        if c == "V":
            return ok
        if c == "s":
            return "0\nVFOA\n"
        if c == "S":
            return ok if args and args[0] == "0" else "RPRT -11\n"
        return "RPRT -11\n"


class RigServer(socketserver.ThreadingTCPServer):
    daemon_threads = True

    def __init__(self, radio, port):
        self.radio = radio
        super().__init__(("127.0.0.1", port), Handler)
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def close(self):
        self.shutdown()
        self.server_close()