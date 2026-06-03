from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from activity_tracker.db.storage import ActivitySession, Storage


@dataclass
class AppTimeSummary:
    app_name: str
    active_seconds: float
    idle_seconds: float
    window_titles: list[str]


def _format_duration(seconds: float) -> str:
    total = int(seconds)
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}h {minutes}m"
    if minutes:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


class DailyReportGenerator:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage

    def generate(self, day: datetime | None = None) -> str:
        day = day or datetime.now()
        sessions = self.storage.sessions_for_date(day)
        screenshots = self.storage.screenshots_for_date(day)

        lines = [
            f"# Daily Activity Report — {day.strftime('%A, %B %d, %Y')}",
            "",
            self._summary_section(sessions),
            "",
            self._app_breakdown_section(sessions),
            "",
            self._timeline_section(sessions),
            "",
            self._screenshots_section(screenshots),
        ]
        return "\n".join(lines)

    def write_report(self, output_dir: Path, day: datetime | None = None) -> Path:
        day = day or datetime.now()
        output_dir.mkdir(parents=True, exist_ok=True)
        content = self.generate(day)
        filename = f"report_{day.strftime('%Y-%m-%d')}.md"
        path = output_dir / filename
        path.write_text(content)
        return path

    def _summary_section(self, sessions: list[ActivitySession]) -> str:
        active = sum(s.duration_seconds for s in sessions if not s.is_idle)
        idle = sum(s.duration_seconds for s in sessions if s.is_idle)
        apps = {s.app_name for s in sessions if not s.is_idle and s.app_name != "(Idle)"}

        return "\n".join(
            [
                "## Summary",
                "",
                f"- **Active time:** {_format_duration(active)}",
                f"- **Idle time:** {_format_duration(idle)}",
                f"- **Applications used:** {len(apps)}",
                f"- **Activity segments:** {len(sessions)}",
            ]
        )

    def _app_breakdown_section(self, sessions: list[ActivitySession]) -> str:
        by_app: dict[str, AppTimeSummary] = {}

    for session in sessions:
        name = session.work_label
        if name not in by_app:
            by_app[name] = AppTimeSummary(
                app_name=name,
                active_seconds=0.0,
                idle_seconds=0.0,
                window_titles=[],
            )
        summary = by_app[name]
            if session.is_idle:
                summary.idle_seconds += session.duration_seconds
            else:
                summary.active_seconds += session.duration_seconds
            if session.window_title and session.window_title not in summary.window_titles:
                summary.window_titles.append(session.window_title)

        ranked = sorted(
            by_app.values(),
            key=lambda s: s.active_seconds + s.idle_seconds,
            reverse=True,
        )

        lines = ["## Time by Application", ""]
        if not ranked:
            lines.append("_No activity recorded for this day._")
            return "\n".join(lines)

        lines.append("| Application | Active | Idle | Top windows |")
        lines.append("|-------------|--------|------|-------------|")

        for summary in ranked:
            windows = ", ".join(summary.window_titles[:3])
            if len(summary.window_titles) > 3:
                windows += f" (+{len(summary.window_titles) - 3} more)"
            lines.append(
                f"| {summary.app_name} | {_format_duration(summary.active_seconds)} "
                f"| {_format_duration(summary.idle_seconds)} | {windows or '—'} |"
            )

        return "\n".join(lines)

    def _timeline_section(self, sessions: list[ActivitySession]) -> str:
        lines = ["## Activity Timeline", ""]
        if not sessions:
            lines.append("_No sessions recorded._")
            return "\n".join(lines)

        for session in sessions:
            start = session.started_at.strftime("%H:%M")
            end = session.ended_at.strftime("%H:%M") if session.ended_at else "ongoing"
            duration = _format_duration(session.duration_seconds)
            title = session.window_title or "—"
            idle_tag = " *(idle)*" if session.is_idle else ""
            lines.append(
                f"- **{start}–{end}** ({duration}) — **{session.work_label}**{idle_tag}: {title}"
            )

        return "\n".join(lines)

    def _screenshots_section(self, screenshots: list) -> str:
        lines = ["## Screenshots", ""]
        if not screenshots:
            lines.append("_No screenshots captured._")
            return "\n".join(lines)

        by_hour: dict[str, int] = defaultdict(int)
        displays: set[int] = set()
        for shot in screenshots:
            by_hour[shot.captured_at.strftime("%H:00")] += 1
            displays.add(shot.display_index)

        lines.append(f"- **Total captures:** {len(screenshots)}")
        lines.append(f"- **Displays:** {', '.join(str(d) for d in sorted(displays))}")
        lines.append("- **By hour:**")
        for hour, count in sorted(by_hour.items()):
            lines.append(f"  - {hour}: {count} image(s)")

        return "\n".join(lines)
