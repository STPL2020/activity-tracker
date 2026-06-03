#!/bin/zsh
# Install Activity Tracker.app — standalone build (recommended) or dev wrapper.

set -e

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MODE="${1:-standalone}"

if [[ "$MODE" == "standalone" || "$MODE" == "" ]]; then
  exec "$PROJECT_ROOT/scripts/build_standalone_app.sh"
fi

if [[ "$MODE" == "dev" ]]; then
  echo "Installing dev wrapper (requires project venv)..."
  APP_DEST="${APP_DEST:-$HOME/Desktop}"
  APP_NAME="Activity Tracker (Dev)"
  APP_PATH="$APP_DEST/$APP_NAME.app"
  VENV_PYTHON="$PROJECT_ROOT/.venv/bin/python"

  if [[ ! -x "$VENV_PYTHON" ]]; then
    echo "Run: cd $PROJECT_ROOT && python3 -m venv .venv && pip install -e ."
    exit 1
  fi

  rm -rf "$APP_PATH"
  mkdir -p "$APP_PATH/Contents/MacOS"

  cat > "$APP_PATH/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleExecutable</key>
  <string>launcher</string>
  <key>CFBundleIdentifier</key>
  <string>com.activitytracker.dev</string>
  <key>CFBundleName</key>
  <string>$APP_NAME</string>
  <key>LSUIElement</key>
  <true/>
</dict>
</plist>
EOF

  cat > "$APP_PATH/Contents/MacOS/launcher" <<EOF
#!/bin/zsh
cd "$PROJECT_ROOT"
export PATH="$PROJECT_ROOT/.venv/bin:\$PATH"
exec activity-tracker app
EOF
  chmod +x "$APP_PATH/Contents/MacOS/launcher"
  echo "Dev app: $APP_PATH"
  exit 0
fi

echo "Usage: $0 [standalone|dev]"
exit 1
