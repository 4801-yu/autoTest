"""数据加载适配层入口。"""

from .route_loader import load_routes
from .case_loader import load_cases, load_case_file, load_case_specs
from .schema import CaseSpec

__all__ = [
    "load_routes",
    "load_cases",
    "load_case_file",
    "load_case_specs",
    "CaseSpec",
]
