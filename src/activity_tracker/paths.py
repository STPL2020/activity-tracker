from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path


def is_frozen_app() -> bool:
    return getattr(sys, "frozen", False) or ".app/Contents/MacOS" in str(getattr(sys, "executable", ""))


def app_support_dir() -> Path:
    return Path.home() / "Library" / "Application Support" / "ActivityTracker"


def bundle_resources_dir() -> Path:
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        return Path(sys.executable).resolve().parent.parent / "Resources"
    return Path(__file__).resolve().parents[2]


def project_config_path() -> Path:
    return Path(__file__).resolve().parents[2] / "config.yaml"


def user_config_path() -> Path:
    return app_support_dir() / "config.yaml"


def bundled_config_path() -> Path:
    return bundle_resources_dir() / "config.yaml"


def app_icon_path() -> Path | None:
    """PNG used for menu bar and Dock icon at runtime."""
    candidates = [
        bundle_resources_dir() / "app-icon.png",
        Path(__file__).resolve().parents[2] / "app-icon.png",
    ]
    for path in candidates:
        if path.exists():
            return path
    return None


def resolve_config_path(explicit: Path | None = None) -> Path | None:
    if explicit is not None:
        return explicit if explicit.exists() else None

    user = user_config_path()
    if user.exists():
        return user

    bundled = bundled_config_path()
    if bundled.exists():
        return bundled

    if not is_frozen_app():
        project = project_config_path()
        if project.exists():
            return project

    return None


def ensure_user_config() -> Path:
    """Copy default config into Application Support on first launch."""
    dest = user_config_path()
    app_support_dir().mkdir(parents=True, exist_ok=True)

    if dest.exists():
        return dest

    for source in (bundled_config_path(), project_config_path()):
        if source.exists():
            shutil.copy2(source, dest)
            return dest

    return dest
