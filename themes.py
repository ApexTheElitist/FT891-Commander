# background, panel, text, accent, border
THEMES = {
    "Midnight": ("#0f1720", "#1a2532", "#e3edf7", "#35b6ff", "#2f4053"),
    "Amber Rig": ("#15110a", "#241c10", "#ffdf9e", "#ffa51f", "#4c3a1c"),
    "Forest": ("#0f1a14", "#1a2a20", "#dff3e4", "#4fd67f", "#2f4a39"),
    "High Contrast": ("#000000", "#101010", "#ffffff", "#ffff00", "#888888"),
    "Daylight": ("#eef2f6", "#ffffff", "#1b2733", "#0a6ebd", "#bcc8d4"),
}


def accent(name):
    return THEMES.get(name, THEMES["Midnight"])[3]


def qss(name):
    bg, panel, text, acc, border = THEMES.get(name, THEMES["Midnight"])
    return f"""
    QWidget {{ background:{bg}; color:{text}; font-family:'Segoe UI'; font-size:10pt; }}
    QGroupBox {{ background:{panel}; border:1px solid {border}; border-radius:8px;
                 margin-top:12px; padding:8px; }}
    QGroupBox::title {{ subcontrol-origin:margin; left:10px; color:{acc}; }}
    QGroupBox QLabel, QGroupBox QCheckBox {{ background:transparent; }}
    QPushButton {{ background:{panel}; border:1px solid {border};
                   border-radius:6px; padding:6px 10px; }}
    QPushButton:hover {{ border-color:{acc}; }}
    QPushButton:checked {{ background:{acc}; color:{bg}; }}
    QPushButton:disabled {{ color:{border}; }}
    QPushButton#ptt {{ font-size:15pt; font-weight:bold; min-width:100px; }}
    QPushButton[live="true"] {{ background:#d92d2d; color:white; }}
    QLineEdit, QComboBox, QSpinBox, QTextBrowser, QPlainTextEdit {{
        background:{panel}; border:1px solid {border}; border-radius:5px; padding:4px; }}
    QLineEdit:focus, QComboBox:focus {{ border-color:{acc}; }}
    QTabBar::tab {{ background:{panel}; padding:8px 16px; border:1px solid {border}; }}
    QTabBar::tab:selected {{ color:{acc}; border-bottom:2px solid {acc}; }}
    QTableWidget {{ background:{panel}; alternate-background-color:{bg};
                    gridline-color:{border}; }}
    QTableWidget::item:selected {{ background:{acc}; color:{bg}; }}
    QHeaderView::section {{ background:{bg}; color:{acc}; padding:5px;
                            border:1px solid {border}; }}
    QProgressBar {{ background:{panel}; border:1px solid {border};
                    border-radius:4px; text-align:center; max-height:16px; }}
    QProgressBar::chunk {{ background:{acc}; }}
    """