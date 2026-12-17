#!/usr/bin/env bash
# Run the viewer from the project folder: ./run.sh [file.md]
set -eu
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

if ! python3 -c "import gi; gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1'); from gi.repository import Gtk, Adw, Pango" >/dev/null 2>&1; then
    echo "Нет нужных библиотек GTK4/Libadwaita. Установите:" >&2
    echo "  sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 gir1.2-pango-1.0" >&2
    exit 1
fi

cd "$SCRIPT_DIR/src"
# Fullscreen by default; pass --window for a normal window.
exec python3 main.py "$@"
