#!/usr/bin/env bash
# Install to ~/.local: command graphiten-md-viewer + application menu entry.
set -eu

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
SRC_DIR="$APP_DIR/src"
PREFIX="${PREFIX:-$HOME/.local}"

BIN_DIR="$PREFIX/bin"
APPS_DIR="$PREFIX/share/applications"
ICONS_DIR="$PREFIX/share/icons/hicolor/scalable/apps"
LIB_DIR="$PREFIX/lib/graphiten-md-viewer"

if ! python3 -c "import gi; gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1'); from gi.repository import Gtk, Adw, Pango" >/dev/null 2>&1; then
    echo "Нет GTK4/Libadwaita для Python. Установите:" >&2
    echo "  sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 gir1.2-pango-1.0" >&2
    exit 1
fi

mkdir -p "$BIN_DIR" "$APPS_DIR" "$ICONS_DIR" "$LIB_DIR"

for f in info.py mdparse.py mdrender.py style.py main.py; do
    install -m 644 "$SRC_DIR/$f" "$LIB_DIR/$f"
done

printf '#!/usr/bin/env bash\nexec python3 %q "$@"\n' "$LIB_DIR/main.py" > "$BIN_DIR/graphiten-md-viewer"
chmod 755 "$BIN_DIR/graphiten-md-viewer"

install -m 644 "$APP_DIR/io.graphiten.mdviewer.desktop" "$APPS_DIR/io.graphiten.mdviewer.desktop"
install -m 644 "$APP_DIR/build/deb_build/io.graphiten.mdviewer.svg" \
    "$ICONS_DIR/io.graphiten.mdviewer.svg"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t -f "$PREFIX/share/icons/hicolor" >/dev/null 2>&1 || true
fi

echo "Graphiten Midnight Viewer установлен:"
echo "  Команда: $BIN_DIR/graphiten-md-viewer"
echo "  Меню:    $APPS_DIR/io.graphiten.mdviewer.desktop"
