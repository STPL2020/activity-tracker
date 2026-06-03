from __future__ import annotations

import logging
from dataclasses import dataclass

from AppKit import NSWorkspace
from ApplicationServices import (
    AXUIElementCopyAttributeValue,
    AXUIElementCreateApplication,
    kAXFocusedWindowAttribute,
    kAXTitleAttribute,
)
from Quartz import (
    CGWindowListCopyWindowInfo,
    kCGNullWindowID,
    kCGWindowListExcludeDesktopElements,
    kCGWindowListOptionOnScreenOnly,
)

from activity_tracker.trackers.window_utils import (
    applescript_front_window,
    parse_project_hint,
    process_name_for_app,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ForegroundContext:
    app_name: str
    window_title: str
    bundle_id: str
    window_id: int | None = None
    project_name: str = ""

    @property
    def display_label(self) -> str:
        """Human-readable context for reports (e.g. Cursor · activityTracker)."""
        if self.project_name and self.project_name != self.app_name:
            return f"{self.app_name} · {self.project_name}"
        if self.window_title:
            return f"{self.app_name} — {self.window_title}"
        return self.app_name


class WindowMonitor:
    """Reads the frontmost application and its focused window (multi-window aware)."""

    def get_foreground(self) -> ForegroundContext:
        workspace = NSWorkspace.sharedWorkspace()
        app = workspace.frontmostApplication()
        if app is None:
            return ForegroundContext(app_name="Unknown", window_title="", bundle_id="")

        app_name = app.localizedName() or "Unknown"
        bundle_id = app.bundleIdentifier() or ""
        pid = app.processIdentifier()

        window_id, cg_title = self._cg_frontmost_window(pid)
        title = cg_title

        ax_title = self._ax_focused_title(pid)
        if ax_title:
            title = ax_title

        process = process_name_for_app(app_name)
        if process:
            script_title = applescript_front_window(process)
            if script_title:
                title = script_title

        project = parse_project_hint(title) if title else ""

        return ForegroundContext(
            app_name=app_name,
            window_title=title,
            bundle_id=bundle_id,
            window_id=window_id,
            project_name=project,
        )

    def _cg_frontmost_window(self, pid: int) -> tuple[int | None, str]:
        """First on-screen layer-0 window for PID (z-order = frontmost)."""
        options = kCGWindowListOptionOnScreenOnly | kCGWindowListExcludeDesktopElements
        windows = CGWindowListCopyWindowInfo(options, kCGNullWindowID) or []

        for win in windows:
            if win.get("kCGWindowOwnerPID") != pid:
                continue
            if win.get("kCGWindowLayer", 0) != 0:
                continue
            window_id = win.get("kCGWindowNumber")
            title = win.get("kCGWindowName") or ""
            return (int(window_id) if window_id is not None else None, title)

        return None, ""

    def _ax_focused_title(self, pid: int) -> str | None:
        app_ref = AXUIElementCreateApplication(pid)
        err, window = AXUIElementCopyAttributeValue(app_ref, kAXFocusedWindowAttribute, None)
        if err != 0 or window is None:
            return None

        err, title = AXUIElementCopyAttributeValue(window, kAXTitleAttribute, None)
        if err != 0 or not title:
            return None
        return str(title)
