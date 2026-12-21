#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
dest=$(mktemp -d)
trap 'rm -rf "$dest"' EXIT HUP INT TERM
mkdir -p "$dest/DEBIAN" "$dest/usr/bin" "$dest/usr/share/applications" "$dest/usr/share/doc/betclic-poker-linux" dist
install -m 644 packaging/control "$dest/DEBIAN/control"
install -m 755 betclic-poker-linux "$dest/usr/bin/betclic-poker-linux"
install -m 644 packaging/betclic-poker-linux.desktop "$dest/usr/share/applications/betclic-poker-linux.desktop"
install -Dm644 packaging/betclic-poker-linux.svg "$dest/usr/share/icons/hicolor/scalable/apps/betclic-poker-linux.svg"
install -m 644 LICENSE "$dest/usr/share/doc/betclic-poker-linux/copyright"
install -m 644 README.md "$dest/usr/share/doc/betclic-poker-linux/README.md"
find "$dest" -type d -exec chmod 755 {} +
version=$(sed -n 's/^Version: //p' packaging/control)
dpkg-deb --root-owner-group --build "$dest" "$(printf "dist/betclic-poker-linux_%s_amd64.deb" "$version")"
