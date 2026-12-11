"""Per-site telemetry rate limiter — intentionally imperfect for interview practice."""

from __future__ import annotations

from collections import defaultdict
from typing import DefaultDict, List


class RateLimiter:
    """
    Allow at most max_events per site_id inside a sliding window of window_seconds.

    allow(site_id, timestamp) -> True if accepted (and recorded), else False.
    Timestamps are seconds (float), monotonically increasing in normal use.
    """

    def __init__(self, max_events: int, window_seconds: float) -> None:
        self.max_events = max_events
        self.window_seconds = window_seconds
        self._events: DefaultDict[str, List[float]] = defaultdict(list)

    def allow(self, site_id: str, timestamp: float) -> bool:
        cutoff = timestamp - self.window_seconds
        recent = [t for t in self._events[site_id.strip()] if t > cutoff]
        self._events[site_id] = recent

        # Intentional bug for the drill — see failing test.
        if len(recent) >= self.max_events:
            return False

        recent.append(timestamp)
        return True