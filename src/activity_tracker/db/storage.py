from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterator


@dataclass
class ActivitySession:
    id: int
    app_name: str
    window_title: str
    started_at: datetime
    ended_at: datetime | None
    duration_seconds: float
    is_idle: bool
    window_id: int | None = None
    project_name: str = ""
    bundle_id: str = ""

    @property
    def work_label(self) -> str:
        if self.project_name and self.project_name != self.app_name:
            return f"{self.app_name} · {self.project_name}"
        if self.window_title:
            return f"{self.app_name} — {self.window_title}"
        return self.app_name


@dataclass
class ScreenshotRecord:
    id: int
    captured_at: datetime
    file_path: str
    display_index: int
    width: int
    height: int


class Storage:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS activity_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    app_name TEXT NOT NULL,
                    window_title TEXT NOT NULL DEFAULT '',
                    started_at TEXT NOT NULL,
                    ended_at TEXT,
                    duration_seconds REAL NOT NULL DEFAULT 0,
                    is_idle INTEGER NOT NULL DEFAULT 0
                );

                CREATE INDEX IF NOT EXISTS idx_activity_started
                    ON activity_sessions(started_at);

                CREATE TABLE IF NOT EXISTS screenshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    captured_at TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    display_index INTEGER NOT NULL,
                    width INTEGER NOT NULL,
                    height INTEGER NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_screenshots_captured
                    ON screenshots(captured_at);
                """
            )
            self._migrate(conn)

    def _migrate(self, conn: sqlite3.Connection) -> None:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(activity_sessions)")}
        if "window_id" not in columns:
            conn.execute("ALTER TABLE activity_sessions ADD COLUMN window_id INTEGER")
        if "project_name" not in columns:
            conn.execute(
                "ALTER TABLE activity_sessions ADD COLUMN project_name TEXT NOT NULL DEFAULT ''"
            )
        if "bundle_id" not in columns:
            conn.execute(
                "ALTER TABLE activity_sessions ADD COLUMN bundle_id TEXT NOT NULL DEFAULT ''"
            )

    def start_session(
        self,
        app_name: str,
        window_title: str,
        started_at: datetime,
        is_idle: bool = False,
        window_id: int | None = None,
        project_name: str = "",
        bundle_id: str = "",
    ) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO activity_sessions (
                    app_name, window_title, started_at, is_idle, window_id, project_name, bundle_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    app_name,
                    window_title,
                    started_at.isoformat(),
                    int(is_idle),
                    window_id,
                    project_name,
                    bundle_id,
                ),
            )
            return int(cur.lastrowid)

    def end_session(self, session_id: int, ended_at: datetime) -> None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT started_at FROM activity_sessions WHERE id = ?",
                (session_id,),
            ).fetchone()
            if row is None:
                return
            started = datetime.fromisoformat(row["started_at"])
            duration = (ended_at - started).total_seconds()
            conn.execute(
                """
                UPDATE activity_sessions
                SET ended_at = ?, duration_seconds = ?
                WHERE id = ?
                """,
                (ended_at.isoformat(), duration, session_id),
            )

    def close_open_sessions(self, ended_at: datetime) -> None:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, started_at FROM activity_sessions WHERE ended_at IS NULL"
            ).fetchall()
            for row in rows:
                started = datetime.fromisoformat(row["started_at"])
                duration = (ended_at - started).total_seconds()
                conn.execute(
                    """
                    UPDATE activity_sessions
                    SET ended_at = ?, duration_seconds = ?
                    WHERE id = ?
                    """,
                    (ended_at.isoformat(), duration, row["id"]),
                )

    def get_open_session_id(self) -> int | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM activity_sessions WHERE ended_at IS NULL ORDER BY id DESC LIMIT 1"
            ).fetchone()
            return int(row["id"]) if row else None

    def insert_screenshot(
        self,
        captured_at: datetime,
        file_path: str,
        display_index: int,
        width: int,
        height: int,
    ) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO screenshots (captured_at, file_path, display_index, width, height)
                VALUES (?, ?, ?, ?, ?)
                """,
                (captured_at.isoformat(), file_path, display_index, width, height),
            )
            return int(cur.lastrowid)

    def sessions_for_date(self, day: datetime) -> list[ActivitySession]:
        start, end = _day_bounds(day)
        return self.sessions_for_range(start, end)

    def screenshots_for_date(self, day: datetime) -> list[ScreenshotRecord]:
        start, end = _day_bounds(day)
        return self.screenshots_for_range(start, end)

    def sessions_for_range(
        self, start: datetime, end: datetime
    ) -> list[ActivitySession]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM activity_sessions
                WHERE started_at >= ? AND started_at <= ?
                ORDER BY started_at
                """,
                (start.isoformat(), end.isoformat()),
            ).fetchall()
        return [_row_to_session(r) for r in rows]

    def screenshots_for_range(
        self, start: datetime, end: datetime
    ) -> list[ScreenshotRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM screenshots
                WHERE captured_at >= ? AND captured_at <= ?
                ORDER BY captured_at
                """,
                (start.isoformat(), end.isoformat()),
            ).fetchall()
        return [_row_to_screenshot(r) for r in rows]


def _day_bounds(day: datetime) -> tuple[datetime, datetime]:
    start = day.replace(hour=0, minute=0, second=0, microsecond=0)
    end = day.replace(hour=23, minute=59, second=59, microsecond=999999)
    return start, end


def _row_to_session(row: sqlite3.Row) -> ActivitySession:
    keys = row.keys()
    return ActivitySession(
        id=row["id"],
        app_name=row["app_name"],
        window_title=row["window_title"] or "",
        started_at=datetime.fromisoformat(row["started_at"]),
        ended_at=datetime.fromisoformat(row["ended_at"]) if row["ended_at"] else None,
        duration_seconds=row["duration_seconds"],
        is_idle=bool(row["is_idle"]),
        window_id=row["window_id"] if "window_id" in keys else None,
        project_name=(row["project_name"] or "") if "project_name" in keys else "",
        bundle_id=(row["bundle_id"] or "") if "bundle_id" in keys else "",
    )


def _row_to_screenshot(row: sqlite3.Row) -> ScreenshotRecord:
    return ScreenshotRecord(
        id=row["id"],
        captured_at=datetime.fromisoformat(row["captured_at"]),
        file_path=row["file_path"],
        display_index=row["display_index"],
        width=row["width"],
        height=row["height"],
    )
