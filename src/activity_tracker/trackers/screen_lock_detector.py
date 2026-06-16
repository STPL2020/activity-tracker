from __future__ import annotations

from Quartz import CGSessionCopyCurrentDictionary


class ScreenLockDetector:
    """Detects whether the macOS screen is locked."""

    def is_locked(self) -> bool:
        session = CGSessionCopyCurrentDictionary()
        if session is None:
            return True
        return bool(session.get("CGSSessionScreenIsLocked", 0))
