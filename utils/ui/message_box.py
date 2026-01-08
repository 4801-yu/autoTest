from __future__ import annotations

from playwright.sync_api import Page, Locator


class MessageBox:
    """
        消息确认框
        el-overlay-message-box + el-message-box，按钮为“取消/确认”
    """

    def __init__(self, page: Page):
        self.page = page

    def root(self) -> Locator:
        return self.page.locator("div.el-overlay-message-box[role='dialog']").last

    def wait_visible(self, timeout: int = 5000) -> None:
        self.root().wait_for(state="visible", timeout=timeout)

    def message_text(self) -> str:
        r = self.root()
        return (r.locator(".el-message-box__message").text_content() or "").strip()

    def click_cancel(self, timeout: int = 5000) -> None:
        self.wait_visible(timeout=timeout)
        self.root().locator(".el-message-box__btns button:has-text('取消')").click()

    def click_confirm(self, timeout: int = 5000) -> None:
        self.wait_visible(timeout=timeout)
        self.root().locator(".el-message-box__btns button:has-text('确认')").click()

    def close(self, timeout: int = 5000) -> None:
        self.wait_visible(timeout=timeout)
        self.root().locator("button.el-message-box__headerbtn").click()
