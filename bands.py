# name, low Hz, high Hz, default Hz, waterfall zoom
BANDS = [
    ("160m", 1800000, 2000000, 1900000, 7),
    ("80m", 3500000, 4000000, 3850000, 5),
    ("60m", 5250000, 5450000, 5330500, 7),
    ("40m", 7000000, 7300000, 7200000, 6),
    ("30m", 10100000, 10150000, 10136000, 9),
    ("20m", 14000000, 14350000, 14250000, 6),
    ("17m", 18068000, 18168000, 18130000, 8),
    ("15m", 21000000, 21450000, 21300000, 6),
    ("12m", 24890000, 24990000, 24950000, 8),
    ("10m", 28000000, 29700000, 28400000, 4),
    ("6m", 50000000, 54000000, 50125000, 4),
]


def band_for(hz):
    for name, lo, hi, _, _ in BANDS:
        if lo <= hz <= hi:
            return name
    return ""


def zoom_for(hz):
    for _, lo, hi, _, zoom in BANDS:
        if lo <= hz <= hi:
            return zoom
    return 6


def sideband(hz):
    if band_for(hz) == "60m":
        return "USB"
    return "LSB" if hz < 10000000 else "USB"


def radio_mode(mode, hz):
    """Convert a spot mode such as SSB or FT8 to an FT-891 mode."""
    m = (mode or "").upper()
    if m in ("USB", "LSB", "AM", "FM"):
        return m
    if m == "CW":
        return "CW-U"
    if m == "RTTY":
        return "RTTY-L"
    if m in ("", "SSB"):
        return sideband(hz)
    return "DATA-U"


def grid_to_latlon(grid):
    g = grid.strip().upper()
    if len(g) < 4:
        return None
    try:
        lon = (ord(g[0]) - 65) * 20 - 180 + int(g[2]) * 2
        lat = (ord(g[1]) - 65) * 10 - 90 + int(g[3])
        if len(g) >= 6:
            lon += (ord(g[4]) - 65) / 12 + 1 / 24
            lat += (ord(g[5]) - 65) / 24 + 1 / 48
        else:
            lon += 1
            lat += 0.5
    except ValueError:
        return None
    if -90 <= lat <= 90 and -180 <= lon <= 180:
        return lat, lon
    return None


S_CAL = [(0, -54), (12, -48), (27, -42), (40, -36), (55, -30), (65, -24),
         (80, -18), (95, -12), (112, -6), (130, 0), (150, 10), (172, 20),
         (190, 30), (220, 40), (240, 50), (255, 60)]


def raw_to_db(raw):
    """Approximate dB relative to S9."""
    for (x0, y0), (x1, y1) in zip(S_CAL, S_CAL[1:]):
        if raw <= x1:
            return y0 + (y1 - y0) * (raw - x0) / (x1 - x0)
    return 60


def s_number(raw):
    return max(1, min(9, round(9 + min(0, raw_to_db(raw)) / 6)))


def s_text(raw):
    db = raw_to_db(raw)
    return f"S9+{round(db)}" if db >= 3 else f"S{s_number(raw)}"