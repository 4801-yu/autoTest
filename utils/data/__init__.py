"""
数据工具模块 - 提供数据生成与校验能力
"""
from .data_generator import (
    DataGenerator,
    data_generator,
    generate_user_data,
    generate_product_data,
    generate_order_data,
    generate_random_data,
    generate_batch_data,
    mask_sensitive_data,
)
from .data_validator import (
    Validator,
    validator,
    validate,
    validate_dict,
    validate_form_data,
    add_custom_rule,
    get_validation_summary,
)

__all__ = [
    "DataGenerator",
    "data_generator",
    "generate_user_data",
    "generate_product_data",
    "generate_order_data",
    "generate_random_data",
    "generate_batch_data",
    "mask_sensitive_data",
    "Validator",
    "validator",
    "validate",
    "validate_dict",
    "validate_form_data",
    "add_custom_rule",
    "get_validation_summary",
]
