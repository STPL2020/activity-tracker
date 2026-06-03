#!/usr/bin/env python3
"""Entry point for the standalone macOS .app bundle."""

from __future__ import annotations

import logging
import sys
from pathlib import Path


def main() -> None:
    log_dir = Path.home() / "Library" / "Application Support" / "ActivityTracker"
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_dir / "app.log"),
            logging.StreamHandler(sys.stderr),
        ],
    )

    from activity_tracker.ui.menu_bar import run_menu_bar_app

    run_menu_bar_app()


if __name__ == "__main__":
    main()
