from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from activity_tracker.db.storage import ActivitySession, Storage
from activity_tracker.reports.daily_report import DailyReportGenerator
from activity_tracker.reports.formatting import (
    aggregate_by_category,
    aggregate_by_day,
    aggregate_by_hour,
    aggregate_by_label,
    format_duration,
    month_bounds,
    week_bounds,
)


def _category_section(sessions: list[ActivitySession]) -> str:
    by_cat = aggregate_by_category(sessions)
    ranked = sorted(by_cat.items(), key=lambda x: x[1], reverse=True)
    lines = ["## Time by Category", ""]
    if not ranked:
        lines.append("_No activity recorded._")
        return "\n".join(lines)
    lines.extend(["| Category | Time |", "|----------|------|"])
    for name, secs in ranked:
        lines.append(f"| {name} | {format_duration(secs)} |")
    return "\n".join(lines)


class WeeklyReportGenerator:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage

    def period_for(self, day: datetime) -> tuple[datetime, datetime]:
        return week_bounds(day)

    def generate(self, day: datetime | None = None) -> str:
        day = day or datetime.now()
        start, end = self.period_for(day)
        sessions = self.storage.sessions_for_range(start, end)
        screenshots = self.storage.screenshots_for_range(start, end)

        lines = [
            f"# Weekly Smart Report — {start.strftime('%b %d')} – {end.strftime('%b %d, %Y')}",
            "",
            self._insights_section(sessions, start, end),
            "",
            self._daily_breakdown_section(sessions, start, end),
            "",
            _category_section(sessions),
            "",
            self._app_breakdown_section(sessions),
            "",
            self._focus_patterns_section(sessions),
            "",
            self._screenshots_section(screenshots),
        ]
        return "\n".join(lines)

    def write_report(self, output_dir: Path, day: datetime | None = None) -> Path:
        day = day or datetime.now()
        start, _ = self.period_for(day)
        output_dir.mkdir(parents=True, exist_ok=True)
        content = self.generate(day)
        filename = f"report_weekly_{start.strftime('%Y-%m-%d')}.md"
        path = output_dir / filename
        path.write_text(content)
        return path

    def _insights_section(
        self, sessions: list[ActivitySession], start: datetime, end: datetime
    ) -> str:
        active = sum(s.duration_seconds for s in sessions if not s.is_idle)
        idle = sum(s.duration_seconds for s in sessions if s.is_idle)
        by_day = aggregate_by_day(sessions)
        days_with_data = len(by_day)
        total_days = (end.date() - start.date()).days + 1
        avg_active = active / days_with_data if days_with_data else 0

        lines = [
            "## Smart Summary",
            "",
            f"- **Total active time:** {format_duration(active)}",
            f"- **Total idle time:** {format_duration(idle)}",
            f"- **Days tracked:** {days_with_data} of {total_days}",
            f"- **Average active per tracked day:** {format_duration(avg_active)}",
        ]

        if by_day:
            best_day = max(by_day.items(), key=lambda x: x[1][0])
            lines.append(
                f"- **Most productive day:** {best_day[0]} "
                f"({format_duration(best_day[1][0])} active)"
            )

        by_label = aggregate_by_label(sessions)
        if by_label:
            top_app, top_secs = max(by_label.items(), key=lambda x: x[1])
            focus_pct = (top_secs / active * 100) if active else 0
            lines.append(
                f"- **Top focus area:** {top_app} "
                f"({format_duration(top_secs)}, {focus_pct:.0f}% of active time)"
            )

        return "\n".join(lines)

    def _daily_breakdown_section(
        self, sessions: list[ActivitySession], start: datetime, end: datetime
    ) -> str:
        by_day = aggregate_by_day(sessions)
        lines = ["## Daily Breakdown", "", "| Day | Active | Idle |", "|-----|--------|------|"]

        current = start
        while current <= end:
            key = current.strftime("%Y-%m-%d")
            active, idle = by_day.get(key, (0.0, 0.0))
            day_name = current.strftime("%a %b %d")
            if active or idle:
                lines.append(
                    f"| {day_name} | {format_duration(active)} | {format_duration(idle)} |"
                )
            else:
                lines.append(f"| {day_name} | — | — |")
            current += timedelta(days=1)

        return "\n".join(lines)

    def _app_breakdown_section(self, sessions: list[ActivitySession]) -> str:
        by_label = aggregate_by_label(sessions)
        ranked = sorted(by_label.items(), key=lambda x: x[1], reverse=True)

        lines = ["## Time by Application / Context", ""]
        if not ranked:
            lines.append("_No activity recorded for this week._")
            return "\n".join(lines)

        lines.extend(["| Rank | Application / Context | Active time |", "|------|----------------------|-------------|"])
        for i, (name, secs) in enumerate(ranked[:15], 1):
            lines.append(f"| {i} | {name} | {format_duration(secs)} |")

        return "\n".join(lines)

    def _focus_patterns_section(self, sessions: list[ActivitySession]) -> str:
        by_hour = aggregate_by_hour(sessions)
        lines = ["## Focus Patterns", ""]

        if not by_hour:
            lines.append("_Not enough data to detect patterns._")
            return "\n".join(lines)

        peak_hour = max(by_hour.items(), key=lambda x: x[1])
        lines.append(
            f"- **Peak activity hour:** {peak_hour[0]:02d}:00–{peak_hour[0]:02d}:59 "
            f"({format_duration(peak_hour[1])})"
        )

        morning = sum(v for h, v in by_hour.items() if 6 <= h < 12)
        afternoon = sum(v for h, v in by_hour.items() if 12 <= h < 18)
        evening = sum(v for h, v in by_hour.items() if h >= 18 or h < 6)
        total = morning + afternoon + evening
        if total:
            lines.append(
                f"- **Morning (6am–12pm):** {format_duration(morning)} "
                f"({morning / total * 100:.0f}%)"
            )
            lines.append(
                f"- **Afternoon (12pm–6pm):** {format_duration(afternoon)} "
                f"({afternoon / total * 100:.0f}%)"
            )
            lines.append(
                f"- **Evening/night:** {format_duration(evening)} "
                f"({evening / total * 100:.0f}%)"
            )

        return "\n".join(lines)

    def _screenshots_section(self, screenshots: list) -> str:
        lines = ["## Screenshots", ""]
        if not screenshots:
            lines.append("_No screenshots captured this week._")
            return "\n".join(lines)

        by_day: dict[str, int] = defaultdict(int)
        for shot in screenshots:
            by_day[shot.captured_at.strftime("%Y-%m-%d")] += 1

        lines.append(f"- **Total captures:** {len(screenshots)}")
        lines.append("- **By day:**")
        for day, count in sorted(by_day.items()):
            lines.append(f"  - {day}: {count} image(s)")

        return "\n".join(lines)


class MonthlyReportGenerator:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage
        self._daily = DailyReportGenerator(storage)

    def period_for(self, day: datetime) -> tuple[datetime, datetime]:
        return month_bounds(day)

    def generate(self, day: datetime | None = None) -> str:
        day = day or datetime.now()
        start, end = self.period_for(day)
        sessions = self.storage.sessions_for_range(start, end)
        screenshots = self.storage.screenshots_for_range(start, end)

        lines = [
            f"# Monthly Smart Report — {start.strftime('%B %Y')}",
            "",
            self._insights_section(sessions, start, end),
            "",
            self._weekly_breakdown_section(sessions, start, end),
            "",
            _category_section(sessions),
            "",
            self._app_breakdown_section(sessions),
            "",
            self._top_contexts_section(sessions),
            "",
            self._screenshots_section(screenshots),
        ]
        return "\n".join(lines)

    def write_report(self, output_dir: Path, day: datetime | None = None) -> Path:
        day = day or datetime.now()
        start, _ = self.period_for(day)
        output_dir.mkdir(parents=True, exist_ok=True)
        content = self.generate(day)
        filename = f"report_monthly_{start.strftime('%Y-%m')}.md"
        path = output_dir / filename
        path.write_text(content)
        return path

    def _insights_section(
        self, sessions: list[ActivitySession], start: datetime, end: datetime
    ) -> str:
        active = sum(s.duration_seconds for s in sessions if not s.is_idle)
        idle = sum(s.duration_seconds for s in sessions if s.is_idle)
        by_day = aggregate_by_day(sessions)
        days_with_data = len(by_day)
        total_days = (end.date() - start.date()).days + 1
        avg_active = active / days_with_data if days_with_data else 0

        lines = [
            "## Smart Summary",
            "",
            f"- **Total active time:** {format_duration(active)}",
            f"- **Total idle time:** {format_duration(idle)}",
            f"- **Days tracked:** {days_with_data} of {total_days}",
            f"- **Average active per tracked day:** {format_duration(avg_active)}",
        ]

        if by_day:
            best_day = max(by_day.items(), key=lambda x: x[1][0])
            lines.append(
                f"- **Most productive day:** {best_day[0]} "
                f"({format_duration(best_day[1][0])} active)"
            )

        by_label = aggregate_by_label(sessions)
        if by_label:
            top_three = sorted(by_label.items(), key=lambda x: x[1], reverse=True)[:3]
            lines.append("- **Top focus areas:**")
            for name, secs in top_three:
                pct = (secs / active * 100) if active else 0
                lines.append(f"  - {name}: {format_duration(secs)} ({pct:.0f}%)")

        return "\n".join(lines)

    def _weekly_breakdown_section(
        self, sessions: list[ActivitySession], start: datetime, end: datetime
    ) -> str:
        by_day = aggregate_by_day(sessions)
        lines = ["## Weekly Breakdown", "", "| Week | Active | Idle | Days tracked |", "|------|--------|------|--------------|"]

        week_start = start - timedelta(days=start.weekday())
        while week_start <= end:
            week_end = min(week_start + timedelta(days=6), end)
            week_active = 0.0
            week_idle = 0.0
            days_tracked = 0
            current = week_start
            while current <= week_end:
                if current >= start:
                    key = current.strftime("%Y-%m-%d")
                    active, idle = by_day.get(key, (0.0, 0.0))
                    week_active += active
                    week_idle += idle
                    if active or idle:
                        days_tracked += 1
                current += timedelta(days=1)

            label = f"{week_start.strftime('%b %d')} – {week_end.strftime('%b %d')}"
            if week_active or week_idle:
                lines.append(
                    f"| {label} | {format_duration(week_active)} | "
                    f"{format_duration(week_idle)} | {days_tracked} |"
                )
            week_start += timedelta(days=7)

        if len(lines) == 4:
            lines.append("| — | — | — | — |")

        return "\n".join(lines)

    def _app_breakdown_section(self, sessions: list[ActivitySession]) -> str:
        by_label = aggregate_by_label(sessions)
        ranked = sorted(by_label.items(), key=lambda x: x[1], reverse=True)

        lines = ["## Time by Application / Context", ""]
        if not ranked:
            lines.append("_No activity recorded for this month._")
            return "\n".join(lines)

        lines.extend(["| Rank | Application / Context | Active time |", "|------|----------------------|-------------|"])
        for i, (name, secs) in enumerate(ranked[:20], 1):
            lines.append(f"| {i} | {name} | {format_duration(secs)} |")

        return "\n".join(lines)

    def _top_contexts_section(self, sessions: list[ActivitySession]) -> str:
        window_seconds: dict[str, float] = defaultdict(float)
        for session in sessions:
            if session.is_idle or not session.window_title:
                continue
            key = f"{session.app_name}: {session.window_title}"
            window_seconds[key] += session.duration_seconds

        ranked = sorted(window_seconds.items(), key=lambda x: x[1], reverse=True)[:10]
        lines = ["## Top Work Contexts", ""]
        if not ranked:
            lines.append("_No window context data available._")
            return "\n".join(lines)

        for i, (ctx, secs) in enumerate(ranked, 1):
            lines.append(f"{i}. **{ctx}** — {format_duration(secs)}")

        return "\n".join(lines)

    def _screenshots_section(self, screenshots: list) -> str:
        lines = ["## Screenshots", ""]
        if not screenshots:
            lines.append("_No screenshots captured this month._")
            return "\n".join(lines)

        by_week: dict[str, int] = defaultdict(int)
        for shot in screenshots:
            week_start = shot.captured_at - timedelta(days=shot.captured_at.weekday())
            by_week[week_start.strftime("%Y-%m-%d")] += 1

        lines.append(f"- **Total captures:** {len(screenshots)}")
        lines.append("- **By week (week starting):**")
        for week, count in sorted(by_week.items()):
            lines.append(f"  - {week}: {count} image(s)")

        return "\n".join(lines)
