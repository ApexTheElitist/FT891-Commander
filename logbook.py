import re
import sqlite3

from config import DB_FILE

FIELDS = ["call", "qso_date", "time_on", "time_off", "band", "freq", "mode",
          "submode", "rst_sent", "rst_rcvd", "name", "qth", "state",
          "gridsquare", "comment", "station_callsign", "operator",
          "my_gridsquare", "sig", "sig_info", "my_sig", "my_sig_info",
          "tx_pwr", "smeter"]
SMETER_TAG = "APP_FT891COMMANDER_SMETER"


def to_adif(q):
    parts = []
    for f in FIELDS:
        value = str(q.get(f) or "")
        if value:
            tag = SMETER_TAG if f == "smeter" else f.upper()
            parts.append(f"<{tag}:{len(value)}>{value}")
    return " ".join(parts) + " <EOR>"


def parse_adif(text):
    header = re.search(r"<eoh>", text, re.I)
    pos = header.end() if header else 0
    records, current = [], {}
    tag = re.compile(r"<([^:>]+)(?::(\d+)(?::[^>]*)?)?>")
    while m := tag.search(text, pos):
        name, length = m.group(1).strip().lower(), m.group(2)
        pos = m.end()
        if name == "eor":
            if current.get("call"):
                records.append(current)
            current = {}
        elif length:
            value = text[pos:pos + int(length)]
            pos += int(length)
            name = "smeter" if name == SMETER_TAG.lower() else name
            if name in FIELDS:
                current[name] = value.strip()
    return records


class Logbook:
    def __init__(self):
        self.db = sqlite3.connect(DB_FILE)
        self.db.row_factory = sqlite3.Row
        cols = ",".join(f'"{f}" TEXT DEFAULT ""' for f in FIELDS)
        self.db.execute(f"CREATE TABLE IF NOT EXISTS qso "
                        f"(id INTEGER PRIMARY KEY, {cols}, qrz INTEGER DEFAULT 0)")
        self.db.commit()

    def add(self, q):
        q = {f: str(q.get(f) or "") for f in FIELDS}
        q["call"] = q["call"].upper()
        dup = self.db.execute(
            "SELECT id FROM qso WHERE call=? AND qso_date=? AND "
            "substr(time_on,1,4)=? AND band=? AND mode=?",
            (q["call"], q["qso_date"], q["time_on"][:4], q["band"], q["mode"])).fetchone()
        if dup:
            return None
        names = ",".join(f'"{f}"' for f in FIELDS)
        marks = ",".join("?" * len(FIELDS))
        cur = self.db.execute(f"INSERT INTO qso ({names}) VALUES ({marks})",
                              [q[f] for f in FIELDS])
        self.db.commit()
        return cur.lastrowid

    def all(self):
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM qso ORDER BY qso_date DESC, time_on DESC")]

    def get(self, qid):
        row = self.db.execute("SELECT * FROM qso WHERE id=?", (qid,)).fetchone()
        return dict(row) if row else None

    def update(self, qid, field, value):
        if field in FIELDS:
            self.db.execute(f'UPDATE qso SET "{field}"=? WHERE id=?', (value, qid))
            self.db.commit()

    def delete(self, qid):
        self.db.execute("DELETE FROM qso WHERE id=?", (qid,))
        self.db.commit()

    def mark_qrz(self, qid):
        self.db.execute("UPDATE qso SET qrz=1 WHERE id=?", (qid,))
        self.db.commit()

    def worked(self, call):
        return self.db.execute("SELECT COUNT(*) FROM qso WHERE call=?",
                               (call.upper(),)).fetchone()[0]

    def export(self, path):
        rows = self.all()
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("FT-891 Commander export\n<ADIF_VER:5>3.1.4 "
                    "<PROGRAMID:15>FT891 Commander <EOH>\n")
            for q in rows:
                f.write(to_adif(q) + "\n")
        return len(rows)