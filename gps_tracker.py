"""
Offline GPS Tracker Simulator (Python + Pygame)
Windows desktop application and NMEA 0183 route simulator with offline SQLite .mbtiles maps.
Author: Christina Austin
Date: 12/31/2026
"""
import argparse, io, math, os, sqlite3, time, xml.etree.ElementTree as ET
from collections import OrderedDict
from datetime import datetime
import pygame

__all__ = [
    "W", "H", "HUD_H", "MAP_H",
    "lon_to_tile_x", "lat_to_tile_y", "load_gpx", "nmea_to_dec",
    "TileStore", "draw_trail", "main",
]

try:
    import serial
except ImportError:
    serial = None

# Match Hackberry Pi CM5's 720×720 square touchscreen.
W = 720
"""Display window width in pixels (720px for Hackberry Pi CM5 square screen)."""
H = 720
"""Display window height in pixels (720px total)."""
HUD_H = 140
"""Bottom telemetry HUD bar height in pixels (140px)."""
MAP_H = H - HUD_H
"""Active moving-map viewport height in pixels (580px)."""


def lon_to_tile_x(lon: float, z: int) -> float:
    """Convert longitude in degrees to fractional Web Mercator X tile coordinate."""
    return (lon + 180.0) / 360.0 * (1 << z)


def lat_to_tile_y(lat: float, z: int) -> float:
    """Convert latitude in degrees to fractional Web Mercator Y tile coordinate."""
    rad = math.radians(lat)
    return (1.0 - math.log(math.tan(rad) + 1.0 / math.cos(rad)) / math.pi) / 2.0 * (1 << z)


def load_gpx(path: str) -> list[tuple[float, float]]:
    """Parse `<trkpt>` and `<rtept>` XML nodes from a GPX 1.1 file into `(lat, lon)` tuples."""
    if not os.path.exists(path):
        return []
    pts = []
    for elem in ET.parse(path).getroot().iter():
        if elem.tag.endswith(("trkpt", "rtept")) and "lat" in elem.attrib and "lon" in elem.attrib:
            pts.append((float(elem.attrib["lat"]), float(elem.attrib["lon"])))
    return pts


def nmea_to_dec(raw: str, hemi: str) -> float:
    """Convert NMEA DDMM.MMMM string and hemisphere to signed decimal degrees."""
    val = float(raw)
    deg = int(val // 100)
    dec = deg + (val - deg * 100.0) / 60.0
    return -dec if hemi in ("S", "W") else dec


class TileStore:
    """Read-only SQLite .mbtiles loader with a 64-slot LRU Pygame surface cache."""
    def __init__(self, db_path: str):
        """Open the SQLite .mbtiles database if present and initialize the 64-slot LRU surface cache."""
        self.conn = sqlite3.connect(db_path) if os.path.exists(db_path) else None
        """Active SQLite connection to the .mbtiles database, or None if the file is missing."""
        self.cache: OrderedDict[tuple[int, int, int], pygame.Surface] = OrderedDict()
        """In-memory OrderedDict storing up to 64 recently rendered 256x256 Pygame Surfaces."""
    def get_tile(self, z: int, x: int, y: int) -> pygame.Surface | None:
        """Return a 256x256 tile Surface from the 64-slot RAM cache or SQLite (TMS Y-flipped)."""
        key = (z, x, y)
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        if not self.conn:
            return None
        # Flip Y to TMS format, load tile BLOB from SQLite, and cache up to 64 surfaces in RAM
        tms_y = ((1 << z) - 1) - y
        row = self.conn.execute(
            "SELECT tile_data FROM tiles WHERE zoom_level=? AND tile_column=? AND tile_row=?",
            (z, x, tms_y),
        ).fetchone()
        if not row:
            return None
        surf = pygame.image.load(io.BytesIO(row[0])).convert()
        self.cache[key] = surf
        if len(self.cache) > 64:
            self.cache.popitem(last=False)
        return surf


def draw_trail(screen: pygame.Surface, pts: list[tuple[float, float]], c_lat: float, c_lon: float, z: int, color: tuple):
    """Convert (lat, lon) coordinates to screen pixels relative to (c_lat, c_lon) and draw a 3px polyline."""
    if len(pts) < 2:
        return
    cx_px, cy_px = lon_to_tile_x(c_lon, z) * 256.0, lat_to_tile_y(c_lat, z) * 256.0
    screen_pts = [
        (int(W / 2 + lon_to_tile_x(lon, z) * 256.0 - cx_px), int(MAP_H / 2 + lat_to_tile_y(lat, z) * 256.0 - cy_px))
        for lat, lon in pts
    ]
    pygame.draw.lines(screen, color, False, screen_pts, 3)


def main() -> None:
    """Initialize Pygame, connect USB GPS serial or simulator mode, and run the 60 FPS tracker loop."""
    # Example Terminal Usage: python gps_tracker.py --port COM3 --gpx data/route.gpx
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", default=None, help="Serial port (e.g. USB GPS dongle's serial port)")
    parser.add_argument("--gpx", default="data/route.gpx", help="Path to GPX overlay file")
    args = parser.parse_args()

    # Initialize Pygame, create the 720x720 display window, and load HUD fonts
    pygame.init()
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("Offline GPS Tracker Simulator (Python)")
    clock = pygame.time.Clock()
    font_lg = pygame.font.SysFont("consolas,dejavusansmono", 24)
    font_sm = pygame.font.SysFont("consolas,dejavusansmono", 16)

    # Open the offline SQLite map tile database 
    tiles = TileStore("data/map.mbtiles")

    # Read the GPX file and parse its trackpoints into a list of (lat/lon) coordinate pairs
    gpx_pts = load_gpx(args.gpx)

    # Boolean flag to draw a line segment between coordinates only if 2 points exist
    show_gpx = len(gpx_pts) > 1

    # Create a list of (lat/lon) pairs as the live position moves
    trail: list[tuple[float, float]] = []

    # Open 9600-baud serial connection if a GPS dongle port was provided and serial library imported cleanly
    ser = serial.Serial(args.port, 9600, timeout=0) if (args.port and serial) else None

    # If no real USB GPS serial port is open default ot simulated movement
    use_sim = ser is None

    ''' Initialize two tracking variables used only in simulation mode: 
        sim_angle (current angle around a simulated loop/circle) 
        sim_timer (step/frame counter for updating simulated coordinates).
        '''
    sim_angle, sim_timer = 0.0, 0

    ''' Initial values for all live navigation state variables:
        lat = 33.448400, lon = -112.074000: Starting map center coordinates (Phoenix, AZ).
        speed_mph = 0.0: Current ground speed in miles per hour.
        heading = 0.0: Compass direction of travel in degrees (0.0 = North).
        sats = 0: Number of locked GPS satellites.
        has_fix = False: Boolean indicating whether a valid GPS satellite lock (A / fix) has been acquired yet.
        zoom = 15: Initial map tile zoom level (neighborhood/street-level detail). 
    '''
    lat, lon, speed_mph, heading, sats, has_fix, zoom = 33.448400, -112.074000, 0.0, 0.0, 0, False, 15

    ''' Create a 48×48 pixel invisible rectangle in the top-right corner of the screen 
        (x = 656, y = 16 on a 720×720 display, leaving a 16px margin from the right and 
        top edges for the + zoom button
    '''
    zoom_in = pygame.Rect(W - 64, 16, 48, 48)

    '''Create a second 48×48 pixel rectangle directly below zoom_in (x = 656, y = 72, 
       leaving an 8px vertical gap between the two buttons) for the - zoom button
    '''
    zoom_out = pygame.Rect(W - 64, 72, 48, 48)

    # Receive Buffer that collects partial text chunks arriving over the USB serial port
    rx_buf = ""

    ''' Run the main 60 FPS application loop and process: 
        - Window close events
        - Keyboard shortcuts (Esc, C, G, +, -)
        - Mouse/touchscreen clicks on the + and - zoom buttons.
    '''
    running = True
    while running:
        # Cap the loop at 60 frames per second
        dt = clock.tick(60)
        # Pull every queued user input or window event (e) that happened since the last frame
        for e in pygame.event.get():
            # Exit the loop if the user clicks the window's X button (pygame.QUIT) or presses the Esc key (pygame.K_ESCAPE)
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                running = False
            elif e.type == pygame.KEYDOWN:
                # Clear all recorded breadcrumb points from trail
                if e.key == pygame.K_c:
                    trail.clear()
                # Toggle the GPX route overlay (show_gpx) on or off
                elif e.key == pygame.K_g and len(gpx_pts) > 1:
                    show_gpx = not show_gpx
                # Zoom in by 1 level up to a maximum zoom of 18
                elif e.key in (pygame.K_EQUALS, pygame.K_PLUS) and zoom < 18:
                    zoom += 1
                # Zoom out by 1 level down to a minimum zoom of 2
                elif e.key == pygame.K_MINUS and zoom > 2:
                    zoom -= 1
            elif e.type == pygame.MOUSEBUTTONDOWN:
                # Check if the click/tap coordinates (e.pos) landed inside the zoom_in button rectangle and zooms in up to level 18
                if zoom_in.collidepoint(e.pos) and zoom < 18:
                    zoom += 1
                # Checks if the click/tap coordinates landed inside the zoom_out button rectangle and zooms out down to level 2
                elif zoom_out.collidepoint(e.pos) and zoom > 2:
                    zoom -= 1

        # Step 10 Hz circular route simulator or parse incoming $GPRMC/$GPGGA NMEA serial sentences
        if use_sim:
            sim_timer += dt
            if sim_timer >= 100:
                sim_timer = 0
                sim_angle += 0.015
                p_lat, p_lon = lat, lon
                lat = 33.448400 + 0.0045 * math.sin(sim_angle)
                lon = -112.074000 + 0.0045 * math.cos(sim_angle)
                speed_mph, sats, has_fix = 14.2, 9, True
                heading = math.degrees(math.atan2(lon - p_lon, lat - p_lat)) % 360.0
        else:
            rx_buf += ser.read(256).decode("ascii", errors="ignore")
            while "\n" in rx_buf:
                line, rx_buf = rx_buf.split("\n", 1)
                f = line.split("*")[0].strip().split(",")
                if len(f) >= 9 and f[0] in ("$GPRMC", "$GNRMC"):
                    has_fix = f[2] == "A"
                    if has_fix:
                        lat, lon = nmea_to_dec(f[3], f[4]), nmea_to_dec(f[5], f[6])
                        speed_mph = float(f[7] or 0) * 1.15078
                        heading = float(f[8] or heading)
                elif len(f) >= 8 and f[0] in ("$GPGGA", "$GNGGA"):
                    has_fix = int(f[6] or 0) > 0
                    sats = int(f[7] or 0)

        # Record breadcrumb point if moved > ~2m (capped at 2,048 points)
        if has_fix and (not trail or abs(lat - trail[-1][0]) > 0.00002 or abs(lon - trail[-1][1]) > 0.00002):
            trail.append((lat, lon))
            if len(trail) > 2048:
                trail.pop(0)

        # Compute sub-tile pixel offsets (ox, oy) and blit a 5x5 grid of 256x256 map tiles
        screen.fill((232, 236, 230))
        ex, ey = lon_to_tile_x(lon, zoom), lat_to_tile_y(lat, zoom)
        cx, cy = math.floor(ex), math.floor(ey)
        ox, oy = int((ex - cx) * 256), int((ey - cy) * 256)

        for dx in range(-2, 3):
            for dy in range(-2, 3):
                dst = pygame.Rect(W // 2 - ox + dx * 256, MAP_H // 2 - oy + dy * 256, 256, 256)
                surf = tiles.get_tile(zoom, cx + dx, cy + dy)
                if surf:
                    screen.blit(surf, dst)
                else:
                    pygame.draw.rect(screen, (205, 212, 202), dst, 1)

        # Render orange GPX course, blue live breadcrumb trail, and centered marker
        if show_gpx:
            draw_trail(screen, gpx_pts, lat, lon, zoom, (255, 130, 0))
        draw_trail(screen, trail, lat, lon, zoom, (25, 115, 232))

        # Draw translucent accuracy halo, red position dot, and white heading pointer
        mc = (W // 2, MAP_H // 2)
        halo = pygame.Surface((68, 68), pygame.SRCALPHA)
        pygame.draw.circle(halo, (220, 45, 45, 55), (34, 34), 32)
        screen.blit(halo, (mc[0] - 34, mc[1] - 34))
        pygame.draw.circle(screen, (225, 40, 40), mc, 12)
        hrad = math.radians(heading - 90.0)
        pygame.draw.line(screen, (255, 255, 255), mc, (mc[0] + int(math.cos(hrad) * 26), mc[1] + int(math.sin(hrad) * 26)), 2)

        # Touch zoom buttons
        pygame.draw.rect(screen, (35, 38, 42), zoom_in)
        pygame.draw.rect(screen, (35, 38, 42), zoom_out)
        screen.blit(font_lg.render("+", True, (245, 245, 245)), (zoom_in.x + 17, zoom_in.y + 10))
        screen.blit(font_lg.render("-", True, (245, 245, 245)), (zoom_out.x + 17, zoom_out.y + 10))

        # Draw bottom 140px telemetry HUD: coordinates, fix/sats/speed/zoom status, and local clock
        pygame.draw.rect(screen, (24, 27, 31), (0, MAP_H, W, HUD_H))
        now = datetime.now()
        lat_s = f"LAT: {abs(lat):10.6f} {'N' if lat >= 0 else 'S'}"
        lon_s = f"LON: {abs(lon):10.6f} {'E' if lon >= 0 else 'W'}"
        st_s = f"{'SIM' if use_sim else ('LOCK' if has_fix else 'WAIT')} | {sats} SATS | {speed_mph:.1f} MPH | Z{zoom} | GPX:{'ON' if show_gpx else 'OFF'}"
        screen.blit(font_lg.render(lat_s, True, (80, 220, 245)), (20, MAP_H + 18))
        screen.blit(font_lg.render(lon_s, True, (80, 220, 245)), (20, MAP_H + 54))
        screen.blit(font_sm.render(st_s, True, (90, 230, 120)), (20, MAP_H + 98))
        screen.blit(font_lg.render(now.strftime("%I:%M:%S %p"), True, (245, 245, 245)), (W - 210, MAP_H + 18))
        screen.blit(font_sm.render(now.strftime("%m/%d/%Y"), True, (170, 175, 180)), (W - 140, MAP_H + 56))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()

