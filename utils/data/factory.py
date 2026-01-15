from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from config.data_config import DEFAULTS
from utils.data.primitives import RandomContext, _DEFAULT_CTX
from utils.logger import get_logger

logger = get_logger("DataFactory")


@dataclass
class DataFactory:
    """
    字段语义造数（工程级最终入口之一）。

    设计原则：
    - 不从 config 调用任何生成函数（config 只提供配置声明）
    - 统一依赖 primitives（原子能力）
    - 对字段名做“语义识别”而非硬编码页面字段
    """

    ctx: RandomContext = _DEFAULT_CTX

    # 可插拔策略（默认策略可覆盖/可扩展）
    field_strategies: List[Tuple[Sequence[str], Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.field_strategies:
            self.field_strategies = self._default_strategies()

    # ---------------------------
    # public
    # ---------------------------
    def build_data(self, fields: Iterable[str], overrides: Dict[str, Any]) -> Dict[str, Any]:
        data: Dict[str, Any] = {}
        suffix = self.ctx.unique_suffix(10)

        for raw in fields:
            name = self._normalize_field(raw)
            if not name:
                continue
            if name in overrides and overrides[name] is not None:
                data[name] = overrides[name]
                continue
            data[name] = self._generate_for_field(name, suffix)

        # 额外覆盖（允许 overrides 包含 fields 未列出的键）
        for k, v in (overrides or {}).items():
            if v is not None:
                data[self._normalize_field(k) or k] = v
        return data

    def build_update_data(self, fields: Iterable[str], base_values: Dict[str, Any]) -> Dict[str, Any]:
        """
        更新数据策略：优先在原值后追加“_更新_{suffix}”，否则生成一个更新占位值。
        """
        data: Dict[str, Any] = {}
        suffix = self.ctx.unique_suffix(8)
        for raw in fields:
            name = self._normalize_field(raw)
            if not name:
                continue
            base = (base_values or {}).get(name)
            if isinstance(base, str) and base.strip():
                data[name] = f"{base}_更新_{suffix}"
            else:
                data[name] = f"更新_{self.ctx.random_string(4)}_{suffix}"
        return data

    def pick_criteria(self, filled: Dict[str, Any]) -> Dict[str, str]:
        """
        从已填写数据中挑选查询条件：优先 编码/单号/名称，其次取前 1~2 个字段。
        """
        if not filled:
            return {}
        keys = list(filled.keys())
        preferred = [k for k in keys if any(x in k for x in ("编码", "单号", "名称"))]
        use = preferred[:2] if preferred else keys[:1]

        criteria: Dict[str, str] = {}
        for k in use:
            v = filled.get(k)
            if v is None:
                continue
            criteria[k] = str(v)
        return criteria

    def register_field_strategy(self, keywords: Sequence[str], builder) -> None:
        """
        运行时注册策略（扩展点），避免频繁改源码。
        builder: (field_name:str, suffix:str, factory:DataFactory)->Any
        """
        if not keywords:
            return
        self.field_strategies.insert(0, (tuple(keywords), builder))

    # ---------------------------
    # internal
    # ---------------------------
    @staticmethod
    def _normalize_field(field: str) -> str:
        if not field:
            return ""
        return str(field).replace("*", "").strip()

    def _generate_for_field(self, field_name: str, suffix: str) -> Any:
        for keywords, builder in self.field_strategies:
            if any(k in field_name for k in keywords):
                try:
                    return builder(field_name, suffix, self)
                except Exception as exc:
                    logger.warning(f"字段策略生成失败: field={field_name}, err={exc}")
                    break
        # fallback
        return f"测试_{self.ctx.random_string(6)}_{suffix}"

    def _default_strategies(self) -> List[Tuple[Sequence[str], Any]]:
        base = DEFAULTS.BASE
        date_fmt = base["date_format"]
        dt_fmt = base["datetime_format"]

        def code_builder(field: str, suffix: str, f: "DataFactory") -> str:
            prefix = base.get("prefix_code", "CODE")
            return f"{prefix}_{f.ctx.random_string(6)}_{suffix}"

        def no_builder(field: str, suffix: str, f: "DataFactory") -> str:
            prefix = base.get("prefix_no", "NO")
            ymd = datetime.now().strftime("%Y%m%d")
            return f"{prefix}_{ymd}_{suffix}"

        def name_builder(field: str, suffix: str, f: "DataFactory") -> str:
            prefix = base.get("prefix_name", "自动化")
            return f"{prefix}_{f.ctx.random_string(4)}_{suffix}"

        def remark_builder(field: str, suffix: str, f: "DataFactory") -> str:
            prefix = base.get("prefix_remark", "备注")
            return f"{prefix}_{f.ctx.random_string(6)}_{suffix}"

        def date_builder(field: str, suffix: str, f: "DataFactory") -> str:
            # 语义为日期：默认当天
            return f.ctx.date_str(date_fmt, 0)

        def datetime_builder(field: str, suffix: str, f: "DataFactory") -> str:
            return f.ctx.datetime_str(dt_fmt, 0)

        def amount_builder(field: str, suffix: str, f: "DataFactory") -> float:
            rules = DEFAULTS.FIELD_RULES.get("amount", {})
            return f.ctx.random_float(rules.get("min", 0.01), rules.get("max", 10000.0), rules.get("decimals", 2))

        return [
            (("编码", "编号", "代码"), code_builder),
            (("单号", "单据号", "流水号"), no_builder),
            (("名称", "标题", "项目名"), name_builder),
            (("备注", "说明", "描述"), remark_builder),
            (("金额", "价格", "成本", "单价", "总价"), amount_builder),
            (("日期时间", "时间"), datetime_builder),
            (("日期",), date_builder),
        ]
