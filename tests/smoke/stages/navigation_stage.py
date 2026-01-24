from __future__ import annotations

from typing import Any, Dict

from utils.helpers import ActionFailedError

from ..events.event_handlers import build_error_payload
from ..events.event_types import EventType
from .base_stage import BaseStage


class NavigationStage(BaseStage):
    def __init__(self) -> None:
        super().__init__(name="navigation", description="Navigate to target page")

    def _execute_impl(self) -> Dict[str, Any]:
        menu_path = tuple(self.context.spec.menu_path)
        query_path = self.context.spec.query_path
        self._emit(
            EventType.NAVIGATION_STARTED,
            {"menu_path": list(menu_path), "query_path": query_path, "url": self.context.base_test.page.url},
        )

        try:
            ok = bool(self.context.base_test.navigate_to(menu_path, query_path))
            if not ok:
                raise ActionFailedError(
                    "导航失败",
                    code="NAVIGATION_FAILED",
                    context={"menu_path": list(menu_path), "query_path": query_path},
                    url=self.context.base_test.page.url,
                )
        except Exception as exc:  # noqa: BLE001 - 需要事件上报
            error_payload = build_error_payload(exc, default_code="NAVIGATION_FAILED")
            self._emit(
                EventType.NAVIGATION_FAILED,
                {
                    "menu_path": list(menu_path),
                    "query_path": query_path,
                    "url": self.context.base_test.page.url,
                    "error": error_payload,
                },
            )
            raise

        url = self.context.base_test.page.url
        result = {
            "summary": "Navigation completed",
            "url": url,
            "menu_path": list(menu_path),
            "query_path": query_path,
        }
        self._emit(EventType.NAVIGATION_COMPLETED, result)
        return result


__all__ = ["NavigationStage"]
