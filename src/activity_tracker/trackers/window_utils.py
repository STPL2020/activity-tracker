from __future__ import annotations

import subprocess
from typing import Final

# Apps where CGWindow titles are often empty; use System Events (Accessibility).
APPLESCRIPT_PROCESS_NAMES: Final[dict[str, str]] = {
    "Cursor": "Cursor",
    "Code": "Code",
    "Visual Studio Code": "Code",
    "Windsurf": "Windsurf",
    "Zed": "Zed",
    "IntelliJ IDEA": "idea",
    "PyCharm": "PyCharm",
    "WebStorm": "WebStorm",
}


def process_name_for_app(app_name: str) -> str | None:
    return APPLESCRIPT_PROCESS_NAMES.get(app_name)


def parse_project_hint(window_title: str) -> str:
    """Extract workspace/project from IDE titles like 'file.ts — my-project'."""
    if " — " in window_title:
        return window_title.rsplit(" — ", 1)[-1].strip()
    if " - " in window_title:
        return window_title.rsplit(" - ", 1)[-1].strip()
    return ""


def applescript_front_window(process_name: str) -> str | None:
    script = f'''
    tell application "System Events"
      if not (exists process "{process_name}") then return ""
      tell process "{process_name}"
        if (count of windows) is 0 then return ""
        return name of front window
      end tell
    end tell
    '''
    try:
        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=2,
        )
    except (subprocess.TimeoutExpired, OSError):
        return None

    if result.returncode != 0:
        return None

    title = result.stdout.strip()
    return title or None
