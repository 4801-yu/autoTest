from __future__ import annotations

from typing import Any, Dict

from utils.helpers import ActionFailedError

from tests.smoke.events.event_handlers import build_error_payload
from tests.smoke.events.event_types import EventType

from .base_stage import BaseStage
from .helpers import menu_path_str


class NavigationStage(BaseStage):
    name = "navigation"
    description = "Navigate to target page"

    def _execute_impl(self) -> Dict[str, Any]:
        assert self.context is not None
        base_test = self.context.base_test
        spec = self.context.spec

        menu_path = tuple(spec.menu_path)
        query_path = spec.query_path

        self._emit(
            EventType.NAVIGATION_STARTED,
            {
                "menu_path": list(menu_path),
                "query_path": query_path,
            },
        )

        try:
            ok = base_test.navigate_to(menu_path, query_path)
            if not ok:
                raise ActionFailedError(
                    "Navigation returned False",
                    code="NAVIGATION_FAILED",
                    context={"menu_path": menu_path_str(menu_path), "query_path": query_path},
                    url=base_test.page.url,
                )
            url = base_test.page.url
            self._emit(
                EventType.NAVIGATION_COMPLETED,
                {
                    "url": url,
                    "menu_path": list(menu_path),
                    "query_path": query_path,
                },
            )
            return {
                "url": url,
                "menu_path": list(menu_path),
                "query_path": query_path,
                "summary": f"Arrived at {menu_path_str(menu_path)}",
            }
        except Exception as exc:
            error = build_error_payload(exc)
            self._emit(
                EventType.NAVIGATION_FAILED,
                {
                    "menu_path": list(menu_path),
                    "query_path": query_path,
                    "url": getattr(base_test.page, "url", ""),
                    "error": error,
                },
            )
            raise
