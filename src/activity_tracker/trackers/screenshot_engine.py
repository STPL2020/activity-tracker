from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import mss
from PIL import Image
from Quartz import CGPreflightScreenCaptureAccess

from activity_tracker.db.storage import Storage

logger = logging.getLogger(__name__)


@dataclass
class CaptureResult:
    file_path: Path
    width: int
    height: int
    display_count: int


class ScreenshotEngine:
    """Captures all connected displays and saves one collaged JPEG per timestamp."""

    def __init__(
        self,
        storage: Storage,
        output_dir: Path,
        jpeg_quality: int = 75,
        excluded_apps: list[str] | None = None,
    ) -> None:
        self.storage = storage
        self.output_dir = output_dir
        self.jpeg_quality = jpeg_quality
        self.excluded_apps = {a.lower() for a in (excluded_apps or [])}
        self._warned_missing_screen_permission = False
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def should_skip(self, app_name: str) -> bool:
        return app_name.lower() in self.excluded_apps

    def capture_all(self, app_name: str = "") -> list[CaptureResult]:
        if app_name and self.should_skip(app_name):
            logger.debug("Skipping screenshot for excluded app: %s", app_name)
            return []
        if not self._has_screen_recording_permission():
            if not self._warned_missing_screen_permission:
                logger.warning(
                    "Skipping screenshot: Screen Recording permission is missing "
                    "for this app/process. Re-grant permission in "
                    "System Settings -> Privacy & Security -> Screen Recording."
                )
                self._warned_missing_screen_permission = True
            return []

        captured_at = datetime.now()
        date_dir = self.output_dir / captured_at.strftime("%Y-%m-%d")
        date_dir.mkdir(parents=True, exist_ok=True)
        timestamp = captured_at.strftime("%H%M%S")
        file_path = date_dir / f"{timestamp}.jpg"

        captures: list[tuple[dict, Image.Image]] = []
        with mss.mss() as sct:
            monitors = sct.monitors[1:]
            for display_index, monitor in enumerate(monitors, start=1):
                try:
                    shot = sct.grab(monitor)
                    image = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
                    captures.append((monitor, image))
                except Exception:
                    logger.exception("Failed to capture display %s", display_index)

        if not captures:
            return []

        collage = self._build_collage(captures)
        collage.save(file_path, "JPEG", quality=self.jpeg_quality, optimize=True)

        self.storage.insert_screenshot(
            captured_at=captured_at,
            file_path=str(file_path),
            display_index=0,
            width=collage.width,
            height=collage.height,
        )
        return [
            CaptureResult(
                file_path=file_path,
                width=collage.width,
                height=collage.height,
                display_count=len(captures),
            )
        ]

    @staticmethod
    def _build_collage(captures: list[tuple[dict, Image.Image]]) -> Image.Image:
        """Arrange display captures into one image using macOS monitor positions."""
        min_left = min(monitor["left"] for monitor, _ in captures)
        min_top = min(monitor["top"] for monitor, _ in captures)
        max_right = max(monitor["left"] + monitor["width"] for monitor, _ in captures)
        max_bottom = max(monitor["top"] + monitor["height"] for monitor, _ in captures)

        canvas = Image.new(
            "RGB",
            (max_right - min_left, max_bottom - min_top),
            (0, 0, 0),
        )
        for monitor, image in captures:
            canvas.paste(
                image,
                (monitor["left"] - min_left, monitor["top"] - min_top),
            )
        return canvas

    @staticmethod
    def _has_screen_recording_permission() -> bool:
        """Return True when the current process is allowed to capture screen content."""
        try:
            return bool(CGPreflightScreenCaptureAccess())
        except Exception:
            # If the preflight API is unavailable, do not block capture.
            return True
