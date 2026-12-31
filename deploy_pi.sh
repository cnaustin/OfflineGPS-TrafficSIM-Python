#!/usr/bin/env bash
# ==============================================================================
# One-Click Deployment Script for Hackberry Pi CM5 (ARM64 Linux)
# Installs Pygame + PySerial, configures USB GPS serial permissions, populates
# offline map tiles if missing, and creates a launcher / optional autostart.
# Author: Christina Austin
# Date: 12/31/2026
# ==============================================================================
set -e

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$APP_DIR"

echo "=== [1/4] Installing system dependencies (Pygame, PySerial, DejaVu font) ==="
sudo apt-get update
sudo apt-get install -y python3-pygame python3-serial fonts-dejavu-core

echo "=== [2/4] Adding user '$USER' to 'dialout' group for USB GPS access ==="
sudo usermod -a -G dialout "$USER" || true

echo "=== [3/4] Checking offline map database (data/map.mbtiles) ==="
if [ ! -f "$APP_DIR/data/map.mbtiles" ]; then
    echo "data/map.mbtiles not found locally. Downloading offline tiles via fetch_tiles.py..."
    python3 "$APP_DIR/fetch_tiles.py"
else
    echo "Found existing data/map.mbtiles ($(du -h "$APP_DIR/data/map.mbtiles" | cut -f1))."
fi

echo "=== [4/4] Creating smart launcher script (run_tracker.sh) & desktop entry ==="
cat << 'EOF' > "$APP_DIR/run_tracker.sh"
#!/usr/bin/env bash
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$APP_DIR"

# Auto-detect USB GPS dongle (/dev/ttyACM0 or /dev/ttyUSB0); fallback to simulator mode
if [ -e /dev/ttyACM0 ]; then
    exec python3 "$APP_DIR/gps_tracker.py" --port /dev/ttyACM0 "$@"
elif [ -e /dev/ttyUSB0 ]; then
    exec python3 "$APP_DIR/gps_tracker.py" --port /dev/ttyUSB0 "$@"
else
    exec python3 "$APP_DIR/gps_tracker.py" "$@"
fi
EOF
chmod +x "$APP_DIR/run_tracker.sh"

# Create Desktop shortcut if Desktop folder exists
if [ -d "$HOME/Desktop" ]; then
    cat << EOF > "$HOME/Desktop/OfflineGPS.desktop"
[Desktop Entry]
Type=Application
Name=Offline GPS Tracker
Comment=720x720 Offline GPS Tracker & Route Simulator
Exec=$APP_DIR/run_tracker.sh
Path=$APP_DIR
Terminal=false
Categories=Utility;Geography;
EOF
    chmod +x "$HOME/Desktop/OfflineGPS.desktop"
fi

# Optional: pass --autostart to launch automatically on desktop login
if [ "${1:-}" = "--autostart" ]; then
    mkdir -p "$HOME/.config/autostart"
    cat << EOF > "$HOME/.config/autostart/offline-gps.desktop"
[Desktop Entry]
Type=Application
Name=Offline GPS Tracker
Exec=$APP_DIR/run_tracker.sh
Path=$APP_DIR
X-GNOME-Autostart-enabled=true
EOF
    echo "Enabled desktop autostart at $HOME/.config/autostart/offline-gps.desktop"
fi

echo "=== Deployment Complete! ==="
echo "Run './run_tracker.sh' now (or log out/in once if this was your first time added to 'dialout')."
