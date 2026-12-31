# OfflineGPS-TrafficSIM-Python

[![Release](https://img.shields.io/badge/release-v1.0.0-blue)](https://github.com/cnaustin/OfflineGPS-TrafficSIM-Python/releases/tag/v1.0.0) [![Python](https://img.shields.io/badge/Python-3.10%2B%20%2B%20Pygame-3776AB)](https://cnaustin.github.io/OfflineGPS-TrafficSIM-Python/) ![Platform](https://img.shields.io/badge/platform-Windows-0078D6)

**Author:** Christina Austin (`@cnaustin`)  
**Date:** 12/31/2026  
**Platform:** Windows (Python 3 + Pygame)

A lightweight Windows desktop offline GPS tracker and NMEA 0183 route simulator written in **Python** and **Pygame**. Displays a 720×720 moving map canvas paired with a real-time coordinate, speed, satellite, and local-time telemetry HUD.

## Screenshots

![image_0](images/image_0.png)

![image_2](images/image_2.png)

![image_3](images/image_3.png)

![image_4](images/image_4.png)

## Features
* **720×720 Map & Telemetry HUD:** Combines a 720×580 moving map canvas with a 140px bottom status bar displaying live **Latitude/Longitude**, **Local Time & Date**, **Speed (MPH)**, **Satellite Count**, and **Zoom Level**.
* **SDL2-Backed Pygame Engine:** Built on **Pygame**, which wraps **Simple DirectMedia Layer 2 (SDL2)**—a cross-platform hardware abstraction layer—for low-latency, hardware-accelerated 2D graphics blitting, window management, and keyboard input without OS-specific boilerplate.
* **Offline SQLite `.mbtiles` Map Engine:** Renders 256×256 Web Mercator map tiles from `data/map.mbtiles` using a **64-slot `OrderedDict` LRU surface cache** for smooth 60 FPS panning from global zoom (`Z2`) down to street level (`Z18`).
* **USB GPS Serial & Built-In Simulator:** Parses live NMEA 0183 (``/`` and ``/``) sentences over Windows `COM` ports via `pyserial`, or runs a built-in circular route simulator (`SIM`) when no GPS receiver is attached.
* **GPX Course Overlay & Live Breadcrumb Trail:** Renders planned `.gpx` 1.1 tracks (`<trkpt>` / `<rtept>`) as an **orange** course overlay alongside a live **blue** breadcrumb trail behind a centered, heading-rotated position marker.
* **Standalone Offline Tile Fetcher (`fetch_tiles.py`):** Zero-dependency Python script that pre-caches regional and global street tiles from **Esri's ArcGIS Online World Street Map** service (`https://arcgisonline.com`) into `data/map.mbtiles`.

## Controls
* **`+` / `-`** (or top-right buttons): Zoom in / out (Zoom levels 2–18)
* **`G`**: Toggle planned `.gpx` route overlay on/off
* **`C`**: Clear live breadcrumb trail
* **`ESC`**: Quit application

## Setup & Run (Windows)

### Option 1: Download & Run Prebuilt Windows ZIP (Recommended)

Everything needed to run offline (`gps_tracker.py`, `fetch_tiles.py`, `requirements.txt`, `data/map.mbtiles`, and `data/route.gpx`) is packaged in the release archive:

1. Download **`OfflineGPS-TrafficSIM-Python-v1.0.0-win.zip`** from the [v1.0.0 GitHub Release](https://github.com/cnaustin/OfflineGPS-TrafficSIM-Python/releases/tag/v1.0.0).
2. Right-click the downloaded `.zip` file, select **Extract All...**, and open a terminal inside the extracted folder.
3. Install dependencies and launch:
   ```powershell
   pip install -r requirements.txt
   python gps_tracker.py
   ```

> **Note on Windows SmartScreen / Downloaded Archive Warnings:**  
> Windows marks files downloaded from the internet with a *Mark of the Web* (`Zone.Identifier`), which may trigger a security prompt when extracting or running scripts/executables from an unsigned release archive. Extracting via **Extract All...** (or checking **Unblock** under the `.zip` file's **Properties** before extracting) clears the warning cleanly.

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
