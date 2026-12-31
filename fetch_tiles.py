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

# Define the domain name (https://arcgisonline.com) of Esri's ArcGIS Online map tile server
TILE_HOST = "server." "arcgisonline." "com"

''' Define the REST endpoint URL template for ArcGIS's World Street Map layer.
    The placeholders {z}, {y}, and {x} get replaced dynamically for each map tile during the download loop:
	{z}: Zoom level (e.g., 10 through 16).
	{y}: Tile row index (Note: ArcGIS uses {z}/{y}/{x} order—row before column—unlike OpenStreetMap's {z}/{x}/{y}).
	{x}: Tile column index.
'''
TILE_PATH = "/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}"

''' Create an HTTP header dictionary identifying the script (OfflineGPS-TrackerSIM/1.0) 
    and the GitHub handle (cnaustin) when making web requests.
    Public tile servers require a descriptive User-Agent header so they don't reject the 
    download with an HTTP 403 Forbidden error 
    (which happens when scripts send generic default Python user agents).
'''
HEADERS = {"User-Agent": "OfflineGPS-TrackerSIM/1.0 (cnaustin)"}


def lon_to_x(lon: float, z: int) -> int:
    ''' Convert longitude in degrees to clamped Web Mercator X tile index.
        Shift binary bit by zoom places to compute total number of tiles spanning the entire globe at that zoom level.
        Indices are zero-based so subtract 1.
        Example (Phoenix, AZ: lon = -112.074000, z = 18):
          1. max_t   = (1 << 18) - 1 = 262,144 - 1 = 262,143  (2^18 = 262,144 columns)
          2. shifted = -112.074000 + 180.0 = 67.926000
          3. norm    = 67.926000 / 360.0 = 0.18868333
          4. scaled  = 0.18868333 * 262,144 = 49,462.2037
          5. x       = int(math.floor(49,462.2037)) = 49,462
          6. return  = max(0, min(262,143, 49,462)) = 49,462
    '''
    max_t = (1 << z) - 1
    x = int(math.floor((lon + 180.0) / 360.0 * (1 << z)))
    return max(0, min(max_t, x))


def lat_to_y(lat: float, z: int) -> int:
    ''' Convert latitude in degrees to clamped Web Mercator Y tile index.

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
    '''
    max_t = (1 << z) - 1
    rad = math.radians(lat)
    y = int(math.floor((1.0 - math.log(math.tan(rad) + 1.0 / math.cos(rad)) / math.pi) / 2.0 * (1 << z)))
    return max(0, min(max_t, y))


def init_db(db_path: str) -> sqlite3.Connection:
    """
    Create or open an MBTiles SQLite database with standard schema tables.

    Args:
        db_path: File path to the target .mbtiles database (e.g., "data/map.mbtiles").

    Returns:
        An open sqlite3.Connection with the metadata table, tiles table, and tile_index ready.
    """
    # Ensure the parent directory (e.g., "data/") exists before creating the database file
    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    # Open the existing SQLite database or create a new one at db_path
    conn = sqlite3.connect(db_path)

    # Create the standard MBTiles metadata table and binary tile storage table
    conn.execute("CREATE TABLE IF NOT EXISTS metadata (name TEXT, value TEXT);")
    conn.execute("CREATE TABLE IF NOT EXISTS tiles (zoom_level INTEGER, tile_column INTEGER, tile_row INTEGER, tile_data BLOB);")

    # Add a unique composite index so tile lookups are instant and duplicates are prevented
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS tile_index ON tiles (zoom_level, tile_column, tile_row);")

    # Commit the schema changes to disk and return the active database connection
    conn.commit()
    return conn


def download_box(conn: sqlite3.Connection, z_min: int, z_max: int,
                 min_lat: float, max_lat: float, min_lon: float, max_lon: float,
                 counts: list[int]) -> None:
    """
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
    """
    # Step through each zoom level in the requested range (inclusive)
    for z in range(z_min, z_max + 1):
        # Convert west/east longitudes into leftmost (x0) and rightmost (x1) tile columns
        x0, x1 = lon_to_x(min_lon, z), lon_to_x(max_lon, z)
        # Convert north/south latitudes into topmost (y0) and bottommost (y1) tile rows (North = 0)
        y0, y1 = lat_to_y(max_lat, z), lat_to_y(min_lat, z)

        # Iterate across every column and row inside the bounding box
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                # Flip Web Mercator Y (top-to-bottom) to TMS Y (bottom-to-top) for MBTiles storage
                tms_y = ((1 << z) - 1) - y

                # Skip downloading if this tile is already stored in the local database
                exists = conn.execute(
                    "SELECT 1 FROM tiles WHERE zoom_level=? AND tile_column=? AND tile_row=? LIMIT 1;",
                    (z, x, tms_y),
                ).fetchone()

                if exists:
                    counts[1] += 1
                    continue

                # Build the ArcGIS REST tile URL using unflipped Web Mercator {z}/{y}/{x} coordinates
                url = f"https://{TILE_HOST}" + TILE_PATH.format(z=z, y=y, x=x)
                req = urllib.request.Request(url, headers=HEADERS)

                try:
                    # Fetch raw PNG/JPEG tile bytes with a 10-second network timeout
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        data = resp.read()

                    if data:
                        # Store the tile image BLOB in SQLite using TMS row coordinates
                        conn.execute(
                            "INSERT OR REPLACE INTO tiles (zoom_level, tile_column, tile_row, tile_data) VALUES (?, ?, ?, ?);",
                            (z, x, tms_y, data),
                        )
                        counts[0] += 1

                        # Commit every 25 tiles to balance disk I/O speed with crash safety
                        if counts[0] % 25 == 0:
                            conn.commit()

                        # Overwrite the same console line with live download/skip progress
                        print(f"\rNew: {counts[0]} | Skipped: {counts[1]} (Z{z} {x}/{y})...", end="", flush=True)
                        # Pause 50 ms between requests to stay polite to the tile server
                        time.sleep(0.05)
                except Exception:
                    # Ignore transient network errors or missing tiles and continue the batch
                    pass



''' Build a multi-zoom offline map database (data/map.mbtiles) in four progressive bounding boxes—starting with low-zoom 
    global tiles and zooming all the way down to street-level (e.g., Metro Phoenix) while tracking and reporting how many 
    new tiles were downloaded versus already cached.

    How the 4-Tier Bounding Box Strategy Works

    Instead of downloading zoom level 15 for the entire planet (which would take terabytes), main() uses a pyramid approach:
    • Zoom 2-5 (Global): Lets you zoom all the way out to see the whole world (-85° to +85° lat, -180° to +180° lon) using very few tiles.
    • Zoom 6-7 (Continental US): Covers North America / US states (24°-50° N, -125°--66° W) at regional highway scale.
    • Zoom 8-10 (Arizona Statewide): Covers all of Arizona (31.3°-37.0° N, -114.8°–-109.0° W) at county/city scale.
    • Zoom 11-15 (Metro Phoenix): Downloads high-detail neighborhood and street tiles (33.32°-33.64° N, -112.26°–-111.88° W) around 
      default Phoenix coordinates (33.4484, -112.0740).
'''
def main() -> None:
    """Create data/map.mbtiles and download a multi-zoom tile pyramid centered on Metro Phoenix."""
    # Open (or create) the SQLite MBTiles database and initialize required tables
    conn = init_db("data/map.mbtiles")

    # Track [newly_downloaded_tiles, already_cached_tiles] across all bounding boxes
    counts = [0, 0]  # [downloaded, skipped]

    # Download progressively smaller geographic boxes as zoom detail increases
    download_box(conn, 2, 5, -85.0, 85.0, -180.0, 180.0, counts)                # Entire World Map (low zoom)
    download_box(conn, 6, 7, 24.0, 50.0, -125.0, -66.0, counts)                 # Continental US (regional zoom)
    download_box(conn, 8, 10, 31.3, 37.0, -114.8, -109.0, counts)               # Arizona Statewide (state zoom)
    download_box(conn, 11, 15, 33.3200, 33.6400, -112.2600, -111.8800, counts)  # Metro Phoenix (street-level zoom)

    # Flush any remaining SQLite transactions to disk, close the connection, and print summary stats
    conn.commit()
    conn.close()
    print(f"\nDone! Added {counts[0]} new tiles ({counts[1]} already cached) in data/map.mbtiles")


if __name__ == "__main__":
    main()
