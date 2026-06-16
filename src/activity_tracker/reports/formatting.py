from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta

from activity_tracker.categories import categorize_app
from activity_tracker.db.storage import ActivitySession


def format_duration(seconds: float) -> str:
    total = int(seconds)
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}h {minutes}m"
    if minutes:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


def day_bounds(day: datetime) -> tuple[datetime, datetime]:
    start = day.replace(hour=0, minute=0, second=0, microsecond=0)
    end = day.replace(hour=23, minute=59, second=59, microsecond=999999)
    return start, end


def week_bounds(day: datetime) -> tuple[datetime, datetime]:
    """Monday–Sunday week containing `day`."""
    monday = day.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(
        days=day.weekday()
    )
    sunday = monday + timedelta(days=6, hours=23, minutes=59, seconds=59, microseconds=999999)
    return monday, sunday


def month_bounds(day: datetime) -> tuple[datetime, datetime]:
    start = day.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if day.month == 12:
        next_month = start.replace(year=day.year + 1, month=1)
    else:
        next_month = start.replace(month=day.month + 1)
    end = next_month - timedelta(microseconds=1)
    return start, end


def aggregate_by_category(sessions: list[ActivitySession]) -> dict[str, float]:
    totals: dict[str, float] = defaultdict(float)
    for session in sessions:
        cat = categorize_app(
            session.app_name,
            session.bundle_id,
            session.window_title,
            session.is_idle,
        )
        totals[cat.name] += session.duration_seconds
    return dict(totals)


def aggregate_by_label(sessions: list[ActivitySession]) -> dict[str, float]:
    totals: dict[str, float] = defaultdict(float)
    for session in sessions:
        if session.is_idle or session.app_name == "(Idle)":
            continue
        totals[session.work_label] += session.duration_seconds
    return dict(totals)


def aggregate_by_day(sessions: list[ActivitySession]) -> dict[str, tuple[float, float]]:
    """Return {YYYY-MM-DD: (active_seconds, idle_seconds)}."""
    by_day: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    for session in sessions:
        key = session.started_at.strftime("%Y-%m-%d")
        idx = 1 if session.is_idle else 0
        by_day[key][idx] += session.duration_seconds
    return {k: (v[0], v[1]) for k, v in by_day.items()}


def aggregate_by_hour(sessions: list[ActivitySession]) -> dict[int, float]:
    by_hour: dict[int, float] = defaultdict(float)
    for session in sessions:
        if session.is_idle:
            continue
        by_hour[session.started_at.hour] += session.duration_seconds
    return dict(by_hour)
