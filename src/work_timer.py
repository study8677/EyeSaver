from multiprocessing import Lock, Value
from time import monotonic


class WorkTimer:
    """One active-work clock shared by the tray, reminder thread and dashboard."""

    def __init__(self):
        # Read and update the whole state together, including across processes.
        self._lock = Lock()
        self._started_at = Value("d", monotonic(), lock=False)
        self._paused_at = Value("d", 0.0, lock=False)
        self._paused = Value("b", False, lock=False)

    def snapshot(self) -> tuple[float, bool]:
        """Return active seconds and pause status from the same instant."""
        with self._lock:
            paused = bool(self._paused.value)
            end = self._paused_at.value if paused else monotonic()
            return end - self._started_at.value, paused

    def toggle_pause(self) -> bool:
        """Exclude the entire pause from this cycle and return the new state."""
        with self._lock:
            now = monotonic()
            if self._paused.value:
                self._started_at.value += now - self._paused_at.value
            else:
                self._paused_at.value = now
            self._paused.value = not self._paused.value
            return bool(self._paused.value)

    def restart_if_due(self, duration_seconds: float) -> bool:
        """Start the next cycle only when a running timer reaches its limit."""
        with self._lock:
            if self._paused.value:
                return False
            now = monotonic()
            if now - self._started_at.value < duration_seconds:
                return False
            self._started_at.value = now
            return True
