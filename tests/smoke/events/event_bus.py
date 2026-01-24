from __future__ import annotations

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from threading import RLock
from typing import Callable, DefaultDict, Dict, Iterable, List, Optional
import logging

from .event_types import Event, EventType

logger = logging.getLogger(__name__)

EventListener = Callable[[Event], None]


class EventBus:
    """轻量同步事件总线（可选异步）。"""

    def __init__(self) -> None:
        self._listeners: DefaultDict[Optional[EventType], List[EventListener]] = defaultdict(list)
        self._lock = RLock()
        self._executor: Optional[ThreadPoolExecutor] = None

    def subscribe(self, event_type: Optional[EventType], listener: EventListener) -> None:
        """订阅指定事件；event_type=None 表示订阅所有事件。"""
        if listener is None:
            return
        with self._lock:
            self._listeners[event_type].append(listener)

    def emit(self, event: Event) -> None:
        """同步分发事件。单个 listener 异常不会影响其他 listener。"""
        listeners = self._collect_listeners(event.type)
        for listener in listeners:
            try:
                listener(event)
            except Exception as exc:  # noqa: BLE001 - 必须吞掉 listener 异常
                logger.exception("Event listener failed: type=%s, listener=%s, err=%s", event.type, listener, exc)

    def emit_async(self, event: Event, *, max_workers: int = 4) -> None:
        """异步分发事件（默认仍建议使用同步 emit）。"""
        if self._executor is None:
            self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="event-bus")

        listeners = self._collect_listeners(event.type)
        for listener in listeners:
            self._executor.submit(self._safe_invoke, listener, event)

    def clear(self) -> None:
        with self._lock:
            self._listeners.clear()
        if self._executor is not None:
            self._executor.shutdown(wait=False, cancel_futures=True)
            self._executor = None

    def _collect_listeners(self, event_type: EventType) -> List[EventListener]:
        with self._lock:
            specific = list(self._listeners.get(event_type, []))
            wildcard = list(self._listeners.get(None, []))
        return [*specific, *wildcard]

    @staticmethod
    def _safe_invoke(listener: EventListener, event: Event) -> None:
        try:
            listener(event)
        except Exception as exc:  # noqa: BLE001 - 必须吞掉 listener 异常
            logger.exception("Async event listener failed: type=%s, listener=%s, err=%s", event.type, listener, exc)


__all__ = ["EventBus", "EventListener"]
