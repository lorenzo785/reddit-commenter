"""Reusable human-like pacing.

A fixed cron interval is an obvious bot signature. `HumanJitter` sleeps a
random amount inside a configured range so polling looks organic. Kept as a
standalone, dependency-free component so it can be reused anywhere later
(e.g. spacing out comment posts) without dragging in the rest of the app.
"""
from __future__ import annotations

import logging
import random
import time

logger = logging.getLogger(__name__)


class HumanJitter:
    """Sleeps a uniformly-random duration within [min_seconds, max_seconds]."""

    def __init__(self, min_seconds: float, max_seconds: float) -> None:
        if min_seconds <= 0 or max_seconds <= 0:
            raise ValueError("jitter bounds must be positive")
        if min_seconds > max_seconds:
            raise ValueError("min_seconds cannot exceed max_seconds")
        self.min_seconds = float(min_seconds)
        self.max_seconds = float(max_seconds)

    def next_delay(self) -> float:
        """Return the next randomized delay without sleeping (testable)."""
        return random.uniform(self.min_seconds, self.max_seconds)

    def wait(self) -> float:
        """Sleep for a randomized delay. Returns the delay used (seconds)."""
        delay = self.next_delay()
        logger.info("Sleeping %.1fs before next poll", delay)
        time.sleep(delay)
        return delay
