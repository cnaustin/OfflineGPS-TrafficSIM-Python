# OfflineGPS-TrackerSIM

**Author:** Christina Austin (`@cnaustin`)  
**Date:** 12/31/2026  
**Target Hardware:** Hackberry Pi CM5 (4" 720×720 Touchscreen, ARM64 Linux) & Windows

A lightweight offline GPS tracker and NMEA 0183 route simulator written in **Python** and **Pygame**. Built natively for the Hackberry Pi CM5's square 720×720 display and cross-platform on Windows for desktop simulation.

## Features
* **720×720 Handheld HUD:** Splits the square display between a 720×580 moving map canvas and a 140px bottom telemetry bar showing live **Latitude/Longitude**, **Local Time & Date**, **Speed (MPH)**, **Satellite Count**, and **Zoom Level**.
* **Offline SQLite `.mbtiles` Map Engine:** Renders 256×256 Web Mercator map tiles from `data/map.mbtiles` using a **64-slot `OrderedDict` LRU surface cache** for smooth 60 FPS panning from global zoom (`Z2`) down to street level (`Z18`).
* **Cross-Platform Hardware GPS & Simulator:** Parses live NMEA 0183 (`$GPRMC`/`$GNRMC` and `$GPGGA`/`$GNGGA`) sentences over Windows `COM` ports or Linux `/dev/ttyACM*` / `/dev/ttyUSB*` USB GPS dongles via `pyserial`, with a built-in circular route simulator (`SIM`) when no dongle is attached.
* **GPX Course Overlay & Live Breadcrumb Trail:** Parses planned `.gpx` 1.1 tracks (`<trkpt>` / `<rtept>`) via `xml.etree.ElementTree` as an **orange** course overlay alongside a live **blue** breadcrumb trail behind a centered, heading-rotated position marker.

## Controls
* **`+` / `-`** (or top-right touch buttons): Zoom in / out (Zoom levels 2–18)
* **`G`**: Toggle planned `.gpx` route overlay on/off
* **`C`**: Clear live breadcrumb trail
* **`ESC`**: Quit application

## Setup & Run

### Windows
```powershell
pip install -r requirements.txt
python gps_tracker.py                         # Run in built-in GPS simulator mode
python gps_tracker.py --port COM3             # Run with USB GPS dongle on COM3
python gps_tracker.py --gpx data/route.gpx    # Load a custom GPX course overlay
```

### Hackberry Pi CM5 (Raspberry Pi OS / Debian ARM64)
```bash
sudo apt update && sudo apt install -y python3-pygame python3-serial fonts-dejavu-core
python3 gps_tracker.py --port /dev/ttyACM0
```
