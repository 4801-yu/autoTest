"""
测试数据配置（只承载配置，不承载造数逻辑）

边界约束：
- 仅存放少量通用常量 + 数据模板/规则声明
- 不包含随机/时间/faker/uuid 等造数逻辑
- utils/data 是唯一造数入口（DataFactory/primitives/validator）
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass(frozen=True)
class DataDefaults:
    # 少量通用常量（工程上建议保持稳定、可全局复用）
    BASE: Dict[str, Any] = field(
        default_factory=lambda: {
            "default_string_length": 8,
            "default_number_min": 1,
            "default_number_max": 1000,
            "default_float_decimals": 2,
            "date_format": "%Y-%m-%d",
            "datetime_format": "%Y-%m-%d %H:%M:%S",
            # 统一默认唯一字段（由 DataRegistry 读取；单一来源）
            "default_unique_fields": ["编码*", "单号*", "名称*"],
            # 通用前缀（可按需扩展，但不要放造数逻辑）
            "prefix_code": "CODE",
            "prefix_no": "NO",
            "prefix_name": "自动化",
            "prefix_remark": "备注",
        }
    )

    # 字段规则参数（仅参数，不生成）
    FIELD_RULES: Dict[str, Any] = field(
        default_factory=lambda: {
            "email": {
                "domains": ["test.com", "example.com", "demo.com"],
                "prefix_length": 6,
            },
            "phone": {
                "prefix": "1",
                "middle_range": [300, 999],
                "suffix_length": 8,
            },
            "name": {
                "prefixes": ["测试", "Demo", "Example"],
                "suffix_length": 4,
            },
            "code": {
                "prefix_length": 2,
                "separator": "_",
                "suffix_length": 6,
            },
            "amount": {
                "min": 0.01,
                "max": 10000.00,
                "decimals": 2,
            },
            "date": {
                "days_offset_min": -365,
                "days_offset_max": 365,
            },
            "address": {
                "prefixes": ["测试地址", "示例地址"],
                "suffix_length": 4,
            },
        }
    )

    # 数据模板（可包含占位符语法，渲染逻辑在 utils/data/generator.py）
    TEMPLATES: Dict[str, Dict[str, str]] = field(
        default_factory=lambda: {
            "user": {
                "username": "test_user_{random_string(6)}",
                "password": "Test@123456",
                "email": "{random_string(6)}@test.com",
                "phone": "1{random_int(300,999)}{random_int(10000000,99999999)}",
                "real_name": "测试用户_{random_string(4)}",
            },
            "product": {
                "code": "PD_{random_string(8)}",
                "name": "测试产品_{random_string(6)}",
                "price": "{random_float(1,1000,2)}",
                "quantity": "{random_int(1,100)}",
                "description": "自动化测试产品描述_{random_string(10)}",
            },
            "order": {
                "order_no": "ORD_{datetime:%Y%m%d%H%M%S}_{random_int(1000,9999)}",
                "customer_name": "测试客户_{random_string(4)}",
                "amount": "{random_float(100,10000,2)}",
                "order_date": "{date:%Y-%m-%d}",
                "remark": "自动化测试订单_{random_string(8)}",
            },
        }
    )

    # 校验规则声明（执行逻辑在 utils/data/validator.py）
    VALIDATION_RULES: Dict[str, Dict[str, Any]] = field(
        default_factory=lambda: {
            "email": {
                "pattern": r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$",
                "message": "邮箱格式不正确",
            },
            "phone": {
                "pattern": r"^1[3-9]\d{9}$",
                "message": "手机号格式不正确",
            },
            "required": {
                "message": "该字段为必填项",
            },
            "number": {
                "min": 0,
                "max": 999999,
                "message": "数值必须在 {min} 和 {max} 之间",
            },
            "string_length": {
                "min_length": 1,
                "max_length": 255,
                "message": "长度必须在 {min_length} 和 {max_length} 之间",
            },
        }
    )


# 推荐对外导出：DEFAULTS（语义明确：仅配置）
DEFAULTS = DataDefaults()

# 兼容别名（历史代码可能 import data_config）
data_config = DEFAULTS

__all__ = ["DEFAULTS", "data_config", "DataDefaults"]
