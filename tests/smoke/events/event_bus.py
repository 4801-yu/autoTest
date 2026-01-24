from __future__ import annotations

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import threading
from typing import Callable, DefaultDict, Dict, Iterable, List, Optional

from utils.logger import get_logger

from .event_types import Event, EventType

logger = get_logger("SmokeEventBus")

EventListener = Callable[[Event], None]


class EventBus:
    """Synchronous event bus with optional async emission."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._listeners: DefaultDict[Optional[EventType], List[EventListener]] = defaultdict(list)
        self._executor: Optional[ThreadPoolExecutor] = None

    def subscribe(self, event_type: Optional[EventType], listener: EventListener) -> None:
        """Register a listener for a specific event type or all events (None)."""
        if listener is None:
            return
        with self._lock:
            self._listeners[event_type].append(listener)

    def emit(self, event: Event) -> None:
        """Emit an event to all listeners. Listener failures are isolated."""
        listeners = self._listeners_for(event.type)
        for listener in listeners:
            try:
                listener(event)
            except Exception:
                logger.exception("Event listener failed", extra={"event_type": event.type, "stage": event.stage})

    def emit_async(self, event: Event, max_workers: int = 4) -> None:
        """Emit an event asynchronously using a ThreadPoolExecutor."""
        executor = self._ensure_executor(max_workers=max_workers)
        executor.submit(self.emit, event)

    def clear(self) -> None:
        """Remove all listeners and shutdown background executor."""
        with self._lock:
            self._listeners.clear()
            executor = self._executor
            self._executor = None
        if executor is not None:
            executor.shutdown(wait=False, cancel_futures=True)

    def _listeners_for(self, event_type: EventType) -> Iterable[EventListener]:
        with self._lock:
            specific = list(self._listeners.get(event_type, ()))
            wildcard = list(self._listeners.get(None, ()))
        return [*wildcard, *specific]

    def _ensure_executor(self, max_workers: int) -> ThreadPoolExecutor:
        with self._lock:
            if self._executor is None:
                self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="smoke-events")
            return self._executor


__all__ = ["EventBus", "EventListener"]
