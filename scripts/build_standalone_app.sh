#!/bin/zsh
# Build a self-contained Activity Tracker.app (embedded Python + dependencies).

set -e

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP_NAME="Activity Tracker"
APP_DEST="${APP_DEST:-$HOME/Desktop}"

cd "$PROJECT_ROOT"

if [[ ! -x "$PROJECT_ROOT/.venv/bin/python" ]]; then
  echo "Create the virtualenv first:"
  echo "  python3 -m venv .venv && source .venv/bin/activate && pip install -e \".[build]\""
  exit 1
fi

source "$PROJECT_ROOT/.venv/bin/activate"

if [[ -f "$PROJECT_ROOT/app-icon.png" ]]; then
  echo "Generating app icon..."
  chmod +x "$PROJECT_ROOT/scripts/generate_app_icon.sh"
  "$PROJECT_ROOT/scripts/generate_app_icon.sh"
else
  echo "Warning: app-icon.png not found; building without custom icon."
fi

echo "Cleaning previous build..."
rm -rf build dist

echo "Building standalone app (this may take a few minutes)..."
pyinstaller --noconfirm --clean "Activity Tracker.spec"

BUILT_APP="$PROJECT_ROOT/dist/$APP_NAME.app"
if [[ ! -d "$BUILT_APP" ]]; then
  echo "Build failed: $BUILT_APP not found"
  exit 1
fi

echo "Signing app (ad-hoc, helps macOS permissions)..."
codesign --force --deep --sign - "$BUILT_APP" 2>/dev/null || true

echo "Smoke test: launch binary..."
"$BUILT_APP/Contents/MacOS/Activity Tracker" &
SMOKE_PID=$!
sleep 3
if kill -0 "$SMOKE_PID" 2>/dev/null; then
  echo "Smoke test passed (process running)."
  kill "$SMOKE_PID" 2>/dev/null || true
  wait "$SMOKE_PID" 2>/dev/null || true
else
  echo "Smoke test FAILED — app exited immediately. Check build logs."
  exit 1
fi

DEST="$APP_DEST/$APP_NAME.app"
rm -rf "$DEST"
ditto "$BUILT_APP" "$DEST"

echo ""
echo "Standalone app installed:"
echo "  $DEST"
echo ""
echo "This app is fully independent — no Terminal, venv, or project folder."
echo "Drag it to /Applications and launch like any Mac app."
echo "Config & data: ~/Library/Application Support/ActivityTracker/"
echo ""
echo "Grant Accessibility + Screen Recording to \"$APP_NAME\" in System Settings."
