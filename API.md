# API Reference

## `gps_tracker.py`
Windows desktop application and NMEA 0183 route simulator with offline SQLite `.mbtiles` maps.

* `lon_to_tile_x(lon: float, z: int) -> float` — Convert longitude in degrees to fractional Web Mercator X tile coordinate.
* `lat_to_tile_y(lat: float, z: int) -> float` — Convert latitude in degrees to fractional Web Mercator Y tile coordinate.
* `load_gpx(path: str) -> list[tuple[float, float]]` — Parse `<trkpt>` and `<rtept>` coordinates from a GPX 1.1 file.
* `nmea_to_dec(raw: str, hemi: str) -> float` — Convert NMEA `DDMM.MMMM` string and hemisphere to signed decimal degrees.
* `class TileStore(db_path: str)` — Read-only SQLite `.mbtiles` loader with a 64-slot `OrderedDict` LRU Pygame surface cache.
* `draw_trail(screen, pts, c_lat, c_lon, z, color)` — Project geographic points onto the 720×580 map viewport and draw a 3px polyline.
* `main()` — Entry point running the 60 FPS Pygame event, GPS serial/simulator, and HUD render loop.

## `fetch_tiles.py`
Zero-dependency offline map tile fetcher using Python's standard library (`urllib.request` + `sqlite3`).

* `lon_to_x(lon: float, z: int) -> int` — Convert longitude in degrees to clamped Web Mercator X tile index.
* `lat_to_y(lat: float, z: int) -> int` — Convert latitude in degrees to clamped Web Mercator Y tile index.
* `init_db(db_path: str) -> sqlite3.Connection` — Create or open an MBTiles SQLite database with standard schema tables.
* `download_box(conn, z_min, z_max, min_lat, max_lat, min_lon, max_lon, counts)` — Download all missing tiles inside a lat/lon bounding box for zoom range `[z_min, z_max]`.
* `main()` — Populates `data/map.mbtiles` with global (`Z2–Z5`), US (`Z6–Z7`), Arizona (`Z8–Z10`), and Metro Phoenix (`Z11–Z15`) street tiles.
