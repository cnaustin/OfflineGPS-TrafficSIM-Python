# OfflineGPS-TrafficSIM-Python

[![Release](https://img.shields.io/badge/release-v1.0.0-blue)](https://github.com/cnaustin/OfflineGPS-TrafficSIM-Python/releases/tag/v1.0.0) [![Python](https://img.shields.io/badge/Python-3.10%2B%20%2B%20Pygame-3776AB)](https://cnaustin.github.io/OfflineGPS-TrafficSIM-Python/) [![Platform](https://img.shields.io/badge/platform-Windows-0078D6)](https://github.com/cnaustin/OfflineGPS-TrafficSIM-Python#setup--run-windows)

**Author:** Christina Austin (`@cnaustin`)  
**Date:** 12/31/2026  
**Platform:** Windows (Python 3 + Pygame)

A lightweight Windows desktop offline GPS tracker and NMEA 0183 route simulator written in **Python** and **Pygame**. Displays a 720×720 moving map canvas paired with a real-time coordinate, speed, satellite, and local-time telemetry HUD.

## Screenshots

### image 1

![image 1](images/image_1.png)

### image 2

![image 2](images/image_2.png)

### image 3

![image 3](images/image_3.png)

### image 4

![image 4](images/image_4.png)

## Features
* **720×720 Map & Telemetry HUD:** Combines a 720×580 moving map canvas with a 140px bottom status bar displaying live **Latitude/Longitude**, **Local Time & Date**, **Speed (MPH)**, **Satellite Count**, and **Zoom Level**.
* **SDL2-Backed Pygame Engine:** Built on **Pygame**, which wraps **Simple DirectMedia Layer 2 (SDL2)**—a cross-platform hardware abstraction layer—for low-latency, hardware-accelerated 2D graphics blitting, window management, and keyboard input without OS-specific boilerplate.
* **Offline SQLite `.mbtiles` Map Engine:** Renders 256×256 Web Mercator map tiles from `data/map.mbtiles` using a **64-slot `OrderedDict` LRU surface cache** for smooth 60 FPS panning from global zoom (`Z2`) down to street level (`Z18`).
* **USB GPS Serial & Built-In Simulator:** Parses live NMEA 0183 (``/`` and ``/``) sentences over Windows `COM` ports via `pyserial`, or runs a built-in circular route simulator (`SIM`) when no GPS receiver is attached.
* **GPX Course Overlay & Live Breadcrumb Trail:** Renders planned `.gpx` 1.1 tracks (`<trkpt>` / `<rtept>`) as an **orange** course overlay alongside a live **blue** breadcrumb trail behind a centered, heading-rotated position marker.
* **Standalone Offline Tile Fetcher (`fetch_tiles.py`):** Zero-dependency Python script that pre-caches regional and global street tiles from **Esri's ArcGIS Online World Street Map** service (`https://arcgisonline.com`) into `data/map.mbtiles`.

## Project Structure

```text
OfflineGPS-TrafficSIM-Python/
+-- .vscode/            # VS Code workspace settings and launch configuration
+-- data/
|   +-- map.mbtiles     # Offline SQLite map tile database (gitignored)
|   \-- route.gpx       # Default GPX course overlay
+-- docs/               # Static pdoc HTML API documentation (GitHub Pages)
+-- images/             # Application screenshots
+-- .gitignore          # Excludes large .mbtiles map cache, build, and dist files
+-- API.md              # Generated Markdown API reference
+-- LICENSE             # MIT License
+-- README.md           # Project overview, setup, and usage guide
+-- fetch_tiles.py      # Standalone offline map tile downloader (Z2-Z15)
+-- gps_tracker.py      # 720x720 Pygame GPS tracker & NMEA 0183 simulator
\-- requirements.txt    # Python dependencies (pygame, pyserial)
```

## Controls
* **`+` / `-`** (or top-right buttons): Zoom in / out (Zoom levels 2–18)
* **`G`**: Toggle planned `.gpx` route overlay on/off
* **`C`**: Clear live breadcrumb trail
* **`ESC`**: Quit application

## Setup & Run (Windows)

### Option 1: Download & Run Prebuilt Windows ZIP (Recommended)

No Python installation or `pip install` is required - the release archive includes two standalone Windows executables alongside `data/map.mbtiles` and `data/route.gpx`:

* **`gps_tracker.exe` (Main GPS Tracker & Simulator App):** Launches the `720x720` offline map viewer, route simulator, and telemetry HUD. Double-click to run in simulator mode, or run `.\gps_tracker.exe --port COM3` in PowerShell for a live USB GPS dongle.
* **`fetch_tiles.exe` (Offline Map Tile Downloader & Database Builder):** Standalone console utility that connects to Esri ArcGIS Online World Street Map over the internet, creates or updates the SQLite `data/map.mbtiles` database, and populates a 4-tier zoom pyramid (`Z2-Z5` Global, `Z6-Z7` Continental US, `Z8-Z10` Arizona, and `Z11-Z15` Metro Phoenix) while automatically skipping any already-cached tiles. Run it only if you need to rebuild `data/map.mbtiles` from scratch or resume an interrupted download.

1. Download **`OfflineGPS-TrafficSIM-Python-v1.0.0-win.zip`** from the [v1.0.0 GitHub Release](https://github.com/cnaustin/OfflineGPS-TrafficSIM-Python/releases/tag/v1.0.0).
2. Right-click the downloaded `.zip` file, choose **Extract All...**, and open the extracted folder.
3. Double-click **`gps_tracker.exe`** to launch the tracker immediately.

> **Why does Windows show a "Windows protected your PC" (SmartScreen) warning?**  
> Because `gps_tracker.exe` and `fetch_tiles.exe` are newly compiled open-source executables without a paid commercial Authenticode code-signing certificate, Windows Defender SmartScreen displays an *"Unknown publisher"* prompt on first launch. To run them, click **More info** and then click **Run anyway** (or right-click the `.exe` -> **Properties** -> check **Unblock** -> **OK** before launching).

### Option 2: Clone & Run from Source

```powershell
pip install -r requirements.txt

# 1. Optional: Download offline map tiles into data/map.mbtiles
python fetch_tiles.py

# 2. Launch the simulator or connect a USB GPS dongle
python gps_tracker.py                  # Built-in GPS simulator mode
python gps_tracker.py --port COM3      # Live USB GPS dongle on COM3
python gps_tracker.py --gpx data/route.gpx  # Load a custom GPX course overlay
```

## Map Data & Attribution
* **Map Tiles:** Powered by [Esri ArcGIS Online World Street Map](https://arcgis.com) (`https://arcgisonline.com`), cached locally for offline playback via `fetch_tiles.py`.

## API Documentation
View the readable [Markdown API Reference](API.md) or the [Live HTML API Docs](https://cnaustin.github.io/OfflineGPS-TrafficSIM-Python/).

## Related Projects

* **Windows C17 + SDL2 Edition:** [OfflineGPS-TrafficSIM-C](https://github.com/cnaustin/OfflineGPS-TrafficSIM-C)
