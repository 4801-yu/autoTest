"""
查询测试编排示例
"""
from tests.examples.test_crud import CRUDOrchestrator


class TestRead(CRUDOrchestrator):
    """查询操作编排"""

    def test_read_product(self):
        self.skip_if_disabled("read")

        result = self.run_read(("系统管理", "产品管理"))
        assert result["status"] in {"success", "skip"}
