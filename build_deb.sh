#!/bin/sh
# Build dist/corescope_<version>_all.deb
set -e
cd "$(dirname "$0")"
VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' corescope.py)
ROOT=$(mktemp -d)
trap 'rm -rf "$ROOT"' EXIT
chmod 755 "$ROOT"
install -Dm644 corescope.py "$ROOT/usr/lib/corescope/corescope.py"
install -Dm644 packaging/corescope.desktop "$ROOT/usr/share/applications/corescope.desktop"
install -Dm644 packaging/corescope.svg "$ROOT/usr/share/icons/hicolor/scalable/apps/corescope.svg"
mkdir -p "$ROOT/usr/bin" "$ROOT/DEBIAN" dist
printf '#!/bin/sh\nexec /usr/bin/python3 /usr/lib/corescope/corescope.py "$@"\n' > "$ROOT/usr/bin/corescope"
chmod 755 "$ROOT/usr/bin/corescope"
cat > "$ROOT/DEBIAN/control" <<CONTROL
Package: corescope
Version: $VERSION
Architecture: all
Maintainer: M. Talha <sude-Talha@users.noreply.github.com>
Depends: python3 (>= 3.8), python3-psutil
Section: utils
Priority: optional
Description: Terminal system monitor
 Live CPU, memory, disk, network and process information.
CONTROL
dpkg-deb --root-owner-group --build "$ROOT" "dist/corescope_${VERSION}_all.deb"
