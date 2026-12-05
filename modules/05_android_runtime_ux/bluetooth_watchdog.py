from __future__ import annotations

import threading
import time


class RouteDebouncer:
    """Platform-neutral core for an Android AudioDeviceCallback watchdog."""
    def __init__(self, delay_seconds: float = 0.35):
        self.delay = delay_seconds
        self._timer: threading.Timer | None = None
        self._lock = threading.Lock()

    def event(self, callback) -> None:
        with self._lock:
            if self._timer:
                self._timer.cancel()
            self._timer = threading.Timer(self.delay, callback)
            self._timer.daemon = True
            self._timer.start()

    def close(self) -> None:
        with self._lock:
            if self._timer:
                self._timer.cancel()
                self._timer = None

