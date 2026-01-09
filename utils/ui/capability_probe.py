from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Dict

from playwright.sync_api import Page, Locator

from utils.logger import get_logger
from config.test_config import test_config

logger = get_logger("CapabilityProbe")


@dataclass
class ProbeResult:
    query: Optional[Locator] = None
    reset: Optional[Locator] = None
    create: Optional[Locator] = None
    # 行内按钮一般不做全局 locator，这里只标记“页面是否可见/可点”
    has_update: bool = False
    has_delete: bool = False
    delete_row: bool = False
    delete_batch: Optional[Locator] = None
    soft_fails: List[str] = field(default_factory=list)


class CapabilityProbe:
    """
    页面能力探测（data-test > 文本）
    - 全局按钮：查询/重置/新增
    - 行内动作：编辑/删除（探测是否存在）
    """

    def __init__(self, page: Page):
        self.page = page

    def _first_visible(self, loc: Locator) -> Optional[Locator]:
        try:
            if loc.count() == 0:
                return None
            for i in range(min(loc.count(), 20)):
                el = loc.nth(i)
                if el.is_visible() and el.is_enabled():
                    return el
        except Exception:
            return None
        return None

    def _by_data_test(self, data_test: str) -> Optional[Locator]:
        return self._first_visible(self.page.locator(f"[data-test='{data_test}']"))

    def _by_button_text(self, text: str) -> Optional[Locator]:
        # 兼容 element-plus: button > span
        loc = self.page.locator(
            f"xpath=//button[.//span[normalize-space()='{text}'] or normalize-space()='{text}']"
        )
        el = self._first_visible(loc)
        if el:
            return el
        # 兜底：直接文本
        return self._first_visible(self.page.get_by_text(text))

    def find_query(self) -> Optional[Locator]:
        return self._by_data_test("query") or self._by_button_text("查询")

    def find_reset(self) -> Optional[Locator]:
        return self._by_data_test("reset") or self._by_button_text("重置")

    def find_create(self) -> Optional[Locator]:
        return self._by_data_test("create") or self._by_button_text("新增")

    def has_row_update(self) -> bool:
        # data-test 优先，其次文本
        if self.page.locator("[data-test='edit']").count() > 0:
            return True
        return self.page.locator(
            "xpath=//button[.//span[normalize-space()='编辑'] or normalize-space()='编辑']"
        ).count() > 0

    def has_row_delete(self) -> bool:
        if not test_config.ENABLE_ROW_DELETE:
            return False
        if self.page.locator("[data-test='delete']").count() > 0:
            return True
        return self.page.locator(
            "xpath=//button[.//span[normalize-space()='删除'] or normalize-space()='删除']"
        ).count() > 0

    def find_batch_delete(self) -> Optional[Locator]:
        return (
            self._by_data_test("delete-batch")
            or self._by_button_text("批量删除")
            or self._by_button_text("删除选中")
            or self._by_button_text("Delete Selected")
        )

    def probe(self) -> ProbeResult:
        res = ProbeResult()
        res.query = self.find_query()
        res.reset = self.find_reset()
        res.create = self.find_create()
        res.has_update = self.has_row_update()
        res.delete_row = self.has_row_delete()
        res.delete_batch = self.find_batch_delete()
        res.has_delete = bool(res.delete_batch) or res.delete_row
        return res
