from __future__ import annotations

import logging
import signal
import time
from datetime import datetime

from activity_tracker.config import AppConfig
from activity_tracker.db.storage import Storage
from activity_tracker.trackers.idle_detector import IdleDetector
from activity_tracker.trackers.screenshot_engine import ScreenshotEngine
from activity_tracker.trackers.window_monitor import ForegroundContext, WindowMonitor

logger = logging.getLogger(__name__)


class TrackerDaemon:
    """Background loop: activity sessions, idle detection, periodic screenshots."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.storage = Storage(config.db_path)
        self.window_monitor = WindowMonitor()
        self.idle_detector = IdleDetector(config.tracking.idle_threshold_seconds)
        self.screenshot_engine = ScreenshotEngine(
            storage=self.storage,
            output_dir=config.screenshots_dir,
            jpeg_quality=config.screenshots.jpeg_quality,
            excluded_apps=config.screenshots.excluded_apps,
        )
        self._running = False
        self._current_session_id: int | None = None
        self._last_context: ForegroundContext | None = None
        self._last_screenshot_at: float = 0.0

    @property
    def is_running(self) -> bool:
        return self._running

    def start(self, install_signals: bool = True) -> None:
        self._running = True
        if install_signals:
            signal.signal(signal.SIGINT, self._handle_stop)
            signal.signal(signal.SIGTERM, self._handle_stop)

        logger.info("Activity tracker started (db: %s)", self.config.db_path)
        self._tick(initial=True)

        while self._running:
            time.sleep(self.config.tracking.poll_interval_seconds)
            self._tick()

        self._shutdown()

    def stop(self) -> None:
        if self._running:
            logger.info("Stopping activity tracker...")
            self._running = False

    def _handle_stop(self, signum: int, frame: object) -> None:
        logger.info("Received signal %s, shutting down...", signum)
        self.stop()

    def _shutdown(self) -> None:
        now = datetime.now()
        if self._current_session_id is not None:
            self.storage.end_session(self._current_session_id, now)
            self._current_session_id = None
        self.storage.close_open_sessions(now)
        logger.info("Activity tracker stopped")

    def _tick(self, initial: bool = False) -> None:
        now = datetime.now()
        is_idle = self.idle_detector.is_idle()
        context = self.window_monitor.get_foreground()

        if is_idle:
            context = ForegroundContext(
                app_name="(Idle)",
                window_title="",
                bundle_id="",
            )

        self._maybe_capture_screenshot(context, now)

        if self._session_changed(context, is_idle):
            if self._current_session_id is not None:
                self.storage.end_session(self._current_session_id, now)

            self._current_session_id = self.storage.start_session(
                app_name=context.app_name,
                window_title=context.window_title,
                started_at=now,
                is_idle=is_idle,
                window_id=context.window_id,
                project_name=context.project_name,
            )
            self._last_context = context
            if not initial:
                logger.debug(
                    "Session: %s (idle=%s)",
                    context.display_label,
                    is_idle,
                )

    def _session_changed(self, context: ForegroundContext, is_idle: bool) -> bool:
        if self._last_context is None:
            return True
        if is_idle != (self._last_context.app_name == "(Idle)"):
            return True
        return (
            context.app_name != self._last_context.app_name
            or context.window_title != self._last_context.window_title
            or context.window_id != self._last_context.window_id
            or context.project_name != self._last_context.project_name
        )

    def _maybe_capture_screenshot(self, context: ForegroundContext, now: datetime) -> None:
        if not self.config.screenshots.enabled:
            return

        elapsed = time.time() - self._last_screenshot_at
        if elapsed < self.config.screenshots.interval_seconds and self._last_screenshot_at > 0:
            return

        results = self.screenshot_engine.capture_all(app_name=context.app_name)
        if results:
            self._last_screenshot_at = time.time()
            logger.info(
                "Captured %d screenshot(s) at %s",
                len(results),
                now.strftime("%H:%M:%S"),
            )
