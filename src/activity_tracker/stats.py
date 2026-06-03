from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from activity_tracker.db.storage import ActivitySession, Storage
from activity_tracker.reports.daily_report import _format_duration


@dataclass
class DayStats:
    date: str
    active_seconds: float
    idle_seconds: float
    session_count: int
    screenshot_count: int
    apps: list[dict]

    def to_dict(self) -> dict:
        return {
            "date": self.date,
            "active_seconds": self.active_seconds,
            "idle_seconds": self.idle_seconds,
            "active_time": _format_duration(self.active_seconds),
            "idle_time": _format_duration(self.idle_seconds),
            "session_count": self.session_count,
            "screenshot_count": self.screenshot_count,
            "apps": self.apps,
        }


def summarize_day(storage: Storage, day: datetime | None = None) -> DayStats:
    day = day or datetime.now()
    sessions = storage.sessions_for_date(day)
    screenshots = storage.screenshots_for_date(day)

    active = sum(s.duration_seconds for s in sessions if not s.is_idle)
    idle = sum(s.duration_seconds for s in sessions if s.is_idle)

    label_seconds: dict[str, float] = defaultdict(float)
    label_windows: dict[str, set[str]] = defaultdict(set)
    for session in sessions:
        if session.is_idle or session.app_name == "(Idle)":
            continue
        label = session.work_label
        label_seconds[label] += session.duration_seconds
        if session.window_title:
            label_windows[label].add(session.window_title)

    apps = [
        {
            "name": name,
            "seconds": secs,
            "duration": _format_duration(secs),
            "windows": sorted(label_windows[name])[:5],
        }
        for name, secs in sorted(label_seconds.items(), key=lambda x: x[1], reverse=True)
    ]

    return DayStats(
        date=day.strftime("%Y-%m-%d"),
        active_seconds=active,
        idle_seconds=idle,
        session_count=len(sessions),
        screenshot_count=len(screenshots),
        apps=apps,
    )


def recent_timeline(storage: Storage, day: datetime | None = None, limit: int = 20) -> list[dict]:
    day = day or datetime.now()
    sessions = storage.sessions_for_date(day)
    recent = sessions[-limit:] if len(sessions) > limit else sessions
    return [_session_to_timeline_item(s) for s in reversed(recent)]


def _session_to_timeline_item(session: ActivitySession) -> dict:
    return {
        "app": session.work_label,
        "window": session.window_title or "—",
        "project": session.project_name or "",
        "start": session.started_at.strftime("%H:%M"),
        "end": session.ended_at.strftime("%H:%M") if session.ended_at else "now",
        "duration": _format_duration(session.duration_seconds),
        "idle": session.is_idle,
    }
