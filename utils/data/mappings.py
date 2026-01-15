from __future__ import annotations

"""
唯一键映射解析。

职责边界：
- 仅负责解析 unique_keys.yaml / unique_rules.yaml
- 不负责生成或缓存
"""

from pathlib import Path
from typing import Any, Dict

import yaml

from utils.logger import get_logger

logger = get_logger("Mappings")


def _read_yaml(path: Path) -> Dict[str, Any]:
    """读取 YAML 文件并返回字典结构。"""
    try:
        if not path.exists():
            return {}
        with path.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        return data or {}
    except Exception as exc:
        logger.error(f"读取 YAML 失败: {path}, err={exc}")
        return {}


def read_unique_keys(path: Path) -> Dict[str, Any]:
    """读取 unique_keys.yaml 原始内容。"""
    return _read_yaml(path)


def read_unique_rules(path: Path) -> Dict[str, Any]:
    """读取 unique_rules.yaml 原始内容。"""
    return _read_yaml(path)
