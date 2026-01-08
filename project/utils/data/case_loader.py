"""CaseSpec 加载器骨架。"""

from typing import List, Dict, Any

from utils.data.case_loader import load_cases, load_case_file

__all__ = [
    "load_cases",
    "load_case_file",
]


def load_case_specs(category: str) -> List[Dict[str, Any]]:
    """加载指定分类的 CaseSpec。"""
    # TODO: 等待 DOM 接入后实现 CaseSpec 加载
    return load_cases(category)
