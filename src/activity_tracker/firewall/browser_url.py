from __future__ import annotations

import logging
import subprocess

logger = logging.getLogger(__name__)

# AppleScript application names for URL lookup (bundle id preferred).
BROWSER_SCRIPT_NAMES: dict[str, str] = {
    "com.google.Chrome": "Google Chrome",
    "com.apple.Safari": "Safari",
    "company.thebrowser.Browser": "Arc",
    "com.brave.Browser": "Brave Browser",
    "org.mozilla.firefox": "Firefox",
    "com.microsoft.edgemac": "Microsoft Edge",
}

APP_SCRIPT_NAMES: dict[str, str] = {
    "Google Chrome": "Google Chrome",
    "Chrome": "Google Chrome",
    "Safari": "Safari",
    "Arc": "Arc",
    "Brave Browser": "Brave Browser",
    "Firefox": "Firefox",
    "Microsoft Edge": "Microsoft Edge",
}

CHROMIUM_LIKE = frozenset(
    {"Google Chrome", "Brave Browser", "Arc", "Microsoft Edge", "Chromium"}
)


def script_name_for_browser(app_name: str, bundle_id: str = "") -> str | None:
    if bundle_id and bundle_id in BROWSER_SCRIPT_NAMES:
        return BROWSER_SCRIPT_NAMES[bundle_id]
    return APP_SCRIPT_NAMES.get(app_name)


def get_active_browser_url(app_name: str, bundle_id: str = "") -> str | None:
    """Return the active tab URL for supported browsers, or None."""
    script_app = script_name_for_browser(app_name, bundle_id)
    if not script_app:
        return None

    if script_app == "Safari":
        script = (
            'tell application "Safari"\n'
            "  if not (exists front window) then return \"\"\n"
            "  return URL of current tab of front window\n"
            "end tell"
        )
    elif script_app == "Firefox":
        script = (
            'tell application "Firefox"\n'
            "  if not (exists front window) then return \"\"\n"
            "  return URL of active tab of front window\n"
            "end tell"
        )
    elif script_app in CHROMIUM_LIKE:
        script = (
            f'tell application "{script_app}"\n'
            "  if not (exists front window) then return \"\"\n"
            "  return URL of active tab of front window\n"
            "end tell"
        )
    else:
        return None

    try:
        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=2,
        )
    except (subprocess.TimeoutExpired, OSError):
        logger.debug("Browser URL lookup timed out for %s", app_name)
        return None

    if result.returncode != 0:
        logger.debug("Browser URL lookup failed for %s: %s", app_name, result.stderr.strip())
        return None

    url = result.stdout.strip()
    return url or None
