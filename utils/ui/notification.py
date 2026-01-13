"""
模块职责:
- 统一通知语义：提取通知标题/内容、等待成功或错误通知。

典型使用方式:
    notification = Notification(page, finder, waiter)
    notification.wait_success()

常见失败原因与排查:
- 通知未出现: 使用 wait_success/wait_error 调整超时。
- 通知样式不同: 通过 CapabilityProbe 或自定义选择器适配。
"""
from __future__ import annotations

from typing import Optional

from playwright.sync_api import Page

from utils.logger import get_logger
from utils.reports.report_context import ReportContext
from utils.element.element_finder import ElementFinder
from utils.ui.waiter import Waiter

logger = get_logger("Notification")


class Notification:
    """通知语义中心：处理成功/失败提示与后端错误显示。"""

    def __init__(
        self,
        page: Page,
        finder: ElementFinder,
        waiter: Waiter,
        report: Optional[ReportContext] = None,
    ) -> None:
        """
        初始化通知工具。

        Args:
            page: Playwright 页面对象。
            finder: 定位中心。
            waiter: 等待中心。
            report: 报告上下文。

        Example:
            notification = Notification(page, finder, waiter)
        """
        self.page = page
        self.finder = finder
        self.waiter = waiter
        self.report = report

    def latest_title(self, timeout_ms: int = 3000) -> Optional[str]:
        """
        获取最新通知标题。

        Args:
            timeout_ms: 超时时间。

        Returns:
            通知标题或 None。
        """
        locator = self.page.locator(".el-notification__title, .el-message__content").last
        try:
            locator.wait_for(state="visible", timeout=timeout_ms)
            title = locator.inner_text().strip()
            if self.report:
                self.report.add_notification(title=title, message="", level="info")
            return title
        except Exception:
            return None

    def latest_message(self, timeout_ms: int = 3000) -> Optional[str]:
        """
        获取最新通知正文。

        Args:
            timeout_ms: 超时时间。

        Returns:
            通知正文或 None。
        """
        locator = self.page.locator(".el-notification__content, .el-message__content").last
        try:
            locator.wait_for(state="visible", timeout=timeout_ms)
            message = locator.inner_text().strip()
            if self.report:
                self.report.add_notification(title="", message=message, level="info")
            return message
        except Exception:
            return None

    def wait_success(self, keyword: str = "成功", timeout_ms: int = 5000) -> None:
        """
        等待成功通知出现。

        Args:
            keyword: 成功关键字。
            timeout_ms: 超时时间。
        """
        self.waiter.until(
            lambda: keyword in (self.latest_title(timeout_ms=500) or "")
            or keyword in (self.latest_message(timeout_ms=500) or ""),
            timeout_ms=timeout_ms,
            reason="notification_success",
        )

    def wait_error(self, timeout_ms: int = 5000) -> Optional[str]:
        """
        等待错误通知出现。

        Args:
            timeout_ms: 超时时间。

        Returns:
            错误消息或 None。
        """
        error_text: Optional[str] = None

        def _collect() -> bool:
            nonlocal error_text
            title = self.latest_title(timeout_ms=300) or ""
            message = self.latest_message(timeout_ms=300) or ""
            for text in (title, message):
                if text and ("失败" in text or "错误" in text or "异常" in text):
                    error_text = text
                    return True
            return False

        try:
            self.waiter.until(_collect, timeout_ms=timeout_ms, reason="notification_error")
        except Exception:
            return error_text
        return error_text


__all__ = ["Notification"]
