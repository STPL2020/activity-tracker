from __future__ import annotations

import logging
import subprocess
import threading
from datetime import datetime
from pathlib import Path

import rumps

from activity_tracker.config import AppConfig, load_config
from activity_tracker.paths import app_icon_path
from activity_tracker.daemon.tracker_daemon import TrackerDaemon
from activity_tracker.db.storage import Storage
from activity_tracker.reports.daily_report import DailyReportGenerator
from activity_tracker.stats import summarize_day
from activity_tracker.ui.dashboard_server import DashboardServer

logger = logging.getLogger(__name__)


def _apply_dock_icon() -> None:
    path = app_icon_path()
    if path is None:
        return
    try:
        from AppKit import NSApplication, NSImage

        image = NSImage.alloc().initWithContentsOfFile_(str(path))
        if image is not None:
            NSApplication.sharedApplication().setApplicationIconImage_(image)
    except Exception:
        logger.debug("Could not set Dock icon", exc_info=True)


class ActivityTrackerApp(rumps.App):
    def __init__(self, config: AppConfig) -> None:
        icon = app_icon_path()
        self._use_menu_icon = icon is not None
        if icon is not None:
            super().__init__("Activity Tracker", icon=str(icon), quit_button=None)
        else:
            super().__init__("Activity Tracker", title="⏱", quit_button=None)
        self.config = config
        self.daemon: TrackerDaemon | None = None
        self._tracker_thread: threading.Thread | None = None

        self.dashboard = DashboardServer(
            config,
            port=8765,
            is_tracking=lambda: self.daemon is not None and self.daemon.is_running,
            get_firewall=self._firewall_status,
            on_firewall_saved=self._on_firewall_saved,
        )

        self._tracking_item = rumps.MenuItem("Start Tracking", callback=self.toggle_tracking)
        self.menu = [
            self._tracking_item,
            None,
            rumps.MenuItem("Open Dashboard", callback=self.open_dashboard),
            rumps.MenuItem("Today's Summary", callback=self.show_summary),
            rumps.MenuItem("Generate Report", callback=self.generate_report),
            None,
            rumps.MenuItem("Open Reports Folder", callback=self.open_reports),
            rumps.MenuItem("Open Data Folder", callback=self.open_data),
            None,
            rumps.MenuItem("Quit", callback=self.quit_app),
        ]
        self._update_tracking_menu_item(False)

    def _firewall_status(self) -> dict:
        if self.daemon and self.daemon.is_running:
            return self.daemon.firewall.to_dict()
        return {
            **self.config.firewall.__dict__,
            "active": False,
            "hosts_applied": False,
        }

    def _on_firewall_saved(self, firewall) -> None:
        self.config.firewall = firewall
        if self.daemon and self.daemon.is_running:
            hosts_active = self.daemon.firewall.apply_runtime_config(firewall)
            if firewall.block_domains_in_hosts and firewall.enabled and firewall.blocked_domains and not hosts_active:
                rumps.notification(
                    "Focus Firewall",
                    "Rules saved (partial)",
                    "Rules updated live. Approve admin prompt to apply hosts blocking.",
                )

    def _update_tracking_menu_item(self, tracking: bool) -> None:
        self._tracking_item.title = "Stop Tracking" if tracking else "Start Tracking"

    @rumps.timer(30)
    def refresh_title(self, _: object) -> None:
        if self._use_menu_icon:
            return
        if not (self.daemon and self.daemon.is_running):
            return
        stats = summarize_day(Storage(self.config.db_path))
        minutes = int(stats.active_seconds // 60)
        self.title = f"⏱ {minutes}m"

    def toggle_tracking(self, sender: rumps.MenuItem) -> None:
        if self.daemon and self.daemon.is_running:
            self._stop_tracking()
        else:
            self._start_tracking()

    def _start_tracking(self) -> None:
        if self.daemon and self.daemon.is_running:
            return

        self.daemon = TrackerDaemon(self.config)
        self._tracker_thread = threading.Thread(
            target=lambda: self.daemon.start(install_signals=False),
            daemon=True,
        )
        self._tracker_thread.start()
        self._update_tracking_menu_item(True)
        if not self._use_menu_icon:
            self.title = "⏱"
        rumps.notification(
            "Activity Tracker",
            "Tracking started",
            "Recording apps, windows, and screenshots."
            + (" Focus firewall is on." if self.config.firewall.enabled else ""),
        )
        if self.config.firewall.enabled and self.config.firewall.block_domains_in_hosts:
            threading.Timer(3.0, self._check_hosts_firewall).start()

    def _check_hosts_firewall(self) -> None:
        if not (self.daemon and self.daemon.is_running):
            return
        if self.daemon.firewall.to_dict().get("hosts_applied"):
            return
        rumps.notification(
            "Focus Firewall",
            "Hosts block not active",
            "Approve the admin prompt when starting tracking, or rely on tab closing.",
        )

    def _stop_tracking(self) -> None:
        if self.daemon:
            self.daemon.stop()
        if self._tracker_thread:
            self._tracker_thread.join(timeout=10)
        self._tracker_thread = None
        self._update_tracking_menu_item(False)
        if not self._use_menu_icon:
            self.title = "⏱"
        rumps.notification("Activity Tracker", "Tracking stopped", "")

    def open_dashboard(self, _: rumps.MenuItem) -> None:
        self.dashboard.start()
        self.dashboard.open_in_browser()

    def show_summary(self, _: rumps.MenuItem) -> None:
        stats = summarize_day(Storage(self.config.db_path))
        apps = "\n".join(f"  • {a['name']}: {a['duration']}" for a in stats.apps[:6])
        if not apps:
            apps = "  (no activity yet)"
        rumps.alert(
            title=f"Today — {stats.date}",
            message=(
                f"Active: {stats.active_time}\n"
                f"Idle: {stats.idle_time}\n"
                f"Screenshots: {stats.screenshot_count}\n\n"
                f"Top apps:\n{apps}"
            ),
            ok="OK",
        )

    def generate_report(self, _: rumps.MenuItem) -> None:
        storage = Storage(self.config.db_path)
        path = DailyReportGenerator(storage).write_report(self.config.reports.output_dir)
        subprocess.run(["open", str(path)], check=False)
        rumps.notification("Activity Tracker", "Report ready", str(path.name))

    def open_reports(self, _: rumps.MenuItem) -> None:
        self.config.reports.output_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(["open", str(self.config.reports.output_dir)], check=False)

    def open_data(self, _: rumps.MenuItem) -> None:
        subprocess.run(["open", str(self.config.data_dir)], check=False)

    def quit_app(self, _: rumps.MenuItem) -> None:
        self._stop_tracking()
        self.dashboard.stop()
        rumps.quit_application()


def run_menu_bar_app(config_path: Path | None = None) -> None:
    config = load_config(config_path)
    _apply_dock_icon()
    app = ActivityTrackerApp(config)
    app.run()
