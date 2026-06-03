from __future__ import annotations

from Quartz import (
    CGEventSourceSecondsSinceLastEventType,
    kCGAnyInputEventType,
    kCGEventSourceStateHIDSystemState,
)


class IdleDetector:
    """Detects user idle time via macOS HID event timestamps."""

    def __init__(self, idle_threshold_seconds: float) -> None:
        self.idle_threshold_seconds = idle_threshold_seconds

    def seconds_since_last_input(self) -> float:
        return float(
            CGEventSourceSecondsSinceLastEventType(
                kCGEventSourceStateHIDSystemState,
                kCGAnyInputEventType,
            )
        )

    def is_idle(self) -> bool:
        return self.seconds_since_last_input() >= self.idle_threshold_seconds
