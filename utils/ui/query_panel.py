from __future__ import annotations

from typing import Any, Optional
from playwright.sync_api import Page, Locator


class QueryPanel:
    """
    列表页查询按钮文本是“查询/重置/展开”，查询区域是 form.el-form...form-create，每个字段结构 el-form-item + label.fc-form-title + 控件
    """
    def __init__(self, page: Page, root: Optional[Locator] = None):
        self.page = page
        self._root = root

    def root(self) -> Locator:
        if self._root is not None:
            return self._root
        # 尽量宽松：页面上第一个 form-create 视为查询面板
        return self.page.locator("form.form-create, form.el-form").first

    def _form_item_by_label(self, label: str) -> Locator:
        r = self.root()
        # 你的 label 是 span.fc-form-title（列表页），也兼容 el-form-item__label（弹窗）
        return r.locator("div.el-form-item").filter(
            has=r.locator(f":is(span.fc-form-title, label.el-form-item__label):has-text('{label}')")
        ).first

    def set_field(self, label: str, value: Any) -> None:
        item = self._form_item_by_label(label)
        assert item.count() > 0, f"查询面板未找到字段：{label}"
        content = item.locator(".el-form-item__content").first

        if content.locator(".el-select").count() > 0:
            content.locator(".el-select__wrapper").first.click()
            search = self.page.locator("input.el-select__input").last
            search.fill(str(value))
            search.press("Enter")
            return

        inp = content.locator("input.el-input__inner").first
        assert inp.count() > 0, f"查询字段 {label} 未找到 input/select"
        inp.click()
        inp.fill(str(value))

    def submit(self) -> None:
        # 按钮文本：查询
        self.page.locator("button.el-button:has-text('查询')").first.click()

    def reset(self) -> None:
        self.page.locator("button.el-button:has-text('重置')").first.click()

    def expand(self) -> None:
        btn = self.page.locator("button.el-button:has-text('展开')")
        if btn.count() > 0:
            btn.first.click()
