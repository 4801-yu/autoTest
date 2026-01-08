# tests/specs/test_case_create.py
from __future__ import annotations

import pytest

from utils.data.case_loader import load_cases
from flows.create_flow import CreateFlow, CreateCase


CASES_FILE = "resources/cases/create/create_smoke.yaml"


@pytest.mark.parametrize("case", load_cases(CASES_FILE), ids=lambda c: c.get("id", c.get("name", "case")))
def test_case_create(page, case):
    """
    说明：
    - page fixture 来自你现有 conftest 注入
    - 如需先 navigate_to，请在这里调用你现有 BaseTest.navigate_to 或 with_menu 装饰器
    """
    flow = CreateFlow(page)
    flow.run(CreateCase(**case))
