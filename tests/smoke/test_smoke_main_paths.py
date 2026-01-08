"""主路径冒烟测试骨架。"""

import pytest

from tests.test_base import BaseTest


class TestSmokeMainPaths(BaseTest):
    """主路径冒烟测试。"""

    def test_smoke_main_paths(self):
        pytest.skip("TODO: 等待 DOM 接入")
