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

### `main() -> None`

Initialize Pygame, connect USB GPS serial or simulator mode, and run the 60 FPS tracker loop.

## `fetch_tiles.py`

Offline Map Tile Fetcher (Pure Python Standard Library)
Populates data/map.mbtiles with global (Z2-Z5), US (Z6-Z7), Arizona (Z8-Z10),
and Metro Phoenix (Z11-Z15) street tiles, skipping already-cached tiles.
Author: Christina Austin
Date: 12/31/2026

### `TILE_HOST`

Hostname for Esri's ArcGIS Online World Street Map tile server.

### `TILE_PATH`

REST URL path template using {z} zoom, {y} Web Mercator row, and {x} column.

### `HEADERS`

Identifying HTTP User-Agent header required by public tile servers.

### `lon_to_x(lon: float, z: int) -> int`

Convert longitude in degrees to a clamped Web Mercator X tile column index.

Args:
    lon: Longitude in decimal degrees [-180.0, +180.0].
    z: Web Mercator zoom level (total columns = 2^z).

Returns:
    Zero-based tile column index in [0, 2^z - 1].

Example (Phoenix, AZ: lon = -112.074000, z = 18):
    max_t = (1 << 18) - 1 = 262,143 -> x = floor((67.926 / 360) * 262,144) = 49,462

### `lat_to_y(lat: float, z: int) -> int`

Convert latitude in degrees to a clamped Web Mercator Y tile row index (North = 0).

Args:
    lat: Latitude in decimal degrees [-85.0511, +85.0511].
    z: Web Mercator zoom level (total rows = 2^z).

Returns:
    Zero-based tile row index in [0, 2^z - 1].

Example (Phoenix, AZ: lat = 33.448400, z = 18):
    max_t = (1 << 18) - 1 = 262,143 -> y = floor(0.40131074 * 262,144) = 105,201

### `init_db(db_path: str) -> sqlite3.Connection`

Create or open an MBTiles SQLite database with standard metadata and tiles tables.

Args:
    db_path: File path to the target .mbtiles database (e.g., "data/map.mbtiles").

Returns:
    Open sqlite3.Connection with schema tables and composite tile_index ready.

### `download_box(conn: sqlite3.Connection, z_min: int, z_max: int, min_lat: float, max_lat: float, min_lon: float, max_lon: float, counts: list[int]) -> None`

Download all missing PNG/JPEG tiles inside a lat/lon bounding box for [z_min, z_max].

Args:
    conn: Open SQLite connection to the target .mbtiles database.
    z_min: Minimum zoom level (inclusive).
    z_max: Maximum zoom level (inclusive).
    min_lat: Southern latitude bound in decimal degrees.
    max_lat: Northern latitude bound in decimal degrees.
    min_lon: Western longitude bound in decimal degrees.
    max_lon: Eastern longitude bound in decimal degrees.
    counts: Mutable [downloaded_count, skipped_count] progress tracker.

### `main() -> None`

Populate data/map.mbtiles using a 4-tier progressive zoom pyramid centered on Metro Phoenix:
  - Z2-Z5:   Entire World Map (-85 to +85 lat, -180 to +180 lon)
  - Z6-Z7:   Continental US (24 to 50 lat, -125 to -66 lon)
  - Z8-Z10:  Arizona Statewide (31.3 to 37.0 lat, -114.8 to -109.0 lon)
  - Z11-Z15: Metro Phoenix street level (33.32 to 33.64 lat, -112.26 to -111.88 lon)
