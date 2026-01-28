from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, Mapping, Optional
import re

from config.data_config import DEFAULTS
from utils.data.primitives import RandomContext, _DEFAULT_CTX, render_template


@dataclass
class TemplateGenerator:
    """
    模板生成器（不做字段语义解析，不替代 DataFactory）。

    - 只负责渲染 DEFAULTS.TEMPLATES 中的字符串模板
    - 造数原子能力来自 primitives
    """

    ctx: RandomContext = _DEFAULT_CTX

    def render(self, template: Mapping[str, Any]) -> Dict[str, Any]:
        base = DEFAULTS.BASE
        date_fmt = base["date_format"]
        dt_fmt = base["datetime_format"]

        out: Dict[str, Any] = {}
        for k, v in template.items():
            out[k] = render_template(v, self.ctx, date_fmt=date_fmt, datetime_fmt=dt_fmt)
        return out

    def generate(self, name: str, overrides: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        tpl = (DEFAULTS.TEMPLATES or {}).get(name)
        if not isinstance(tpl, dict):
            raise KeyError(f"未找到模板: {name}")
        data = self.render(tpl)
        if overrides:
            for k, v in overrides.items():
                if v is not None:
                    data[k] = v
        return data


def mutate_value(field_type: str, old_value: Any) -> Any:
    """
    按字段类型生成必然变化的新值（用于 Update）。

    Rules:
        - text: old + "-U"
        - number: +1
        - date: +1 day
        - select: "__AUTO_NEXT__"
        - switch/checkbox: 取反
    """
    field_type = (field_type or "").lower()
    text = "" if old_value is None else str(old_value)

    if field_type in {"text", "input", "textarea"}:
        base = text.strip() or "upd"
        return f"{base}-U"

    if field_type in {"number", "numeric"}:
        try:
            value = float(text)
            new_value = value + 1
            return int(new_value) if new_value.is_integer() else new_value
        except Exception:
            return 1

    if field_type in {"date", "datetime", "time"}:
        m = re.search(r"(\\d{4})-(\\d{1,2})-(\\d{1,2})", text)
        if m:
            try:
                dt = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                return (dt + timedelta(days=1)).strftime("%Y-%m-%d")
            except Exception:
                pass
        return (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

    if field_type in {"select", "radio", "cascader", "tree", "remote"}:
        return "__AUTO_NEXT__"

    if field_type in {"switch", "checkbox"}:
        val = text.lower()
        if val in {"true", "1", "是", "启用", "开", "on"}:
            return False
        if val in {"false", "0", "否", "停用", "关", "off"}:
            return True
        return not bool(val)

    return f"{text or 'upd'}-U"
