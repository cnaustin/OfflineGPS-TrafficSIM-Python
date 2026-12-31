"""
Offline Map Tile Fetcher (Pure Python Standard Library)
Populates data/map.mbtiles with global (Z2-Z5), US (Z6-Z7), Arizona (Z8-Z10),
and Metro Phoenix (Z11-Z15) street tiles, skipping already-cached tiles.
Author: Christina Austin
Date: 12/31/2026
"""
import math
import os
import sqlite3
import time
import urllib.request

TILE_HOST = "server." "arcgisonline." "com"
"""Hostname for Esri's ArcGIS Online World Street Map tile server."""

TILE_PATH = "/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}"
"""REST URL path template using {z} zoom, {y} Web Mercator row, and {x} column."""

HEADERS = {"User-Agent": "OfflineGPS-TrackerSIM/1.0 (cnaustin)"}
"""Identifying HTTP User-Agent header required by public tile servers."""


def lon_to_x(lon: float, z: int) -> int:
    """
    Convert longitude in degrees to a clamped Web Mercator X tile column index.

    Args:
        lon: Longitude in decimal degrees [-180.0, +180.0].
        z: Web Mercator zoom level (total columns = 2^z).

    Returns:
        Zero-based tile column index in [0, 2^z - 1].

    Example (Phoenix, AZ: lon = -112.074000, z = 18):
        max_t = (1 << 18) - 1 = 262,143 -> x = floor((67.926 / 360) * 262,144) = 49,462
    """
    max_t = (1 << z) - 1
    x = int(math.floor((lon + 180.0) / 360.0 * (1 << z)))
    return max(0, min(max_t, x))


def lat_to_y(lat: float, z: int) -> int:
    """
    Convert latitude in degrees to a clamped Web Mercator Y tile row index (North = 0).

    Args:
        lat: Latitude in decimal degrees [-85.0511, +85.0511].
        z: Web Mercator zoom level (total rows = 2^z).

    Returns:
        Zero-based tile row index in [0, 2^z - 1].

    Example (Phoenix, AZ: lat = 33.448400, z = 18):
        max_t = (1 << 18) - 1 = 262,143 -> y = floor(0.40131074 * 262,144) = 105,201
    """
    max_t = (1 << z) - 1
    rad = math.radians(lat)
    y = int(math.floor((1.0 - math.log(math.tan(rad) + 1.0 / math.cos(rad)) / math.pi) / 2.0 * (1 << z)))
    return max(0, min(max_t, y))


def init_db(db_path: str) -> sqlite3.Connection:
    """
    Create or open an MBTiles SQLite database with standard metadata and tiles tables.

    Args:
        db_path: File path to the target .mbtiles database (e.g., "data/map.mbtiles").

    Returns:
        Open sqlite3.Connection with schema tables and composite tile_index ready.
    """
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)

    # Create standard MBTiles tables and unique composite index for fast (z, x, y) lookups
    conn.execute("CREATE TABLE IF NOT EXISTS metadata (name TEXT, value TEXT);")
    conn.execute("CREATE TABLE IF NOT EXISTS tiles (zoom_level INTEGER, tile_column INTEGER, tile_row INTEGER, tile_data BLOB);")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS tile_index ON tiles (zoom_level, tile_column, tile_row);")
    conn.commit()
    return conn


def download_box(conn: sqlite3.Connection, z_min: int, z_max: int,
                 min_lat: float, max_lat: float, min_lon: float, max_lon: float,
                 counts: list[int]) -> None:
    """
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
    """
    for z in range(z_min, z_max + 1):
        # Convert geographic bounds into tile column [x0..x1] and row [y0..y1] ranges
        x0, x1 = lon_to_x(min_lon, z), lon_to_x(max_lon, z)
        y0, y1 = lat_to_y(max_lat, z), lat_to_y(min_lat, z)

        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                # Flip Web Mercator Y (top-down) to TMS Y (bottom-up) for MBTiles storage
                tms_y = ((1 << z) - 1) - y

                # Skip tile if already cached in SQLite
                exists = conn.execute(
                    "SELECT 1 FROM tiles WHERE zoom_level=? AND tile_column=? AND tile_row=? LIMIT 1;",
                    (z, x, tms_y),
                ).fetchone()
                if exists:
                    counts[1] += 1
                    continue

                # Fetch unflipped {z}/{y}/{x} tile from ArcGIS REST endpoint
                url = f"https://{TILE_HOST}" + TILE_PATH.format(z=z, y=y, x=x)
                req = urllib.request.Request(url, headers=HEADERS)

                try:
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        data = resp.read()
                    if data:
                        conn.execute(
                            "INSERT OR REPLACE INTO tiles (zoom_level, tile_column, tile_row, tile_data) VALUES (?, ?, ?, ?);",
                            (z, x, tms_y, data),
                        )
                        counts[0] += 1
                        # Batch SQLite commits every 25 tiles for speed and crash safety
                        if counts[0] % 25 == 0:
                            conn.commit()
                        print(f"\rNew: {counts[0]} | Skipped: {counts[1]} (Z{z} {x}/{y})...", end="", flush=True)
                        time.sleep(0.05)  # Polite 50 ms rate-limit delay
                except Exception:
                    pass


def main() -> None:
    """
    Populate data/map.mbtiles using a 4-tier progressive zoom pyramid centered on Metro Phoenix:
      - Z2-Z5:   Entire World Map (-85 to +85 lat, -180 to +180 lon)
      - Z6-Z7:   Continental US (24 to 50 lat, -125 to -66 lon)
      - Z8-Z10:  Arizona Statewide (31.3 to 37.0 lat, -114.8 to -109.0 lon)
      - Z11-Z15: Metro Phoenix street level (33.32 to 33.64 lat, -112.26 to -111.88 lon)
    """
    conn = init_db("data/map.mbtiles")
    counts = [0, 0]  # [downloaded, skipped]

    download_box(conn, 2, 5, -85.0, 85.0, -180.0, 180.0, counts)                # Entire World Map
    download_box(conn, 6, 7, 24.0, 50.0, -125.0, -66.0, counts)                 # Continental US
    download_box(conn, 8, 10, 31.3, 37.0, -114.8, -109.0, counts)               # Arizona Statewide
    download_box(conn, 11, 15, 33.3200, 33.6400, -112.2600, -111.8800, counts)  # Metro Phoenix

    conn.commit()
    conn.close()
    print(f"\nDone! Added {counts[0]} new tiles ({counts[1]} already cached) in data/map.mbtiles")
    input("\nPress Enter to exit...")


if __name__ == "__main__":
    main()