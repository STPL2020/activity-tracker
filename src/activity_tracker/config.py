from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from activity_tracker.paths import ensure_user_config, resolve_config_path


def _expand(path: str) -> Path:
    return Path(os.path.expanduser(path)).resolve()


@dataclass
class TrackingConfig:
    poll_interval_seconds: float = 2.0
    idle_threshold_seconds: float = 300.0


@dataclass
class ScreenshotConfig:
    enabled: bool = True
    interval_seconds: float = 300.0
    jpeg_quality: int = 75
    excluded_apps: list[str] = field(default_factory=list)


@dataclass
class ReportsConfig:
    output_dir: Path = field(default_factory=lambda: _expand("~/Library/Application Support/ActivityTracker/reports"))


@dataclass
class FirewallConfig:
    enabled: bool = False
    blocked_apps: list[str] = field(default_factory=list)
    blocked_bundle_ids: list[str] = field(default_factory=list)
    blocked_domains: list[str] = field(default_factory=list)
    app_action: str = "hide"  # hide | quit
    block_domains_in_hosts: bool = False
    fallback_app: str = "Finder"


@dataclass
class AppConfig:
    data_dir: Path = field(default_factory=lambda: _expand("~/Library/Application Support/ActivityTracker"))
    tracking: TrackingConfig = field(default_factory=TrackingConfig)
    screenshots: ScreenshotConfig = field(default_factory=ScreenshotConfig)
    reports: ReportsConfig = field(default_factory=ReportsConfig)
    firewall: FirewallConfig = field(default_factory=FirewallConfig)

    @property
    def db_path(self) -> Path:
        return self.data_dir / "activity.db"

    @property
    def screenshots_dir(self) -> Path:
        return self.data_dir / "screenshots"

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)
        self.reports.output_dir.mkdir(parents=True, exist_ok=True)


def load_config(path: Path | None = None) -> AppConfig:
    if path is None:
        ensure_user_config()
        resolved = resolve_config_path()
        path = resolved if resolved is not None else Path()

    if not path.exists():
        cfg = AppConfig()
        cfg.ensure_dirs()
        return cfg

    with path.open() as f:
        raw: dict[str, Any] = yaml.safe_load(f) or {}

    tracking_raw = raw.get("tracking", {})
    screenshots_raw = raw.get("screenshots", {})
    reports_raw = raw.get("reports", {})
    firewall_raw = raw.get("firewall", {})

    app_action = str(firewall_raw.get("app_action", "hide")).lower()
    if app_action not in ("hide", "quit"):
        app_action = "hide"

    cfg = AppConfig(
        data_dir=_expand(raw.get("data_dir", "~/Library/Application Support/ActivityTracker")),
        tracking=TrackingConfig(
            poll_interval_seconds=float(tracking_raw.get("poll_interval_seconds", 2)),
            idle_threshold_seconds=float(tracking_raw.get("idle_threshold_seconds", 300)),
        ),
        screenshots=ScreenshotConfig(
            enabled=bool(screenshots_raw.get("enabled", True)),
            interval_seconds=float(screenshots_raw.get("interval_seconds", 300)),
            jpeg_quality=int(screenshots_raw.get("jpeg_quality", 75)),
            excluded_apps=list(screenshots_raw.get("excluded_apps", [])),
        ),
        reports=ReportsConfig(
            output_dir=_expand(
                reports_raw.get("output_dir", "~/Library/Application Support/ActivityTracker/reports")
            ),
        ),
        firewall=FirewallConfig(
            enabled=bool(firewall_raw.get("enabled", False)),
            blocked_apps=list(firewall_raw.get("blocked_apps", [])),
            blocked_bundle_ids=list(firewall_raw.get("blocked_bundle_ids", [])),
            blocked_domains=list(firewall_raw.get("blocked_domains", [])),
            app_action=app_action,
            block_domains_in_hosts=bool(firewall_raw.get("block_domains_in_hosts", False)),
            fallback_app=str(firewall_raw.get("fallback_app", "Finder")),
        ),
    )
    cfg.ensure_dirs()
    return cfg


def save_firewall_config(firewall: FirewallConfig, path: Path | None = None) -> Path:
    """Persist firewall settings into the user config.yaml."""
    from activity_tracker.paths import ensure_user_config, user_config_path

    ensure_user_config()
    dest = path or user_config_path()

    raw: dict[str, Any] = {}
    if dest.exists():
        with dest.open() as f:
            raw = yaml.safe_load(f) or {}

    raw["firewall"] = {
        "enabled": firewall.enabled,
        "blocked_apps": list(firewall.blocked_apps),
        "blocked_bundle_ids": list(firewall.blocked_bundle_ids),
        "blocked_domains": list(firewall.blocked_domains),
        "app_action": firewall.app_action,
        "block_domains_in_hosts": firewall.block_domains_in_hosts,
        "fallback_app": firewall.fallback_app,
    }

    with dest.open("w") as f:
        yaml.dump(raw, f, default_flow_style=False, sort_keys=False)

    return dest
