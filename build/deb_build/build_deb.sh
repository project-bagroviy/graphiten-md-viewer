#!/usr/bin/env bash
# Build the .deb package: ./build/deb_build/build_deb.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_SRC_DIR="$(cd "$SCRIPT_DIR/../../src" && pwd)"
APP_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

PKG_NAME="graphiten-md-viewer"
VERSION="$(sed -n 's/^APP_VERSION = "\(.*\)"$/\1/p' "$APP_SRC_DIR/info.py" | head -1)"
if [ -z "$VERSION" ]; then
    echo "Ошибка: не удалось прочитать APP_VERSION из $APP_SRC_DIR/info.py" >&2
    exit 1
fi
ARCH="all"

BUILD_DIR="$SCRIPT_DIR/build"
ROOT="$BUILD_DIR/root"
DEBIAN_DIR="$ROOT/DEBIAN"
OUT_DIR="$APP_ROOT"

echo "==> Очистка предыдущей сборки"
rm -rf "$BUILD_DIR"
mkdir -p "$DEBIAN_DIR" \
         "$ROOT/usr/bin" \
         "$ROOT/usr/share/applications" \
         "$ROOT/usr/share/icons/hicolor/scalable/apps" \
         "$ROOT/usr/share/graphiten-md-viewer"

echo "==> Копирование кода приложения"
for name in info.py mdparse.py mdrender.py style.py main.py; do
    install -m 644 "$APP_SRC_DIR/$name" "$ROOT/usr/share/graphiten-md-viewer/$name"
done

echo "==> Копирование ярлыка, иконки и обёртки"
install -m 644 "$APP_ROOT/io.graphiten.mdviewer.desktop" "$ROOT/usr/share/applications/io.graphiten.mdviewer.desktop"
install -m 644 "$SCRIPT_DIR/io.graphiten.mdviewer.svg" "$ROOT/usr/share/icons/hicolor/scalable/apps/io.graphiten.mdviewer.svg"
install -m 755 "$SCRIPT_DIR/graphiten-md-viewer" "$ROOT/usr/bin/graphiten-md-viewer"

echo "==> Метаданные и скрипты пакета"
install -m 644 "$SCRIPT_DIR/control" "$DEBIAN_DIR/control"
sed -i "s/^Version:.*/Version: $VERSION/" "$DEBIAN_DIR/control"
install -m 755 "$SCRIPT_DIR/postinst" "$DEBIAN_DIR/postinst"
install -m 755 "$SCRIPT_DIR/prerm" "$DEBIAN_DIR/prerm"

SIZE_KIB="$(du -sk "$ROOT" | cut -f1)"
sed -i "s/^Installed-Size:.*/Installed-Size: $SIZE_KIB/" "$DEBIAN_DIR/control"

echo "==> Сборка .deb"
DEB_FILE="$OUT_DIR/${PKG_NAME}_${VERSION}_${ARCH}.deb"
dpkg-deb --build --root-owner-group "$ROOT" "$DEB_FILE"

echo "Готово: $DEB_FILE"
