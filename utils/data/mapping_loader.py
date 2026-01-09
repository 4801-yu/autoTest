from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import yaml

from config.settings import settings
from utils.data.unique_scanner import UniqueScanner
from utils.logger import get_logger

logger = get_logger("MappingLoader")

_CACHE_KEYS: Dict[str, Any] = {}
_CACHE_RULES: Dict[str, Any] = {}


def _read_yaml(path: Path) -> Dict[str, Any]:
    try:
        if not path.exists():
            return {}
        with path.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        return data or {}
    except Exception as exc:
        logger.error(f"读取 YAML 失败: {path}, err={exc}")
        return {}


def load_unique_keys() -> Dict[str, Any]:
    global _CACHE_KEYS
    if _CACHE_KEYS:
        return _CACHE_KEYS

    path = settings.RESOURCES_DIR / "pages" / "mappings" / "unique_keys.yaml"
    if not path.exists() or path.read_text(encoding="utf-8").strip().startswith("# TODO"):
        UniqueScanner().generate_unique_keys(path)

    _CACHE_KEYS = _read_yaml(path)
    return _CACHE_KEYS


def load_unique_rules() -> Dict[str, Any]:
    global _CACHE_RULES
    if _CACHE_RULES:
        return _CACHE_RULES

    path = settings.RESOURCES_DIR / "pages" / "mappings" / "unique_rules.yaml"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        sample = {
            "pages": [
                {
                    "page": "/customer/list",
                    "unique": [
                        {"fields": ["客户名称", "所属组织"], "mode": "normalize"},
                    ],
                }
            ]
        }
        try:
            path.write_text(yaml.safe_dump(sample, allow_unicode=True, sort_keys=False), encoding="utf-8")
        except Exception as exc:
            logger.error(f"写入 unique_rules 失败: {exc}")

    _CACHE_RULES = _read_yaml(path)
    return _CACHE_RULES


def get_unique_fields_for_page(page_key: str) -> List[str]:
    if not page_key:
        return ["编码*", "单号*", "名称*"]

    rules = load_unique_rules()
    for entry in rules.get("pages", []):
        if entry.get("page") == page_key:
            uniques = entry.get("unique") or []
            if uniques:
                return uniques[0].get("fields") or []

    keys = load_unique_keys()
    for entry in keys.get("pages", []):
        if entry.get("page") == page_key:
            if entry.get("default", False):
                return entry.get("inferred_fields") or []
            return entry.get("inferred_fields") or []

    return ["编码*", "单号*", "名称*"]
