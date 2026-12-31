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

try:
    import serial
except ImportError:
    serial = None

W, H, HUD_H = 720, 720, 140
MAP_H = H - HUD_H


def lon_to_tile_x(lon: float, z: int) -> float:
    """Convert longitude in degrees to fractional Web Mercator X tile coordinate."""
    return (lon + 180.0) / 360.0 * (1 << z)


def lat_to_tile_y(lat: float, z: int) -> float:
    """Convert latitude in degrees to fractional Web Mercator Y tile coordinate."""
    rad = math.radians(lat)
    return (1.0 - math.log(math.tan(rad) + 1.0 / math.cos(rad)) / math.pi) / 2.0 * (1 << z)


def load_gpx(path: str) -> list[tuple[float, float]]:
    """Parse <trkpt> and <rtept> coordinates from a GPX 1.1 file."""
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
        self.conn = sqlite3.connect(db_path) if os.path.exists(db_path) else None
        self.cache: OrderedDict[tuple[int, int, int], pygame.Surface] = OrderedDict()

    def get_tile(self, z: int, x: int, y: int) -> pygame.Surface | None:
        key = (z, x, y)
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        if not self.conn:
            return None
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
    """Project geographic points onto the 720x580 map viewport and draw a 3px polyline."""
    if len(pts) < 2:
        return
    cx_px, cy_px = lon_to_tile_x(c_lon, z) * 256.0, lat_to_tile_y(c_lat, z) * 256.0
    screen_pts = [
        (int(W / 2 + lon_to_tile_x(lon, z) * 256.0 - cx_px), int(MAP_H / 2 + lat_to_tile_y(lat, z) * 256.0 - cy_px))
        for lat, lon in pts
    ]
    pygame.draw.lines(screen, color, False, screen_pts, 3)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", default=None, help="Serial port (e.g. COM3 or /dev/ttyACM0)")
    parser.add_argument("--gpx", default="data/route.gpx", help="Path to GPX overlay file")
    args = parser.parse_args()

    pygame.init()
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("Offline GPS Tracker Simulator (Python)")
    clock = pygame.time.Clock()
    font_lg = pygame.font.SysFont("consolas,dejavusansmono", 24)
    font_sm = pygame.font.SysFont("consolas,dejavusansmono", 16)

    tiles = TileStore("data/map.mbtiles")
    gpx_pts = load_gpx(args.gpx)
    show_gpx = len(gpx_pts) > 1
    trail: list[tuple[float, float]] = []

    ser = serial.Serial(args.port, 9600, timeout=0) if (args.port and serial) else None
    use_sim = ser is None
    sim_angle, sim_timer = 0.0, 0
    lat, lon, speed_mph, heading, sats, has_fix, zoom = 33.448400, -112.074000, 0.0, 0.0, 0, False, 15

    zoom_in = pygame.Rect(W - 64, 16, 48, 48)
    zoom_out = pygame.Rect(W - 64, 72, 48, 48)
    rx_buf = ""

    running = True
    while running:
        dt = clock.tick(60)
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                running = False
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_c:
                    trail.clear()
                elif e.key == pygame.K_g and len(gpx_pts) > 1:
                    show_gpx = not show_gpx
                elif e.key in (pygame.K_EQUALS, pygame.K_PLUS) and zoom < 18:
                    zoom += 1
                elif e.key == pygame.K_MINUS and zoom > 2:
                    zoom -= 1
            elif e.type == pygame.MOUSEBUTTONDOWN:
                if zoom_in.collidepoint(e.pos) and zoom < 18:
                    zoom += 1
                elif zoom_out.collidepoint(e.pos) and zoom > 2:
                    zoom -= 1

        # Update GPS via simulator or live NMEA serial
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

        if has_fix and (not trail or abs(lat - trail[-1][0]) > 0.00002 or abs(lon - trail[-1][1]) > 0.00002):
            trail.append((lat, lon))
            if len(trail) > 2048:
                trail.pop(0)

        # Render moving 5x5 map tile grid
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

        # Bottom 140px HUD bar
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

