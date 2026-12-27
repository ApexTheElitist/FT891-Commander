import struct

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QHostAddress, QUdpSocket

MAGIC = 0xADBCCBDA


class Reader:
    def __init__(self, data):
        self.data, self.pos = data, 0

    def get(self, fmt):
        value = struct.unpack_from(">" + fmt, self.data, self.pos)[0]
        self.pos += struct.calcsize(">" + fmt)
        return value

    def text(self):
        n = self.get("I")
        if n == 0xFFFFFFFF:
            return ""
        value = self.data[self.pos:self.pos + n].decode("utf-8", "replace")
        self.pos += n
        return value


def pack_text(s):
    b = s.encode("utf-8")
    return struct.pack(">I", len(b)) + b


class WsjtxLink(QObject):
    decode = Signal(dict)
    logged = Signal(str)

    def __init__(self, port):
        super().__init__()
        self.peer = None
        self.client_id = "WSJT-X"
        self.sock = QUdpSocket(self)
        self.ok = self.sock.bind(QHostAddress(QHostAddress.SpecialAddress.LocalHost), port)
        self.sock.readyRead.connect(self._read)

    def _read(self):
        while self.sock.hasPendingDatagrams():
            gram = self.sock.receiveDatagram()
            try:
                self._parse(bytes(gram.data().data()), gram)
            except (struct.error, ValueError):
                continue

    def _parse(self, data, gram):
        r = Reader(data)
        if r.get("I") != MAGIC:
            return
        r.get("I")
        kind = r.get("I")
        self.client_id = r.text()
        self.peer = (gram.senderAddress(), gram.senderPort())
        if kind == 2:
            d = {"new": r.get("?"), "time": r.get("I"), "snr": r.get("i"),
                 "dt": r.get("d"), "df": r.get("I"), "mode": r.text(),
                 "message": r.text(), "low": r.get("?")}
            if d["new"]:
                self.decode.emit(d)
        elif kind == 12:
            self.logged.emit(r.text())

    def reply(self, d):
        if not self.peer:
            return
        msg = (struct.pack(">III", MAGIC, 2, 4) + pack_text(self.client_id)
               + struct.pack(">IidI", d["time"], d["snr"], d["dt"], d["df"])
               + pack_text(d["mode"]) + pack_text(d["message"])
               + struct.pack(">?B", d["low"], 0))
        self.sock.writeDatagram(msg, self.peer[0], self.peer[1])