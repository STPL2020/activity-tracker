# PyInstaller spec for standalone Activity Tracker.app
# Build: pyinstaller "Activity Tracker.spec"

import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

block_cipher = None
project_root = Path(os.path.dirname(os.path.abspath(SPEC)))
icon_path = project_root / "ActivityTracker.icns"

datas = [(str(project_root / "config.yaml"), ".")]
if (project_root / "app-icon.png").exists():
    datas.append((str(project_root / "app-icon.png"), "."))
binaries = []
hiddenimports = [
    "Quartz",
    "AppKit",
    "ApplicationServices",
    "Foundation",
    "CoreFoundation",
    "objc",
    "yaml",
    "PIL",
    "mss",
    "rumps",
    "activity_tracker",
    "activity_tracker.ui.menu_bar",
    "activity_tracker.ui.dashboard_server",
    "activity_tracker.daemon.tracker_daemon",
    "activity_tracker.trackers.window_monitor",
    "activity_tracker.trackers.idle_detector",
    "activity_tracker.trackers.screenshot_engine",
]

for pkg in ("rumps", "mss"):
    tmp = collect_all(pkg)
    datas += tmp[0]
    binaries += tmp[1]
    hiddenimports += tmp[2]

a = Analysis(
    [str(project_root / "scripts" / "activity_tracker_launcher.py")],
    pathex=[str(project_root / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Activity Tracker",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Activity Tracker",
)

app = BUNDLE(
    coll,
    name="Activity Tracker.app",
    icon=str(icon_path) if icon_path.exists() else None,
    bundle_identifier="com.activitytracker.app",
    info_plist={
        "CFBundleName": "Activity Tracker",
        "CFBundleDisplayName": "Activity Tracker",
        "CFBundleVersion": "0.1.0",
        "CFBundleShortVersionString": "0.1.0",
        "LSUIElement": False,
        "NSHighResolutionCapable": True,
    },
)
