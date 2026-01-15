"""
通用随机样本生成器（仅用于调试/示例）。

职责边界：
- 不做字段语义解析
- 不与 DataFactory 的业务造数逻辑重叠
- 仅提供轻量随机样本工具
"""

from __future__ import annotations

import random
import string
from datetime import datetime, timedelta
from typing import Any, Dict, Iterable

from config.data_config import data_config


class DataGenerator:
    """通用随机样本生成器（可选使用，不替代 DataFactory）。"""

    def random_string(self, length: int | None = None) -> str:
        """生成随机字符串。"""
        length = length or data_config.BASE["default_string_length"]
        chars = string.ascii_letters + string.digits
        return "".join(random.choice(chars) for _ in range(length))

    def random_int(self, min_val: int | None = None, max_val: int | None = None) -> int:
        """生成随机整数。"""
        return data_config.generate_random_number(min_val, max_val)

    def random_float(self, min_val: float = 0.01, max_val: float = 1000.0, decimals: int | None = None) -> float:
        """生成随机浮点数。"""
        return data_config.generate_random_float(min_val, max_val, decimals)

    def random_date(self, days_offset: int = 0) -> str:
        """生成随机日期字符串。"""
        return data_config.generate_date(days_offset)

    def random_datetime(self, days_offset: int = 0) -> str:
        """生成随机日期时间字符串。"""
        return data_config.generate_datetime(days_offset)

    def sample(self, fields: Iterable[str]) -> Dict[str, Any]:
        """为字段列表生成纯随机样本（不做语义识别）。"""
        return {field: self.random_string() for field in fields}

    def sample_with_timestamp(self, prefix: str = "sample") -> Dict[str, Any]:
        """生成带时间戳的样本，用于调试。"""
        return {
            "name": f"{prefix}_{self.random_string(4)}",
            "created_at": datetime.now().strftime(data_config.BASE["datetime_format"]),
            "expire_at": (datetime.now() + timedelta(days=1)).strftime(data_config.BASE["datetime_format"]),
        }


data_generator = DataGenerator()
