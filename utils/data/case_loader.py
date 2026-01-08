"""CaseSpec YAML 加载器骨架。"""

from pathlib import Path
from typing import List, Dict, Any


def load_case_file(file_path: Path) -> List[Dict[str, Any]]:
    """加载单个 YAML CaseSpec 文件。"""
    # TODO: 等待 DOM 接入后实现 YAML 读取
    return []


def load_cases(category: str) -> List[Dict[str, Any]]:
    """加载指定分类下的所有 CaseSpec。"""
    # TODO: 等待 DOM 接入后实现按目录加载
    return []
