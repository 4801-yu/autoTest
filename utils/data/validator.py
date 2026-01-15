"""
输入预校验（造数前）。

职责边界：
- 仅用于造数前的输入校验
- 不作为 UI 断言，不抛 UI 相关异常
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple


def _is_empty(value: Any) -> bool:
    """判断值是否为空（None 或空字符串）。"""
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    return False


def _is_required(rules: Any) -> bool:
    """判断规则中是否包含 required。"""
    if rules is None:
        return False
    if isinstance(rules, str):
        return rules == "required"
    if isinstance(rules, (list, tuple, set)):
        return "required" in rules
    if isinstance(rules, dict):
        return bool(rules.get("required")) or "required" in rules
    return False


def validate_dict(data: Dict[str, Any], validation_schema: Dict[str, Any]) -> Tuple[bool, Dict[str, List[str]]]:
    """
    预校验字典数据。

    Returns:
        (是否全部有效, 错误字典 {字段名: [错误消息]})
    """
    errors: Dict[str, List[str]] = {}
    all_valid = True

    if not isinstance(data, dict):
        return False, {"__all__": ["输入必须为字典"]}

    for field_name, rules in validation_schema.items():
        if _is_required(rules) and _is_empty(data.get(field_name)):
            all_valid = False
            errors.setdefault(field_name, []).append("该字段为必填项")

    return all_valid, errors


def validate_form_data(form_data: Dict[str, Any], form_config: Dict[str, Any]) -> Tuple[bool, Dict[str, List[str]]]:
    """
    根据表单配置构造简化验证模式并进行预校验。
    """
    validation_schema: Dict[str, Any] = {}
    for field_name, field_config in form_config.items():
        if isinstance(field_config, dict):
            if "validation" in field_config:
                validation_schema[field_name] = field_config["validation"]
            elif "rules" in field_config:
                validation_schema[field_name] = field_config["rules"]
            elif field_config.get("required"):
                validation_schema[field_name] = {"required": True}

    return validate_dict(form_data, validation_schema)
