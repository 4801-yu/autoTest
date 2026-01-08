"""CaseSpec 数据结构骨架。"""

from dataclasses import dataclass
from typing import Any, Dict, Tuple, Optional


@dataclass
class CaseSpec:
    """用例结构定义。"""

    name: str
    menu_path: Tuple[str, ...]
    query_path: Optional[str] = None
    data: Dict[str, Any] | None = None
