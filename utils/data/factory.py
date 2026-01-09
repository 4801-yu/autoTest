from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, Iterable, List

from config.data_config import data_config


@dataclass
class DataFactory:
    """
    生成本轮唯一数据（编码/单号/名称/备注/日期等字段感知）。
    """

    def _suffix(self) -> str:
        return datetime.now().strftime("%H%M%S%f")[-10:]

    def build_data(self, fields: Iterable[str], overrides: Dict[str, Any]) -> Dict[str, Any]:
        data: Dict[str, Any] = {}
        suffix = self._suffix()

        for field in fields:
            clean_field = field.replace("*", "").strip()
            if not clean_field:
                continue

            if "编码" in clean_field:
                data[clean_field] = f"CODE_{data_config.generate_random_string(6)}_{suffix}"
            elif "单号" in clean_field:
                data[clean_field] = f"NO_{datetime.now().strftime('%Y%m%d')}_{suffix}"
            elif "名称" in clean_field:
                data[clean_field] = f"自动化_{data_config.generate_random_string(4)}_{suffix}"
            elif "备注" in clean_field:
                data[clean_field] = f"备注_{data_config.generate_random_string(6)}_{suffix}"
            elif "日期" in clean_field:
                data[clean_field] = data_config.generate_date()
            else:
                data[clean_field] = f"测试_{data_config.generate_random_string(6)}_{suffix}"

        for k, v in overrides.items():
            if v is not None:
                data[k] = v

        return data

    def build_update_data(self, fields: Iterable[str], base_values: Dict[str, Any]) -> Dict[str, Any]:
        data: Dict[str, Any] = {}
        suffix = self._suffix()
        for field in fields:
            clean_field = field.replace("*", "").strip()
            if not clean_field:
                continue
            base = base_values.get(clean_field)
            if isinstance(base, str) and base:
                data[clean_field] = f"{base}_更新_{suffix}"
            else:
                data[clean_field] = f"更新_{data_config.generate_random_string(4)}_{suffix}"
        return data

    def pick_criteria(self, filled: Dict[str, Any]) -> Dict[str, str]:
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
