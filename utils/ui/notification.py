from __future__ import annotations

from dataclasses import dataclass
from typing import Optional
from playwright.sync_api import Page, Locator


@dataclass
class Notification:
    kind: str  # "success" | "error" | "info" | "warning" | "unknown"
    title: str
    message: str


class NotificationAsserts:
    """
    el-notification 错误/成功提取与断言
    Element Plus notification:
    <div class="el-notification ... el-notification--error">
      <h2 class="el-notification__title"></h2>
      <div class="el-notification__content"><p>5已存在</p></div>
    </div>
    """
    def __init__(self, page: Page):
        self.page = page

    def _root(self) -> Locator:
        return self.page.locator("div.el-notification[role='alert']").last

    def read_latest(self, timeout: int = 5000) -> Optional[Notification]:
        root = self._root()
        try:
            root.wait_for(state="visible", timeout=timeout)
        except Exception:
            return None

        cls = (root.get_attribute("class") or "")
        kind = "unknown"
        for k in ("success", "error", "warning", "info"):
            if f"el-notification--{k}" in cls:
                kind = k
                break

        title = (root.locator(".el-notification__title").first.text_content() or "").strip()
        msg = (root.locator(".el-notification__content").first.text_content() or "").strip()
        return Notification(kind=kind, title=title, message=msg)

    def assert_error_contains(self, text: str, timeout: int = 5000) -> Notification:
        n = self.read_latest(timeout=timeout)
        assert n is not None, f"未出现 notification，期望包含错误：{text}"
        assert n.kind == "error", f"notification 类型不为 error，实际：{n.kind}，内容：{n.title} {n.message}"
        assert text in n.message, f"错误提示不包含期望文本：{text}，实际：{n.message}"
        return n

    def assert_any_contains(self, text: str, timeout: int = 5000) -> Notification:
        n = self.read_latest(timeout=timeout)
        assert n is not None, f"未出现 notification，期望包含：{text}"
        content = (n.title + " " + n.message).strip()
        assert text in content, f"notification 不包含期望文本：{text}，实际：{content}"
        return n
