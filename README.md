# FT-891 Commander

A modern Windows control and logging application for the **Yaesu FT-891** transceiver.

![FT-891 Commander](screenshots/main.png)

## Features

- Full CAT control of the FT-891
- Real-time S-meter, power, SWR, ALC, and audio levels
- Built-in WebSDR / waterfall with click-to-tune
- POTA spotting and integration
- Logging with automatic QRZ.com upload
- Voice audio interface (PTT + monitoring)
- Multiple radio menus and controls
- Clean modern interface with themes
- Single-file installer for easy installation

## Download

Go to the **[Releases](https://github.com/ApexTheElitist/FT891-Commander/releases)** page and download the latest installer (`FT-891_Commander_Setup.exe`).

## Screenshots

| Main Window | Waterfall / WebSDR |
|-------------|--------------------|
| ![Main](screenshots/main.png) | ![Waterfall](screenshots/waterfall.png) |

| Logbook | Radio Controls |
|---------|----------------|
| ![Logbook](screenshots/logbook.png) | ![Controls](screenshots/controls.png) |

## Requirements

- Windows 10 or 11 (64-bit)
- Yaesu FT-891 connected via USB (or compatible CAT interface)

## Running from Source

1. Clone the repository
2. Create and activate a virtual environment
3. Install dependencies:
   ```bash
   pip install PySide6 pyserial