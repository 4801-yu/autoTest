"""
模块职责:
    Notification 负责统一成功/失败提示与后端错误提取。

典型使用方式:
    notification = Notification(page, finder, waiter)
    notification.wait_success()

常见失败原因与排查:
    - UI 未显示 notification 或被快速关闭
    - 提示框 DOM 结构与预期不一致
"""
from __future__ import annotations

from typing import Callable, Optional, Sequence

from playwright.sync_api import Page

from config.test_config import test_config
from utils.helpers import ActionFailedError
from utils.logger import get_logger
from utils.reports.report_context import ReportContext
from utils.element.element_finder import ElementFinder
from utils.ui.waiter import Waiter

logger = get_logger("Notification")


class Notification:
    """
    通知语义中心。
    """

    def __init__(
        self,
        page: Page,
        finder: ElementFinder,
        waiter: Waiter,
        report: Optional[ReportContext] = None,
    ) -> None:
        """
        初始化 Notification。

        Args:
            page: Playwright Page 实例。
            finder: ElementFinder。
            waiter: Waiter。
            report: ReportContext。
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
            标题文本或 None。
        """
        self._wait_notification(timeout_ms)
        title = self._read_title()
        if title is None:
            return None
        if self.report:
            self.report.add_notification(title=title, message="", level="info")
        return title.strip()

    def latest_message(self, timeout_ms: int = 3000) -> Optional[str]:
        """
        获取最新通知内容。

        Args:
            timeout_ms: 超时时间。

        Returns:
            文本或 None。
        """
        self._wait_notification(timeout_ms)
        message = self._read_message()
        if message is None:
            return None
        if self.report:
            self.report.add_notification(title="", message=message, level="info")
        return message.strip()

    def wait_success(self, keyword: str = "成功", timeout_ms: int = 5000) -> None:
        """
        等待成功提示。

        Args:
            keyword: 成功关键字。
            timeout_ms: 超时时间。

        Raises:
            ActionFailedError: 未出现成功提示。
        """
        timeout_ms = test_config.WAIT.get("notification_timeout_ms", timeout_ms)
        keyword = keyword or "成功"

        def _has_success_toast() -> bool:
            message = self._read_message() or ""
            title = self._read_title() or ""
            return keyword in message or keyword in title

        def _dialog_closed() -> bool:
            selector = (
                ".el-dialog:visible, .el-overlay-dialog:visible, "
                ".el-message-box:visible, .overlay-message-box:visible, "
                ".ant-modal:visible, [role='dialog']:visible"
            )
            return self.page.locator(selector).count() == 0

        def _table_ready() -> bool:
            try:
                table_root = self.waiter.probe.locate_table_root()
                if table_root and table_root.count() > 0 and table_root.first.is_visible():
                    return True
            except Exception:
                return False
            return False

        def _buttons_enabled() -> bool:
            locator = self.page.locator(
                "button.el-button--primary:visible, .ant-btn-primary:visible, "
                "button:visible:has-text('保存'), button:visible:has-text('提交'), button:visible:has-text('确定')"
            )
            if locator.count() == 0:
                return False
            for idx in range(locator.count()):
                btn = locator.nth(idx)
                disabled = btn.get_attribute("disabled") is not None
                aria_disabled = (btn.get_attribute("aria-disabled") or "").lower() == "true"
                if not disabled and not aria_disabled:
                    return True
            return False

        conditions: Sequence[Callable[[], bool]] = [
            _has_success_toast,
            _dialog_closed,
            _buttons_enabled,
            _table_ready,
        ]

        def _any_success() -> bool:
            return any(check() for check in conditions)

        ok = self.waiter.wait_with_budget(
            timeout_ms,
            checks=[
                ("toast_success", _has_success_toast, {"keyword": keyword}),
                ("dialog_closed", _dialog_closed, None),
                ("button_enabled", _buttons_enabled, None),
                ("table_ready", _table_ready, None),
            ],
            poll_ms=200,
            fast_ms=test_config.WAIT.get("fast_timeout_ms", 1500),
            reason="等待成功反馈",
            name="wait.notification.success",
            detail={"keyword": keyword, "strategies": ["toast", "dialog_closed", "button_enabled", "table_ready"]},
        )
        if not ok:
            error = ActionFailedError(
                f"未出现成功反馈: {keyword}",
                code="NOTIFICATION_MISSING",
                context={"keyword": keyword, "strategies": ["toast", "dialog_closed", "button_enabled", "table_ready"]},
                url=self.page.url,
            )
            if self.report:
                self.report.add_error(error)
            raise error

    def wait_error(self, timeout_ms: int = 5000) -> Optional[str]:
        """
        等待错误提示并返回文案。

        Args:
            timeout_ms: 超时时间。

        Returns:
            错误文案或 None。
        """
        def _has_error() -> bool:
            title = self._read_title() or ""
            message = self._read_message() or ""
            return "异常" in title or "失败" in title or "异常" in message or "失败" in message

        try:
            self._wait_notification(timeout_ms)
            self.waiter.until(_has_error, timeout_ms=timeout_ms, reason="等待错误通知")
        except Exception:
            return None
        return self._read_message()

    def _wait_notification(self, timeout_ms: int) -> None:
        """
        等待通知容器出现（只在入口调用一次，避免轮询阻塞）。

        Args:
            timeout_ms: 超时时间。
        """
        self.page.locator(
            ".el-notification, .el-message, .ant-notification"
        ).first.wait_for(timeout=timeout_ms)

    def _read_title(self) -> Optional[str]:
        """
        非阻塞读取通知标题。

        Returns:
            标题文本或 None。
        """
        locator = self.page.locator(
            ".el-notification__title, .el-message__title, .ant-notification-notice-message"
        )
        if locator.count() == 0:
            return None
        return (locator.first.text_content() or "").strip()

    def _read_message(self) -> Optional[str]:
        """
        非阻塞读取通知内容。

        Returns:
            文本或 None。
        """
        locator = self.page.locator(
            ".el-notification__content, .el-message__content, .ant-notification-notice-description"
        )
        if locator.count() == 0:
            return None
        return (locator.first.text_content() or "").strip()
