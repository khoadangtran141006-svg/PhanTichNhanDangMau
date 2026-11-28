import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Dict, Optional

from modules.phone_tracker import PhoneTracker
from app.config import Settings


@dataclass
class SessionRuntime:
    phone_tracker: PhoneTracker
    lock: threading.Lock = field(default_factory=threading.Lock)
    frames_processed: int = 0
    phone_events: int = 0
    processing_seconds: float = 0.0
    phone_detected: bool = False


class RuntimeManager:
    def __init__(self, settings: Settings, clock: Callable[[], float] = time.time):
        self.settings = settings
        self.clock = clock
        self._items: Dict[int, SessionRuntime] = {}
        self._lock = threading.Lock()

    def now(self) -> float:
        return self.clock()

    def now_dt(self) -> datetime:
        return datetime.fromtimestamp(self.now(), timezone.utc).replace(tzinfo=None)

    def get_or_create(self, session_id: int) -> SessionRuntime:
        with self._lock:
            if session_id not in self._items:
                self._items[session_id] = SessionRuntime(
                    phone_tracker=PhoneTracker(self.settings.phone_hold_seconds, self.clock)
                )
            return self._items[session_id]

    def drop(self, session_id: int) -> None:
        with self._lock:
            self._items.pop(session_id, None)


_manager: Optional[RuntimeManager] = None


def get_runtime_manager() -> RuntimeManager:
    global _manager
    if _manager is None:
        from app.config import get_settings
        _manager = RuntimeManager(get_settings())
    return _manager
