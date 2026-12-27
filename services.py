from urllib.parse import parse_qs

import requests

from logbook import to_adif

HEADERS = {"User-Agent": "FT891Commander/1.0"}


def pota_spots():
    r = requests.get("https://api.pota.app/spot/activator",
                     headers=HEADERS, timeout=15)
    r.raise_for_status()
    return r.json()


def qrz_upload(key, qso):
    if not key:
        raise RuntimeError("Add your QRZ Logbook API key in Settings")
    r = requests.post("https://logbook.qrz.com/api", headers=HEADERS, timeout=20,
                      data={"KEY": key, "ACTION": "INSERT", "ADIF": to_adif(qso)})
    r.raise_for_status()
    reply = parse_qs(r.text.strip())
    result = reply.get("RESULT", [""])[0]
    reason = reply.get("REASON", [r.text[:200]])[0]
    if result in ("OK", "REPLACE") or "duplicate" in reason.lower():
        return True
    raise RuntimeError(f"QRZ: {reason}")