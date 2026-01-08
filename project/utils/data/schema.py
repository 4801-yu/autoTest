"""CaseSpec 数据结构骨架。"""

from dataclasses import dataclass
from typing import Dict, Any, List, Optional


@dataclass
class CaseSpec:
    """CaseSpec 数据结构。"""

    name: str
    menu_path: List[str]
    query_path: Optional[str] = None
    payload: Optional[Dict[str, Any]] = None
