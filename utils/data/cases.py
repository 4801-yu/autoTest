from __future__ import annotations

"""
CaseLoader：加载 YAML 用例并规范化结构。

职责边界：
- 仅处理用例 YAML 的加载与格式规范化
- 不参与页面操作或数据生成
"""

from pathlib import Path
from typing import Any, Dict, List, Union

import yaml

from utils.logger import get_logger
from utils.paths import BASE_DIR

logger = get_logger("CaseLoader")


def _normalize_path(path: Union[str, Path]) -> Path:
    """将路径规范化为绝对路径。"""
    p = Path(path)

    if p.is_absolute():
        return p

    if p.exists():
        return p.resolve()

    return (BASE_DIR / p).resolve()


def _coerce_cases(data: Any, origin: Path) -> List[Dict[str, Any]]:
    """
    标准化为 List[Dict]，过滤非 dict，并补齐 id/name，确保 pytest ids 不会炸且可定位。
    """
    if data is None:
        return []

    if isinstance(data, list):
        raw = data
    elif isinstance(data, dict) and isinstance(data.get("cases"), list):
        raw = data["cases"]
    else:
        logger.error(f"不支持的 CaseSpec YAML 结构：{origin}")
        return []

    cases: List[Dict[str, Any]] = []
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            continue

        if not item.get("id"):
            item["id"] = f"{origin.stem}_{i}"
        if not item.get("name"):
            item["name"] = item["id"]

        cases.append(item)

    return cases


def _load_yaml_file(p: Path) -> List[Dict[str, Any]]:
    """读取单个 YAML 文件并规范化用例结构。"""
    try:
        with p.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        return _coerce_cases(data, p)
    except Exception as e:
        logger.error(f"读取 YAML 失败: {p}, err={e}")
        return []


def load_cases(path: Union[str, Path]) -> List[Dict[str, Any]]:
    """从文件或目录加载 YAML 用例列表。"""
    p = _normalize_path(path)

    if not p.exists():
        logger.warning(f"Case 路径不存在，跳过: {p}")
        return []

    if p.is_file():
        return _load_yaml_file(p)

    if p.is_dir():
        cases: List[Dict[str, Any]] = []
        try:
            for f in sorted(p.rglob("*.yaml")):
                if f.is_file():
                    cases.extend(_load_yaml_file(f))
        except PermissionError as e:
            logger.error(f"无权限访问用例目录: {p}, err={e}")
            return []
        return cases

    logger.error(f"非法 Case 路径类型: {p}")
    return []
