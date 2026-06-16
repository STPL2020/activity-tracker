from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

from activity_tracker.config import load_config
from activity_tracker.daemon.tracker_daemon import TrackerDaemon
from activity_tracker.db.storage import Storage
from activity_tracker.reports.daily_report import DailyReportGenerator
from activity_tracker.reports.period_report import MonthlyReportGenerator, WeeklyReportGenerator
from activity_tracker.ui.menu_bar import run_menu_bar_app


def _setup_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def cmd_start(args: argparse.Namespace) -> int:
    config = load_config(Path(args.config) if args.config else None)
    daemon = TrackerDaemon(config)
    daemon.start()
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    config = load_config(Path(args.config) if args.config else None)
    storage = Storage(config.db_path)
    report_type = getattr(args, "type", "daily") or "daily"

    day = datetime.strptime(args.date, "%Y-%m-%d") if args.date else datetime.now()

    if report_type == "weekly":
        generator = WeeklyReportGenerator(storage)
    elif report_type == "monthly":
        generator = MonthlyReportGenerator(storage)
    else:
        generator = DailyReportGenerator(storage)

    report = generator.generate(day)

    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(report)
        print(f"Report written to {out}")
    else:
        path = generator.write_report(config.reports.output_dir, day)
        print(f"Report written to {path}")

    if args.print:
        print()
        print(report)

    return 0


def cmd_app(args: argparse.Namespace) -> int:
    config_path = Path(args.config) if args.config else None
    run_menu_bar_app(config_path)
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    config = load_config(Path(args.config) if args.config else None)
    storage = Storage(config.db_path)
    day = datetime.now()
    sessions = storage.sessions_for_date(day)
    screenshots = storage.screenshots_for_date(day)

    active = sum(s.duration_seconds for s in sessions if not s.is_idle)
    print(f"Database: {config.db_path}")
    print(f"Today's sessions: {len(sessions)}")
    print(f"Today's active time: {int(active // 60)} minutes")
    print(f"Today's screenshots: {len(screenshots)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="activity-tracker",
        description="macOS activity tracking and daily timesheet reports (Phase 1 MVP)",
    )
    parser.add_argument("-v", "--verbose", action="store_true")
    parser.add_argument("-c", "--config", help="Path to config.yaml")

    sub = parser.add_subparsers(dest="command", required=True)

    app_p = sub.add_parser("app", help="Launch menu bar app with dashboard (recommended)")
    app_p.set_defaults(func=cmd_app)

    start_p = sub.add_parser("start", help="Run the background activity tracker (CLI)")
    start_p.set_defaults(func=cmd_start)

    report_p = sub.add_parser("report", help="Generate an activity report")
    report_p.add_argument(
        "--type",
        choices=["daily", "weekly", "monthly"],
        default="daily",
        help="Report type (weekly/monthly are smart aggregated reports)",
    )
    report_p.add_argument("--date", help="Reference date (YYYY-MM-DD), default: today")
    report_p.add_argument("-o", "--output", help="Write report to this file path")
    report_p.add_argument("--print", action="store_true", help="Also print report to stdout")
    report_p.set_defaults(func=cmd_report)

    status_p = sub.add_parser("status", help="Show today's tracking stats")
    status_p.set_defaults(func=cmd_status)

    args = parser.parse_args(argv)
    _setup_logging(args.verbose)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
