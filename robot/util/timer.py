"""
Timing on the millisecond tick clock
"""

import time


class Timer:
    """A stopwatch. It starts out stopped."""

    def __init__(self) -> None:
        self._start_ms: int | None = None

    def restart(self) -> None:
        self._start_ms = time.ticks_ms()

    def stop(self) -> None:
        self._start_ms = None

    def is_running(self) -> bool:
        return self._start_ms is not None

    def elapsed_ms(self) -> int:
        """Milliseconds since the last restart; 0 while stopped."""
        if self._start_ms is None:
            return 0
        return time.ticks_diff(time.ticks_ms(), self._start_ms)

    def has_elapsed(self, duration_ms: int) -> bool:
        """True once `duration_ms` has passed since the last restart. Never true while stopped."""
        return self.is_running() and self.elapsed_ms() >= duration_ms

    def restart_if_elapsed(self, period_ms: int) -> bool:
        """
        If `period_ms` has passed since the last restart, restart the timer and return True.
        (Always restarts if stopped.)
        """
        if self.is_running() and self.elapsed_ms() < period_ms:
            return False
        self.restart()
        return True


class Timeout:
    def __init__(self, duration_ms: int) -> None:
        self.duration_ms = duration_ms
        self._since_refresh = Timer()

    def refresh(self) -> None:
        self._since_refresh.restart()

    def is_fresh(self) -> bool:
        return self._since_refresh.is_running() and not self._since_refresh.has_elapsed(self.duration_ms)
