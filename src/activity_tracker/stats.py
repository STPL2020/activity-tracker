from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from activity_tracker.categories import categorize_app
from activity_tracker.db.storage import ActivitySession, Storage
from activity_tracker.reports.formatting import format_duration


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
            "active_time": format_duration(self.active_seconds),
            "idle_time": format_duration(self.idle_seconds),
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
            "duration": format_duration(secs),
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


def detailed_day_activity(storage: Storage, day: datetime | None = None) -> dict:
    """ActivityWatch-style detailed breakdown for a single day."""
    day = day or datetime.now()
    sessions = storage.sessions_for_date(day)
    day_start = day.replace(hour=0, minute=0, second=0, microsecond=0)

    active_total = sum(s.duration_seconds for s in sessions if not s.is_idle)
    idle_total = sum(s.duration_seconds for s in sessions if s.is_idle)

    category_seconds: dict[str, float] = defaultdict(float)
    category_colors: dict[str, str] = {}
    app_stats: dict[str, dict] = {}
    title_seconds: dict[tuple[str, str], float] = defaultdict(float)
    project_seconds: dict[str, float] = defaultdict(float)
    hourly_active: dict[int, float] = defaultdict(float)
    hourly_idle: dict[int, float] = defaultdict(float)
    timeline_blocks: list[dict] = []

    for session in sessions:
        cat = categorize_app(
            session.app_name,
            session.bundle_id,
            session.window_title,
            session.is_idle,
        )
        category_seconds[cat.name] += session.duration_seconds
        category_colors[cat.name] = cat.color

        if session.app_name not in app_stats:
            app_stats[session.app_name] = {
                "app": session.app_name,
                "category": cat.name,
                "color": cat.color,
                "seconds": 0.0,
                "session_count": 0,
            }
        app_stats[session.app_name]["seconds"] += session.duration_seconds
        app_stats[session.app_name]["session_count"] += 1

        if not session.is_idle and session.window_title:
            title_seconds[(session.app_name, session.window_title)] += session.duration_seconds

        if not session.is_idle and session.project_name:
            project_seconds[session.project_name] += session.duration_seconds

        end_at = session.ended_at or datetime.now()
        hour = session.started_at.hour
        if session.is_idle:
            hourly_idle[hour] += session.duration_seconds
        else:
            hourly_active[hour] += session.duration_seconds

        start_minutes = _minutes_since_midnight(session.started_at, day_start)
        end_minutes = _minutes_since_midnight(end_at, day_start)

        timeline_blocks.append(
            {
                "start": session.started_at.strftime("%H:%M"),
                "end": end_at.strftime("%H:%M"),
                "start_minutes": start_minutes,
                "end_minutes": end_minutes,
                "duration_seconds": session.duration_seconds,
                "duration": format_duration(session.duration_seconds),
                "app": session.app_name,
                "title": session.window_title or "",
                "project": session.project_name or "",
                "category": cat.name,
                "color": cat.color,
                "idle": session.is_idle,
                "bundle_id": session.bundle_id or "",
            }
        )

    categories = []
    for name, secs in sorted(category_seconds.items(), key=lambda x: x[1], reverse=True):
        pct = (secs / (active_total + idle_total) * 100) if (active_total + idle_total) else 0
        categories.append(
            {
                "name": name,
                "seconds": secs,
                "duration": format_duration(secs),
                "color": category_colors[name],
                "percent": round(pct, 1),
            }
        )

    hourly = []
    for h in range(24):
        active = hourly_active[h]
        idle = hourly_idle[h]
        if active or idle:
            hourly.append(
                {
                    "hour": h,
                    "label": f"{h:02d}:00",
                    "active_seconds": active,
                    "idle_seconds": idle,
                    "active": format_duration(active),
                    "idle": format_duration(idle) if idle else "",
                }
            )

    top_titles = [
        {
            "app": app,
            "title": title,
            "seconds": secs,
            "duration": format_duration(secs),
        }
        for (app, title), secs in sorted(title_seconds.items(), key=lambda x: x[1], reverse=True)[:25]
    ]

    top_projects = [
        {
            "project": name,
            "seconds": secs,
            "duration": format_duration(secs),
        }
        for name, secs in sorted(project_seconds.items(), key=lambda x: x[1], reverse=True)[:15]
    ]

    apps_detailed = [
        {
            **info,
            "duration": format_duration(info["seconds"]),
        }
        for info in sorted(app_stats.values(), key=lambda x: x["seconds"], reverse=True)
    ]

    return {
        "date": day.strftime("%Y-%m-%d"),
        "active_seconds": active_total,
        "idle_seconds": idle_total,
        "active_time": format_duration(active_total),
        "idle_time": format_duration(idle_total),
        "session_count": len(sessions),
        "categories": categories,
        "hourly": hourly,
        "timeline_blocks": timeline_blocks,
        "top_titles": top_titles,
        "top_projects": top_projects,
        "apps_detailed": apps_detailed,
        "events": [_session_to_event(s) for s in reversed(sessions)],
    }


def recent_timeline(storage: Storage, day: datetime | None = None, limit: int = 20) -> list[dict]:
    day = day or datetime.now()
    sessions = storage.sessions_for_date(day)
    recent = sessions[-limit:] if len(sessions) > limit else sessions
    return [_session_to_timeline_item(s) for s in reversed(recent)]


def _minutes_since_midnight(dt: datetime, day_start: datetime) -> float:
    delta = dt - day_start
    return max(0.0, min(1440.0, delta.total_seconds() / 60))


def _session_to_timeline_item(session: ActivitySession) -> dict:
    cat = categorize_app(
        session.app_name,
        session.bundle_id,
        session.window_title,
        session.is_idle,
    )
    return {
        "app": session.work_label,
        "window": session.window_title or "—",
        "project": session.project_name or "",
        "start": session.started_at.strftime("%H:%M"),
        "end": session.ended_at.strftime("%H:%M") if session.ended_at else "now",
        "duration": format_duration(session.duration_seconds),
        "idle": session.is_idle,
        "category": cat.name,
        "color": cat.color,
    }


def _session_to_event(session: ActivitySession) -> dict:
    cat = categorize_app(
        session.app_name,
        session.bundle_id,
        session.window_title,
        session.is_idle,
    )
    return {
        "id": session.id,
        "start": session.started_at.strftime("%H:%M:%S"),
        "end": session.ended_at.strftime("%H:%M:%S") if session.ended_at else "ongoing",
        "duration": format_duration(session.duration_seconds),
        "duration_seconds": session.duration_seconds,
        "app": session.app_name,
        "title": session.window_title or "",
        "project": session.project_name or "",
        "category": cat.name,
        "color": cat.color,
        "idle": session.is_idle,
        "bundle_id": session.bundle_id or "",
    }
