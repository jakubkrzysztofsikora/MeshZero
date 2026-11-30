#!/bin/sh
# Downloads the official Meshtastic Linux daemon (arm64, built for Debian 13)
# and unpacks the binary MeshZero ships. The checksum pins the exact build.
set -eu

VERSION="2.7.26.61~obs54e0d8d~beta"
SHA256="8a5377ffeb89d98f11f64562f519aa000a536abbf0f40ac44bc2892607855a72"
BINARY_SHA256="cb21ac2a6098c2924d894321260c461076a3adf1e565bddff512643390ca283f"
URL="https://downloadcontent.opensuse.org/repositories/network:/Meshtastic:/beta/Debian_13/arm64/meshtasticd_${VERSION}_arm64.deb"

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
OUT="$ROOT/third_party/meshtasticd/arm64"
if [ -x "$OUT/meshtasticd" ] && [ "$(cat "$OUT/VERSION" 2>/dev/null)" = "$VERSION" ] &&
    printf '%s  %s\n' "$BINARY_SHA256" "$OUT/meshtasticd" | sha256sum -c --status; then
    echo "meshtasticd $VERSION already present"
    exit 0
fi

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
echo "Downloading meshtasticd $VERSION"
curl -fL --retry 3 -o "$WORK/meshtasticd.deb" "$URL"
echo "$SHA256  $WORK/meshtasticd.deb" | sha256sum -c -
dpkg-deb -x "$WORK/meshtasticd.deb" "$WORK/root"
printf '%s  %s\n' "$BINARY_SHA256" "$WORK/root/usr/bin/meshtasticd" | sha256sum -c -
mkdir -p "$OUT"
install -m 755 "$WORK/root/usr/bin/meshtasticd" "$OUT/meshtasticd"
echo "$VERSION" > "$OUT/VERSION"
echo "Installed $OUT/meshtasticd"
