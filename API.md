# API Reference

## `gps_tracker.py`

Offline GPS Tracker Simulator (Python + Pygame)
Windows desktop application and NMEA 0183 route simulator with offline SQLite .mbtiles maps.
Author: Christina Austin
Date: 12/31/2026

### `W`

Display window width in pixels (720px for Hackberry Pi CM5 square screen).

### `H`

Display window height in pixels (720px total).

### `HUD_H`

Bottom telemetry HUD bar height in pixels (140px).

### `MAP_H`

Active moving-map viewport height in pixels (580px).

### `lon_to_tile_x(lon: float, z: int) -> float`

Convert longitude in degrees to fractional Web Mercator X tile coordinate.

### `lat_to_tile_y(lat: float, z: int) -> float`

Convert latitude in degrees to fractional Web Mercator Y tile coordinate.

### `load_gpx(path: str) -> list[tuple[float, float]]`

Parse `<trkpt>` and `<rtept>` XML nodes from a GPX 1.1 file into `(lat, lon)` tuples.

### `nmea_to_dec(raw: str, hemi: str) -> float`

Convert NMEA DDMM.MMMM string and hemisphere to signed decimal degrees.

### `TileStore`

Read-only SQLite .mbtiles loader with a 64-slot LRU Pygame surface cache.

### `draw_trail(screen: pygame.surface.Surface, pts: list[tuple[float, float]], c_lat: float, c_lon: float, z: int, color: tuple)`

Convert (lat, lon) coordinates to screen pixels relative to (c_lat, c_lon) and draw a 3px polyline.

### `main()`

Initialize Pygame, connect USB GPS serial or simulator mode, and run the 60 FPS tracker loop.

## `fetch_tiles.py`

Offline Map Tile Fetcher (Pure Python Standard Library)
Populates data/map.mbtiles with global (Z2-Z5), US (Z6-Z7), Arizona (Z8-Z10),
and Metro Phoenix (Z11-Z15) street tiles, skipping already-cached tiles.
Author: Christina Austin
Date: 12/31/2026

### `TILE_HOST`

Define the REST endpoint URL template for ArcGIS's World Street Map layer.
The placeholders {z}, {y}, and {x} get replaced dynamically for each map tile during the download loop:
    {z}: Zoom level (e.g., 10 through 16).
    {y}: Tile row index (Note: ArcGIS uses {z}/{y}/{x} order—row before column—unlike OpenStreetMap's {z}/{x}/{y}).
    {x}: Tile column index.

### `TILE_PATH`

Create an HTTP header dictionary identifying the script (OfflineGPS-TrackerSIM/1.0) 
and the GitHub handle (cnaustin) when making web requests.
Public tile servers require a descriptive User-Agent header so they don't reject the 
download with an HTTP 403 Forbidden error 
(which happens when scripts send generic default Python user agents).

### `HEADERS`

No description provided.

### `lon_to_x(lon: float, z: int) -> int`

Convert longitude in degrees to clamped Web Mercator X tile index.
Shift binary bit by zoom places to compute total number of tiles spanning the entire globe at that zoom level.
Indices are zero-based so subtract 1.
Example (Phoenix, AZ: lon = -112.074000, z = 18):
  1. max_t   = (1 << 18) - 1 = 262,144 - 1 = 262,143  (2^18 = 262,144 columns)
  2. shifted = -112.074000 + 180.0 = 67.926000
  3. norm    = 67.926000 / 360.0 = 0.18868333
  4. scaled  = 0.18868333 * 262,144 = 49,462.2037
  5. x       = int(math.floor(49,462.2037)) = 49,462
  6. return  = max(0, min(262,143, 49,462)) = 49,462

### `lat_to_y(lat: float, z: int) -> int`

Convert latitude in degrees to clamped Web Mercator Y tile index.

Shift binary bit by zoom places to compute total number of rows spanning the entire globe at that zoom level.
Indices are zero-based so subtract 1.
Example (Phoenix, AZ: lat = 33.448400, z = 18):
  1. max_t   = (1 << 18) - 1 = 262,144 - 1 = 262,143  (2^18 = 262,144 rows)
  2. rad     = math.radians(33.448400) = 0.58378471
  3. merc_y  = math.log(math.tan(0.58378471) + 1.0 / math.cos(0.58378471)) = 0.62008294
  4. norm_y  = (1.0 - 0.62008294 / math.pi) / 2.0 = 0.40131074
  5. scaled  = 0.40131074 * 262,144 = 105,201.2014
  6. y       = int(math.floor(105,201.2014)) = 105,201
  7. return  = max(0, min(262,143, 105,201)) = 105,201

### `init_db(db_path: str) -> sqlite3.Connection`

Create or open an MBTiles SQLite database with standard schema tables.

Args:
    db_path: File path to the target .mbtiles database (e.g., "data/map.mbtiles").

Returns:
    An open sqlite3.Connection with the metadata table, tiles table, and tile_index ready.

### `download_box(conn: sqlite3.Connection, z_min: int, z_max: int, min_lat: float, max_lat: float, min_lon: float, max_lon: float, counts: list[int]) -> None`

Download all missing tiles inside a lat/lon bounding box for zoom range [z_min, z_max].

Args:
    conn: Open SQLite connection to the target .mbtiles database.
    z_min: Minimum zoom level to download (inclusive).
    z_max: Maximum zoom level to download (inclusive).
    min_lat: Southern latitude boundary in decimal degrees.
    max_lat: Northern latitude boundary in decimal degrees.
    min_lon: Western longitude boundary in decimal degrees.
    max_lon: Eastern longitude boundary in decimal degrees.
    counts: Two-element list tracking [downloaded_count, skipped_count].

### `main() -> None`

Create data/map.mbtiles and download a multi-zoom tile pyramid centered on Metro Phoenix.
