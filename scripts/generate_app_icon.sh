#!/bin/zsh
# Build ActivityTracker.icns from app-icon.png (required for macOS .app / Dock icon).

set -e

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SOURCE="${1:-$PROJECT_ROOT/app-icon.png}"
ICONSET="$PROJECT_ROOT/build/AppIcon.iconset"
OUTPUT="$PROJECT_ROOT/ActivityTracker.icns"

if [[ ! -f "$SOURCE" ]]; then
  echo "Icon source not found: $SOURCE"
  exit 1
fi

mkdir -p "$PROJECT_ROOT/build"
rm -rf "$ICONSET"
mkdir -p "$ICONSET"

# macOS iconset sizes (1x and 2x)
sips -z 16 16     "$SOURCE" --out "$ICONSET/icon_16x16.png" >/dev/null
sips -z 32 32     "$SOURCE" --out "$ICONSET/icon_16x16@2x.png" >/dev/null
sips -z 32 32     "$SOURCE" --out "$ICONSET/icon_32x32.png" >/dev/null
sips -z 64 64     "$SOURCE" --out "$ICONSET/icon_32x32@2x.png" >/dev/null
sips -z 128 128   "$SOURCE" --out "$ICONSET/icon_128x128.png" >/dev/null
sips -z 256 256   "$SOURCE" --out "$ICONSET/icon_128x128@2x.png" >/dev/null
sips -z 256 256   "$SOURCE" --out "$ICONSET/icon_256x256.png" >/dev/null
sips -z 512 512   "$SOURCE" --out "$ICONSET/icon_256x256@2x.png" >/dev/null
sips -z 512 512   "$SOURCE" --out "$ICONSET/icon_512x512.png" >/dev/null
sips -z 1024 1024 "$SOURCE" --out "$ICONSET/icon_512x512@2x.png" >/dev/null

iconutil -c icns "$ICONSET" -o "$OUTPUT"
rm -rf "$ICONSET"

echo "Created $OUTPUT"
