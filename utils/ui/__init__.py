from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .capability_probe import CapabilityProbe
    from .dialog_utils import DialogUtils
    from .form_utils import FormUtils
    from .notification import Notification
    from .query_panel import QueryPanel
    from .table_utils import TableUtils
    from .waiter import Waiter

__all__ = (
    "CapabilityProbe",
    "DialogUtils",
    "FormUtils",
    "Notification",
    "QueryPanel",
    "TableUtils",
    "Waiter",
)

_EXPORTS = {
    "CapabilityProbe": ".capability_probe",
    "DialogUtils": ".dialog_utils",
    "FormUtils": ".form_utils",
    "Notification": ".notification",
    "QueryPanel": ".query_panel",
    "TableUtils": ".table_utils",
    "Waiter": ".waiter",
}


def __getattr__(name: str) -> Any:
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module = __import__(f"{__name__}{_EXPORTS[name]}", fromlist=[name])
    return getattr(module, name)