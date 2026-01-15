"""
输入预校验（造数前）。

职责边界：
- 仅用于造数前的输入校验
- 不作为 UI 断言，不抛 UI 相关异常
- 支持读取 DEFAULTS.VALIDATION_RULES 作为默认规则源（声明在 config）
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple, Optional

from config.data_config import DEFAULTS


def _is_empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    return False


def _as_list(x: Any) -> List[Any]:
    if x is None:
        return []
    if isinstance(x, list):
        return x
    return [x]


def _is_required(rules: Any) -> bool:
    if rules is None:
        return False
    if isinstance(rules, str):
        return rules == "required"
    if isinstance(rules, (list, tuple, set)):
        return "required" in rules
    if isinstance(rules, dict):
        if rules.get("required") is True:
            return True
        # 允许 {"type":"required"} 或 {"rules":["required", ...]}
        if rules.get("type") == "required":
            return True
        if "required" in _as_list(rules.get("rules")):
            return True
    return False


def _get_default_rule(name: str) -> Dict[str, Any]:
    rules = DEFAULTS.VALIDATION_RULES or {}
    return dict(rules.get(name) or {})


def _apply_rule(field: str, value: Any, rule: Dict[str, Any], errors: Dict[str, List[str]]) -> None:
    # required
    if rule.get("required") is True:
        if _is_empty(value):
            msg = rule.get("message") or _get_default_rule("required").get("message") or "该字段为必填项"
            errors.setdefault(field, []).append(msg)
        return

    # pattern
    pattern = rule.get("pattern")
    if pattern and isinstance(value, str) and value.strip():
        try:
            if re.match(pattern, value) is None:
                msg = rule.get("message") or "格式不正确"
                errors.setdefault(field, []).append(msg)
        except re.error:
            errors.setdefault(field, []).append("校验规则pattern非法")

    # number range
    if isinstance(value, (int, float)):
        mn = rule.get("min")
        mx = rule.get("max")
        if mn is not None and value < mn:
            msg = (rule.get("message") or _get_default_rule("number").get("message") or "数值不在范围内").format(
                min=mn, max=mx
            )
            errors.setdefault(field, []).append(msg)
        if mx is not None and value > mx:
            msg = (rule.get("message") or _get_default_rule("number").get("message") or "数值不在范围内").format(
                min=mn, max=mx
            )
            errors.setdefault(field, []).append(msg)

    # string length
    if isinstance(value, str):
        s = value.strip()
        if s:
            min_len = rule.get("min_length")
            max_len = rule.get("max_length")
            if min_len is not None and len(s) < int(min_len):
                msg = (rule.get("message") or _get_default_rule("string_length").get("message") or "长度不在范围内").format(
                    min_length=min_len, max_length=max_len
                )
                errors.setdefault(field, []).append(msg)
            if max_len is not None and len(s) > int(max_len):
                msg = (rule.get("message") or _get_default_rule("string_length").get("message") or "长度不在范围内").format(
                    min_length=min_len, max_length=max_len
                )
                errors.setdefault(field, []).append(msg)


def normalize_schema(validation_schema: Dict[str, Any]) -> Dict[str, List[Dict[str, Any]]]:
    """
    规范化 schema 为：{field: [rule_dict, ...]}
    支持输入：
      - "required"
      - ["required", "email"]
      - {"required": True}
      - {"rules": ["required", "phone"]}
      - {"pattern": "...", "message": "..."}
    """
    out: Dict[str, List[Dict[str, Any]]] = {}
    for field, rules in (validation_schema or {}).items():
        field_rules: List[Dict[str, Any]] = []

        if rules is None:
            out[field] = field_rules
            continue

        # str
        if isinstance(rules, str):
            if rules == "required":
                field_rules.append({"required": True})
            else:
                # treat as named default rule
                base = _get_default_rule(rules)
                if base:
                    field_rules.append(base)
            out[field] = field_rules
            continue

        # list/tuple
        if isinstance(rules, (list, tuple, set)):
            for r in rules:
                if isinstance(r, str):
                    if r == "required":
                        field_rules.append({"required": True})
                    else:
                        base = _get_default_rule(r)
                        if base:
                            field_rules.append(base)
                elif isinstance(r, dict):
                    field_rules.append(dict(r))
            out[field] = field_rules
            continue

        # dict
        if isinstance(rules, dict):
            if "rules" in rules and isinstance(rules["rules"], (list, tuple, set)):
                for r in rules["rules"]:
                    if isinstance(r, str):
                        if r == "required":
                            field_rules.append({"required": True})
                        else:
                            base = _get_default_rule(r)
                            if base:
                                field_rules.append(base)
                    elif isinstance(r, dict):
                        field_rules.append(dict(r))
            else:
                # 单条规则 dict
                field_rules.append(dict(rules))

            out[field] = field_rules
            continue

        out[field] = field_rules

    return out


def validate_dict(data: Dict[str, Any], validation_schema: Dict[str, Any]) -> Tuple[bool, Dict[str, List[str]]]:
    errors: Dict[str, List[str]] = {}

    if not isinstance(data, dict):
        return False, {"__all__": ["输入必须为字典"]}

    schema = normalize_schema(validation_schema)

    # required 优先兜底（兼容旧 schema）
    for field_name, rules in (validation_schema or {}).items():
        if _is_required(rules) and _is_empty(data.get(field_name)):
            msg = _get_default_rule("required").get("message") or "该字段为必填项"
            errors.setdefault(field_name, []).append(msg)

    # apply normalized rules
    for field, rules in schema.items():
        value = data.get(field)
        for rule in rules:
            # named rules allow quick mapping: {"type":"email"} or {"name":"email"}
            named = rule.get("type") or rule.get("name")
            if isinstance(named, str) and named:
                base = _get_default_rule(named)
                merged = dict(base)
                merged.update(rule)
                rule = merged
            _apply_rule(field, value, rule, errors)

    return (len(errors) == 0), errors


def validate_form_data(form_data: Dict[str, Any], form_config: Dict[str, Any]) -> Tuple[bool, Dict[str, List[str]]]:
    """
    根据表单配置构造简化验证模式并进行预校验。
    """
    validation_schema: Dict[str, Any] = {}
    for field_name, field_config in (form_config or {}).items():
        if isinstance(field_config, dict):
            if "validation" in field_config:
                validation_schema[field_name] = field_config["validation"]
            elif "rules" in field_config:
                validation_schema[field_name] = field_config["rules"]
            elif field_config.get("required"):
                validation_schema[field_name] = {"required": True}

    return validate_dict(form_data, validation_schema)
