from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Mapping, Optional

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
