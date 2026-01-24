from __future__ import annotations

from dataclasses import asdict, is_dataclass
from datetime import date, datetime
import random
import re
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from playwright.sync_api import Locator

from utils.ui.form_utils import ControlType, FieldMeta


ACTION_ALIASES = {
    "查询": "QUERY",
    "搜索": "QUERY",
    "query": "QUERY",
    "查询接口": "QUERY",
    "新增": "CREATE",
    "创建": "CREATE",
    "新建": "CREATE",
    "添加": "CREATE",
    "create": "CREATE",
    "编辑": "UPDATE",
    "修改": "UPDATE",
    "更新": "UPDATE",
    "update": "UPDATE",
    "删除": "DELETE",
    "移除": "DELETE",
    "批量删除": "DELETE",
    "delete": "DELETE",
    "导入": "IMPORT",
    "import": "IMPORT",
    "导出": "EXPORT",
    "export": "EXPORT",
}

KEY_PATTERNS = ("编码", "名称", "单号", "编号", "code", "name")
UNSAFE_UPDATE_PATTERNS = ("编码", "编号", "单号", "code", "id", "key", "唯一")


def normalize_action(action_label: str) -> str:
    if not action_label:
        return "UNKNOWN"
    raw = action_label.strip()
    if raw in ACTION_ALIASES:
        return ACTION_ALIASES[raw]
    lower = raw.lower()
    if lower in ACTION_ALIASES:
        return ACTION_ALIASES[lower]
    upper = raw.upper()
    return ACTION_ALIASES.get(upper.lower(), upper)


def menu_path_str(menu_path: Sequence[str]) -> str:
    return " > ".join([item for item in menu_path if item])


def safe_slug(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff_-]+", "_", text or "artifact")
    return cleaned.strip("_")[:80] or "artifact"


def now_token() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def value_for_field(field: FieldMeta, *, seed: Optional[str] = None) -> Any:
    token = seed or now_token()
    ct = field.control_type
    if ct in (ControlType.INPUT, ControlType.JSON_INPUT):
        return f"auto_{token}"
    if ct == ControlType.NUMBER_INPUT:
        return random.randint(1, 100)
    if ct == ControlType.DATE_PICKER:
        return date.today().isoformat()
    if ct == ControlType.SWITCH:
        return True
    if ct in (ControlType.RADIO, ControlType.CHECKBOX):
        return "__AUTO_FIRST__"
    if ct in (
        ControlType.SELECT,
        ControlType.DICT_SELECT,
        ControlType.TREE_SELECT,
        ControlType.REMOTE_SELECT,
    ):
        return "__AUTO_FIRST__"
    return f"auto_{token}"


def to_field_items(fields: Iterable[Any]) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    for field in fields:
        if isinstance(field, Mapping):
            label = str(field.get("label", "")).strip()
            if label:
                items.append({"label": label, **{k: v for k, v in field.items() if k != "label"}})
        elif is_dataclass(field):
            data = asdict(field)
            label = str(data.get("label", "")).strip()
            if label:
                items.append(data)
        else:
            label = str(getattr(field, "label", field) or "").strip()
            if label:
                items.append({"label": label})
    return items


def build_criteria(filled_data: Mapping[str, Any]) -> Tuple[Dict[str, str], List[Dict[str, str]]]:
    if not filled_data:
        return {}, []

    criteria: Dict[str, str] = {}
    primary_keys: List[Dict[str, str]] = []

    keys = list(filled_data.keys())
    preferred = [
        key for key in keys if any(pattern.lower() in str(key).lower() for pattern in KEY_PATTERNS)
    ]
    selected = preferred[:1] if preferred else keys[:1]

    for key in selected:
        value = filled_data.get(key)
        if value in (None, ""):
            continue
        criteria[str(key)] = str(value)
        primary_keys.append({"key": str(key), "value": str(value)})

    if not criteria:
        key = keys[0]
        value = filled_data.get(key)
        criteria[str(key)] = "" if value is None else str(value)
        primary_keys.append({"key": str(key), "value": criteria[str(key)]})

    return criteria, primary_keys[:3]


def visible_button_texts(root: Locator) -> List[str]:
    buttons = root.locator("button, .el-button, .ant-btn")
    texts: List[str] = []
    seen: set[str] = set()
    for idx in range(buttons.count()):
        btn = buttons.nth(idx)
        try:
            if not btn.is_visible():
                continue
            text = (btn.inner_text() or "").strip()
            if not text or text in seen:
                continue
            seen.add(text)
            texts.append(text)
        except Exception:
            continue
    return texts


def pick_update_fields(fields: Sequence[FieldMeta], *, limit: int = 3) -> List[FieldMeta]:
    writable = [field for field in fields if not field.disabled and field.label]
    required = [field for field in writable if field.required]
    optional = [field for field in writable if not field.required]

    ordered = required + optional
    selected: List[FieldMeta] = []
    for field in ordered:
        label = field.label or ""
        lowered = label.lower()
        if any(pattern in lowered for pattern in UNSAFE_UPDATE_PATTERNS):
            continue
        if field.control_type == ControlType.UPLOAD:
            continue
        selected.append(field)
        if len(selected) >= limit:
            break

    if not selected:
        for field in ordered:
            if field.control_type == ControlType.UPLOAD:
                continue
            selected.append(field)
            if len(selected) >= limit:
                break

    return selected
