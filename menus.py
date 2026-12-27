"""FT-891 menu labels. The radio itself determines which menus and widths exist."""

GROUPS = {
    1: ["AGC FAST DELAY", "AGC MID DELAY", "AGC SLOW DELAY"],
    2: ["LCD CONTRAST", "DIMMER BACKLIT", "DIMMER LCD", "DIMMER TX/BUSY",
        "PEAK HOLD", "ZIN LED", "POP-UP MENU"],
    3: ["DVS RX OUT LEVEL", "DVS TX OUT LEVEL"],
    4: ["KEYER TYPE", "KEYER DOT/DASH", "CW WEIGHT", "BEACON INTERVAL",
        "NUMBER STYLE", "CONTEST NUMBER", "CW MEMORY 1", "CW MEMORY 2",
        "CW MEMORY 3", "CW MEMORY 4", "CW MEMORY 5"],
    5: ["NB WIDTH", "NB REJECTION", "NB LEVEL", "BEEP LEVEL", "RF/SQL VR",
        "CAT RATE", "CAT TOT", "CAT RTS", "MEM GROUP", "FM SETTING",
        "REC SETTING", "ATAS SETTING", "QUICK SPLIT FREQ", "TX TOT",
        "MIC SCAN", "MIC SCAN RESUME", "REF FREQ ADJ", "CLAR SELECT", "APO",
        "FAN CONTROL"],
    6: ["AM LCUT FREQ", "AM LCUT SLOPE", "AM HCUT FREQ", "AM HCUT SLOPE",
        "AM MIC SELECT", "AM OUT LEVEL", "AM PTT SELECT"],
    7: ["CW LCUT FREQ", "CW LCUT SLOPE", "CW HCUT FREQ", "CW HCUT SLOPE",
        "CW OUT LEVEL", "CW AUTO MODE", "CW BFO", "CW BK-IN TYPE",
        "CW BK-IN DELAY", "CW WAVE SHAPE", "CW FREQ DISPLAY", "PC KEYING",
        "QSK DELAY TIME"],
    8: ["DATA MODE", "PSK TONE", "OTHER DISP", "OTHER SHIFT", "DATA LCUT FREQ",
        "DATA LCUT SLOPE", "DATA HCUT FREQ", "DATA HCUT SLOPE",
        "DATA IN SELECT", "DATA PTT SELECT", "DATA OUT LEVEL", "DATA BFO"],
    9: ["FM MIC SELECT", "FM OUT LEVEL", "PKT PTT SELECT", "RPT SHIFT 28MHz",
        "RPT SHIFT 50MHz", "DCS POLARITY"],
    10: ["RTTY LCUT FREQ", "RTTY LCUT SLOPE", "RTTY HCUT FREQ",
         "RTTY HCUT SLOPE", "RTTY SHIFT PORT", "RTTY POLARITY-RX",
         "RTTY POLARITY-TX", "RTTY OUT LEVEL", "RTTY SHIFT FREQ",
         "RTTY MARK FREQ", "RTTY BFO"],
    11: ["SSB LCUT FREQ", "SSB LCUT SLOPE", "SSB HCUT FREQ", "SSB HCUT SLOPE",
         "SSB MIC SELECT", "SSB OUT LEVEL", "SSB BFO", "SSB PTT SELECT",
         "SSB TX BPF"],
    12: ["APF WIDTH", "CONTOUR LEVEL", "CONTOUR WIDTH", "IF NOTCH WIDTH"],
    13: ["SCOPE START CYCLE", "SCOPE SPAN FREQ"],
    14: [f"DIAL/TUNING SETTING {i} (see manual)" for i in range(1, 7)],
    15: [f"{p}EQ{n} {x}" for p in ("", "P-") for n in (1, 2, 3)
         for x in ("FREQ", "LEVEL", "BANDWIDTH")],
    16: ["HF SSB POWER", "HF AM POWER", "HF POWER", "50M SSB POWER",
         "50M AM POWER", "50M POWER", "SSB MIC GAIN", "AM MIC GAIN",
         "FM MIC GAIN", "DATA MIC GAIN", "SSB DATA GAIN", "AM DATA GAIN",
         "FM DATA GAIN", "DATA DATA GAIN", "TUNER SELECT", "VOX SELECT",
         "VOX GAIN", "VOX DELAY", "ANTI VOX GAIN", "DATA VOX GAIN",
         "DATA VOX DELAY", "ANTI DVOX GAIN", "EMERGENCY FREQ TX"],
}

NAMES = {f"{g:02d}{i:02d}": n for g, names in GROUPS.items()
         for i, n in enumerate(names, 1)}

# Probe slightly past each group. Reset (group 17) is deliberately absent.
SCAN_IDS = [f"{g:02d}{i:02d}" for g, names in GROUPS.items()
            for i in range(1, len(names) + 3)]

NO_RESTORE = {"0506"}  # changing CAT rate would break the connection

_SEL = "0=MIC, 1=REAR"
_PTT = "0=DAKY, 1=RTS, 2=DTR"
HINTS = {
    "0506": "0=4800, 1=9600, 2=19200, 3=38400 (reconnect afterwards)",
    "0605": _SEL, "0809": _SEL, "0901": _SEL, "1105": _SEL,
    "0810": _PTT, "1108": _PTT, "0801": "0=PSK, 1=OTHERS",
}

SIGNALINK_SETUP = {"1105": "1", "0809": "1", "0605": "1", "0901": "1",
                   "1108": "0", "0810": "0", "0801": "1"}

# Each reply is also the matching set command.
STATE_CMDS = ["FB", "AG0", "RG0", "SQ0", "PC", "MG", "PA0", "RA0", "NB0",
              "NL0", "NR0", "RL0", "BC0", "GT0", "BI", "KS", "VX", "MD0", "FA"]