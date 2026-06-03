from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import mss
from PIL import Image

from activity_tracker.db.storage import Storage

logger = logging.getLogger(__name__)


@dataclass
class CaptureResult:
    display_index: int
    file_path: Path
    width: int
    height: int


class ScreenshotEngine:
    """Captures JPEG screenshots from all connected displays."""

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
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def should_skip(self, app_name: str) -> bool:
        return app_name.lower() in self.excluded_apps

    def capture_all(self, app_name: str = "") -> list[CaptureResult]:
        if app_name and self.should_skip(app_name):
            logger.debug("Skipping screenshot for excluded app: %s", app_name)
            return []

        captured_at = datetime.now()
        date_dir = self.output_dir / captured_at.strftime("%Y-%m-%d")
        date_dir.mkdir(parents=True, exist_ok=True)
        timestamp = captured_at.strftime("%H%M%S")

        results: list[CaptureResult] = []
        with mss.mss() as sct:
            monitors = sct.monitors[1:]
            for display_index, monitor in enumerate(monitors, start=1):
                try:
                    shot = sct.grab(monitor)
                    filename = f"{timestamp}_display{display_index}.jpg"
                    file_path = date_dir / filename

                    image = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
                    image.save(file_path, "JPEG", quality=self.jpeg_quality, optimize=True)

                    self.storage.insert_screenshot(
                        captured_at=captured_at,
                        file_path=str(file_path),
                        display_index=display_index,
                        width=shot.width,
                        height=shot.height,
                    )
                    results.append(
                        CaptureResult(
                            display_index=display_index,
                            file_path=file_path,
                            width=shot.width,
                            height=shot.height,
                        )
                    )
                except Exception:
                    logger.exception("Failed to capture display %s", display_index)

        return results
