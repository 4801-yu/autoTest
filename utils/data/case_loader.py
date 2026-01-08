from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Union

import yaml

from utils.logger import get_logger
from utils.paths import BASE_DIR  # 建议用常量，避免 project_root 函数名不一致

logger = get_logger("CaseLoader")


def _normalize_path(path: Union[str, Path]) -> Path:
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
    try:
        with p.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        return _coerce_cases(data, p)
    except Exception as e:
        logger.error(f"读取 YAML 失败: {p}, err={e}")
        return []


def load_cases(path: Union[str, Path]) -> List[Dict[str, Any]]:
    p = _normalize_path(path)

    if not p.exists():
        logger.warning(f"Case 路径不存在，跳过: {p}")
        return []

    # 文件：加载单文件
    if p.is_file():
        return _load_yaml_file(p)

    # 目录：递归扫描 yaml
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
