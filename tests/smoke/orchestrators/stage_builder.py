from __future__ import annotations

from typing import Dict, List

from ..stages.capability_stage import CapabilityStage
from ..stages.create_stage import CreateStage
from ..stages.delete_stage import DeleteStage
from ..stages.navigation_stage import NavigationStage
from ..stages.query_stage import QueryStage
from ..stages.update_stage import UpdateStage
from ..stages.verification_stage import VerificationStage


class StageBuilder:
    """根据 action 构建可组合的 stage pipeline。"""

    def build_pipeline(self, action: str) -> List[str]:
        action = (action or "").upper()
        base = ["navigation", "capability"]
        mapping = {
            "QUERY": ["query"],
            "CREATE": ["create", "verification"],
            "UPDATE": ["update", "verification"],
            "DELETE": ["delete", "verification"],
            # IMPORT/EXPORT 未来可扩展 stage，这里先占位为 base pipeline。
            "IMPORT": [],
            "EXPORT": [],
        }
        return base + mapping.get(action, [])

    def build_stage_registry(self) -> Dict[str, object]:
        return {
            "navigation": NavigationStage(),
            "capability": CapabilityStage(),
            "query": QueryStage(),
            "create": CreateStage(),
            "update": UpdateStage(),
            "delete": DeleteStage(),
            "verification": VerificationStage(),
        }


__all__ = ["StageBuilder"]
