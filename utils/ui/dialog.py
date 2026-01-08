from __future__ import annotations

from typing import Any, Optional
from playwright.sync_api import Page, Locator


class DialogView:
    """
    弹窗表单视图 ‘新增’等
    表单项 div.el-form-item，label 为 .el-form-item__label（如“物料编码”），控件在 .el-form-item__content 里（input/select/number/switch）
    """
    def __init__(self, page: Page, title: Optional[str] = None, aria_label: Optional[str] = None):
        self.page = page
        self.title = title
        self.aria_label = aria_label

    def root(self) -> Locator:
        if self.title:
            return self.page.locator(
                "div.el-overlay-dialog[role='dialog']"
            ).filter(
                has=self.page.locator(f".el-dialog__title:has-text('{self.title}')")
            ).last

        if self.aria_label:
            return self.page.locator(
                f"div.el-overlay-dialog[role='dialog'][aria-label='{self.aria_label}']"
            ).last

        return self.page.locator("div.el-overlay-dialog[role='dialog']").last

    def wait_visible(self, timeout: int = 8000) -> None:
        self.root().wait_for(state="visible", timeout=timeout)

    def close_icon(self) -> Locator:
        return self.root().locator("button.el-dialog__headerbtn")

    def click_close(self) -> None:
        self.close_icon().click()

    def _form_item_by_label(self, label: str) -> Locator:
        r = self.root()
        # 根据 label 文本回溯到 el-form-item
        return r.locator("div.el-form-item").filter(
            has=r.locator(f"label.el-form-item__label:has-text('{label}')")
        ).first

    def fill_field(self, label: str, value: Any) -> None:
        """
        智能填充：
        - el-input: input.el-input__inner
        - el-select: 点击 wrapper -> 输入/选择（此处先实现最常用：点击后在输入框填入并回车）
        - el-input-number: input.el-input__inner[type=number]
        - el-switch: input.el-switch__input[type=checkbox]（value 支持 bool/0/1/2）
        """
        item = self._form_item_by_label(label)
        assert item.count() > 0, f"未找到表单项 label={label}"
        content = item.locator(".el-form-item__content").first

        # switch
        if content.locator(".el-switch").count() > 0:
            checkbox = content.locator("input.el-switch__input[type='checkbox']").first
            desired = bool(value)
            current = checkbox.is_checked()
            if current != desired:
                content.locator(".el-switch").first.click()
            return

        # number input
        if content.locator(".el-input-number").count() > 0:
            inp = content.locator(".el-input-number input.el-input__inner").first
            inp.click()
            inp.fill(str(value))
            return

        # select
        if content.locator(".el-select").count() > 0:
            # 1) 点击打开
            wrapper = content.locator(".el-select__wrapper").first
            wrapper.click()
            # 2) 可搜索场景：对 .el-select__input 输入并 Enter
            search = self.page.locator("input.el-select__input").filter(has_not=self.page.locator("[disabled]")).last
            search.fill(str(value))
            search.press("Enter")
            return

        # normal input
        inp = content.locator("input.el-input__inner").first
        assert inp.count() > 0, f"label={label} 未找到可填充的 input/select/number/switch"
        inp.click()
        inp.fill(str(value))

    def submit(self, button_text: str = "确定", timeout: int = 8000) -> None:
        self.wait_visible(timeout=timeout)
        self.root().locator(f"footer.el-dialog__footer button:has-text('{button_text}')").click()

    def cancel(self, button_text: str = "取消", timeout: int = 8000) -> None:
        self.wait_visible(timeout=timeout)
        self.root().locator(f"footer.el-dialog__footer button:has-text('{button_text}')").click()
