#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
HOME_DIR=${HOME:?HOME must be set}
APP_DIR="$HOME_DIR/.local/lib/muse-launcher"
DESKTOP_DIR="$HOME_DIR/.local/share/applications"
DESKTOP_FILE="$DESKTOP_DIR/muse-launcher-linux.desktop"

if ! command -v python3 >/dev/null 2>&1; then
    echo "Python 3 is required." >&2
    exit 1
fi
if ! python3 -c 'import tkinter' >/dev/null 2>&1; then
    echo "Tkinter is required (Debian/Ubuntu: sudo apt install python3-tk)." >&2
    exit 1
fi

mkdir -p "$APP_DIR" "$DESKTOP_DIR"
install -m 755 "$SCRIPT_DIR/muse_launcher.py" "$APP_DIR/muse_launcher.py"
install -m 644 "$SCRIPT_DIR/muse_launcher_core.py" "$APP_DIR/muse_launcher_core.py"

python3 - "$APP_DIR/muse_launcher.py" "$DESKTOP_FILE" <<'PY'
import sys

app_path, desktop_file = sys.argv[1:3]
def quote_exec(value):
    return '"' + value.replace('\\', '\\\\').replace('"', '\\"') + '"'

with open(desktop_file, 'w', encoding='utf-8') as out:
    out.write("[Desktop Entry]\n")
    out.write("Type=Application\n")
    out.write("Name=Muse Launcher\n")
    out.write("Comment=Open Muse accounts in isolated Chromium profiles\n")
    out.write("Exec=python3 {}\n".format(quote_exec(app_path)))
    out.write("TryExec=python3\n")
    out.write("Icon=applications-internet\n")
    out.write("Terminal=false\n")
    out.write("Categories=Network;Utility;\n")
PY
chmod 644 "$DESKTOP_FILE"

printf 'Installed Muse Launcher for Linux.\n'
printf 'Open it from your desktop application menu, or run: python3 "%s"\n' "$APP_DIR/muse_launcher.py"
