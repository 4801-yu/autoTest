from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import os
import random
import time
from typing import Any, Callable, Dict, Iterable, List, Mapping, Sequence

from config.data_config import data_config


@dataclass
class DataFactory:
    """
    UI 自动化造数入口。

    - 不包含任何 UI/Page/Locator 概念
    - 字段语义驱动，支持可扩展的策略表
    """

    field_strategies: Dict[str, Callable[[str], Any]] = field(default_factory=dict)
    date_strategies: Dict[str, Callable[[], Any]] = field(default_factory=dict)
    number_strategies: Dict[str, Callable[[], Any]] = field(default_factory=dict)
    enum_strategies: Dict[str, Sequence[str]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """初始化默认策略表。"""
        if not self.field_strategies:
            self.field_strategies = {
                "编码": self._build_code,
                "单号": self._build_order_no,
                "名称": self._build_name,
                "备注": self._build_remark,
            }
        if not self.date_strategies:
            self.date_strategies = {
                "日期": data_config.generate_date,
                "时间": data_config.generate_datetime,
            }
        if not self.number_strategies:
            self.number_strategies = {
                "数量": data_config.generate_random_number,
                "金额": data_config.generate_random_float,
                "价格": data_config.generate_random_float,
                "数": data_config.generate_random_number,
            }
        if not self.enum_strategies:
            self.enum_strategies = {
                "状态": ["启用", "停用"],
                "类型": ["默认", "其他"],
            }

    def _suffix(self) -> str:
        """生成高并发安全的唯一后缀。"""
        stamp = datetime.now().strftime("%H%M%S%f")
        pid = os.getpid() % 10000
        rand = data_config.generate_random_string(4)
        return f"{stamp}{pid:04d}{rand}{time.time_ns() % 1000:03d}"

    @staticmethod
    def _normalize_field(field: str) -> str:
        """统一字段名格式，去除星号与全角空格。"""
        if not field:
            return ""
        return (
            field.replace("*", "")
            .replace("＊", "")
            .replace("\u3000", " ")
            .strip()
        )

    def _normalize_overrides(self, overrides: Mapping[str, Any]) -> Dict[str, Any]:
        """规范化 overrides 的字段名。"""
        normalized: Dict[str, Any] = {}
        for key, value in overrides.items():
            normalized_key = self._normalize_field(str(key))
            if normalized_key:
                normalized[normalized_key] = value
        return normalized

    def _build_code(self, field: str) -> str:
        """生成编码字段内容。"""
        return f"CODE_{data_config.generate_random_string(6)}_{self._suffix()}"

    def _build_order_no(self, field: str) -> str:
        """生成单号字段内容。"""
        return f"NO_{datetime.now().strftime('%Y%m%d')}_{self._suffix()}"

    def _build_name(self, field: str) -> str:
        """生成名称字段内容。"""
        return f"自动化_{data_config.generate_random_string(4)}_{self._suffix()}"

    def _build_remark(self, field: str) -> str:
        """生成备注字段内容。"""
        return f"备注_{data_config.generate_random_string(6)}_{self._suffix()}"

    def _pick_enum(self, field: str) -> Any:
        """按字段关键字选择枚举值。"""
        for key, values in self.enum_strategies.items():
            if key in field and values:
                return random.choice(list(values))
        return None

    def _pick_value(self, field: str) -> Any:
        """按策略表为字段选择生成规则。"""
        for key, builder in self.field_strategies.items():
            if key in field:
                return builder(field)
        for key, builder in self.date_strategies.items():
            if key in field:
                return builder()
        for key, builder in self.number_strategies.items():
            if key in field:
                return builder()
        enum_value = self._pick_enum(field)
        if enum_value is not None:
            return enum_value
        return f"测试_{data_config.generate_random_string(6)}_{self._suffix()}"

    def build_data(self, fields: Iterable[str], overrides: Dict[str, Any] | None = None) -> Dict[str, Any]:
        """生成新增表单数据，可通过 overrides 覆盖字段。"""
        data: Dict[str, Any] = {}
        normalized_overrides = self._normalize_overrides(overrides or {})

        for field in fields:
            clean_field = self._normalize_field(field)
            if not clean_field:
                continue

            data[clean_field] = self._pick_value(clean_field)

        for k, v in normalized_overrides.items():
            if v is not None:
                data[k] = v

        return data

    def build_update_data(self, fields: Iterable[str], base_values: Dict[str, Any]) -> Dict[str, Any]:
        """生成更新表单数据，基于原值添加更新后缀。"""
        data: Dict[str, Any] = {}
        suffix = self._suffix()
        normalized_base = self._normalize_overrides(base_values or {})
        for field in fields:
            clean_field = self._normalize_field(field)
            if not clean_field:
                continue
            base = normalized_base.get(clean_field)
            if isinstance(base, str) and base:
                data[clean_field] = f"{base}_更新_{suffix}"
            else:
                data[clean_field] = f"更新_{data_config.generate_random_string(4)}_{suffix}"
        return data

    def pick_criteria(self, filled: Dict[str, Any]) -> Dict[str, str]:
        """从已填数据中挑选查询/定位的关键字段。"""
        keys = list(filled.keys())
        preferred = [k for k in keys if any(x in k for x in ["编码", "单号", "名称"])]
        use = preferred[:2] if preferred else keys[:1]
        criteria: Dict[str, str] = {}
        for k in use:
            v = filled.get(k)
            if v is None:
                continue
            criteria[k] = str(v)
        return criteria
