"""
删除测试编排示例
"""
from tests.examples.test_crud import CRUDOrchestrator


class TestDelete(CRUDOrchestrator):
    """删除操作编排"""

    def test_delete_first_row(self):
        self.skip_if_disabled("delete")

        result = self.run_delete(("系统管理", "产品管理"), row_index=0)
        assert result["status"] in {"success", "skip"}
