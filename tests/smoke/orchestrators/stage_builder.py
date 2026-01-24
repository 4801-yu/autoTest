from __future__ import annotations

from typing import Dict, List, Sequence, Type

from tests.smoke.stages.base_stage import BaseStage
from tests.smoke.stages.capability_stage import CapabilityStage
from tests.smoke.stages.create_stage import CreateStage
from tests.smoke.stages.delete_stage import DeleteStage
from tests.smoke.stages.navigation_stage import NavigationStage
from tests.smoke.stages.query_stage import QueryStage
from tests.smoke.stages.update_stage import UpdateStage
from tests.smoke.stages.verification_stage import VerificationStage


class StageBuilder:
    """Build a stage pipeline for a given action."""

    BASE: Sequence[Type[BaseStage]] = (NavigationStage, CapabilityStage)

    ACTION_PIPELINES: Dict[str, Sequence[Type[BaseStage]]] = {
        "QUERY": (QueryStage,),
        "CREATE": (CreateStage, VerificationStage),
        "UPDATE": (UpdateStage, VerificationStage),
        "DELETE": (DeleteStage, VerificationStage),
        # placeholders for future extension
        "IMPORT": tuple(),
        "EXPORT": tuple(),
    }

    def build(self, action: str) -> List[BaseStage]:
        pipeline: List[BaseStage] = [stage() for stage in self.BASE]
        for stage_cls in self.ACTION_PIPELINES.get(action, ()):  # unknown actions use base pipeline only
            pipeline.append(stage_cls())
        return pipeline
