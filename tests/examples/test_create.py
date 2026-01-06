"""
新增测试编排示例
"""
from tests.examples.test_crud import CRUDOrchestrator


class TestCreate(CRUDOrchestrator):
    """新增操作编排"""

    def test_create_product(self):
        self.skip_if_disabled("create")

        result = self.run_create(("系统管理", "产品管理"))
        assert result["status"] in {"success", "skip"}
