"""
模块职责:
- 弹窗语义中心：统一 el-dialog / overlay-dialog / message-box 的定位与操作。
- 内部复用 FormUtils 填表单，复用 Notification 读取错误信息。

典型使用方式:
    dialog = DialogUtils(page, finder, waiter, form, probe, notification)
    dialog.fill("名称", "示例")
    dialog.confirm()

常见失败原因与排查:
- 弹窗未出现: 使用 waiter.dialog_ready。
- 按钮文案不同: 确认按钮文本或使用 finder.button 调整。
"""
from __future__ import annotations

from typing import Optional, Any

from playwright.sync_api import Page, Locator

from utils.helpers import ActionFailedError
from utils.logger import get_logger
from utils.reports.report_context import ReportContext
from utils.element.element_finder import ElementFinder
from utils.ui.capability_probe import CapabilityProbe
from utils.ui.form_utils import FormUtils
from utils.ui.notification import Notification
from utils.ui.waiter import Waiter

logger = get_logger("DialogUtils")


class DialogUtils:
    """弹窗语义中心：操作弹窗并输出诊断信息。"""

    def __init__(
        self,
        page: Page,
        finder: ElementFinder,
        waiter: Waiter,
        form: FormUtils,
        probe: CapabilityProbe,
        notification: Notification,
        report: Optional[ReportContext] = None,
    ) -> None:
        """
        初始化弹窗工具。

        Args:
            page: Playwright 页面对象。
            finder: 定位中心。
            waiter: 等待中心。
            form: 表单工具。
            probe: 能力探测器。
            notification: 通知工具。
            report: 报告上下文。
        """
        self.page = page
        self.finder = finder
        self.waiter = waiter
        self.form = form
        self.probe = probe
        self.notification = notification
        self.report = report

    def current_root(self) -> Locator:
        """
        获取当前顶层弹窗根节点。

        Returns:
            弹窗根节点 Locator。
        """
        return self.waiter.dialog_ready()

    def title(self, root: Optional[Locator] = None) -> str:
        """
        获取弹窗标题。

        Args:
            root: 弹窗根节点。

        Returns:
            标题文本。
        """
        root = root or self.current_root()
        title = root.locator(".el-dialog__title, .el-message-box__title").first
        if title.count() == 0:
            return ""
        return title.inner_text().strip()

    def fill(self, label: str, value: Any, *, root: Optional[Locator] = None) -> Any:
        """
        填充弹窗中的表单字段。

        Args:
            label: 字段标签。
            value: 输入值。
            root: 弹窗根节点。

        Returns:
            实际填充值。
        """
        root = root or self.current_root()
        actual = self.form.fill(root, label, value, strict=False)
        if self.report:
            self.report.add_dialog_action(self.title(root), "fill", {"label": label, "value": actual})
        return actual

    def confirm(self, text: str = "确定", *, root: Optional[Locator] = None) -> None:
        """
        点击弹窗确认按钮。

        Args:
            text: 按钮文本。
            root: 弹窗根节点。
        """
        root = root or self.current_root()
        button = self._locate_button(text, root)
        button.click()
        if self.report:
            self.report.add_dialog_action(self.title(root), "confirm", {"text": text})

    def cancel(self, text: str = "取消", *, root: Optional[Locator] = None) -> None:
        """
        点击弹窗取消按钮。

        Args:
            text: 按钮文本。
            root: 弹窗根节点。
        """
        root = root or self.current_root()
        button = self._locate_button(text, root)
        button.click()
        if self.report:
            self.report.add_dialog_action(self.title(root), "cancel", {"text": text})

    def close(self, *, root: Optional[Locator] = None) -> None:
        """
        关闭弹窗。

        Args:
            root: 弹窗根节点。
        """
        root = root or self.current_root()
        close_btn = root.locator(".el-dialog__close, .el-message-box__close").first
        if close_btn.count() == 0:
            raise ActionFailedError(
                "未找到弹窗关闭按钮",
                code="DIALOG_CLOSE_FAILED",
                context={
                    "selector": ".el-dialog__close",
                    "root_hint": str(root),
                    "count": 0,
                    "is_visible": root.is_visible(),
                    "is_enabled": root.is_enabled(),
                    "bbox": root.bounding_box(),
                    "computed_style": None,
                    "page_url": self.page.url,
                    "last_step": "dialog.close",
                },
                url=self.page.url,
            )
        close_btn.click()
        if self.report:
            self.report.add_dialog_action(self.title(root), "close", {})

    def get_error(self) -> Optional[str]:
        """
        从通知或弹窗内错误区提取错误文案。

        Returns:
            错误文案或 None。
        """
        error = self.notification.wait_error(timeout_ms=2000)
        if error:
            return error
        root = self.current_root()
        error_locator = root.locator(".el-form-item__error, .el-alert--error").first
        if error_locator.count() == 0:
            return None
        return error_locator.inner_text().strip()

    def wait_closed(self, timeout_ms: int = 30000) -> None:
        """
        等待弹窗关闭。

        Args:
            timeout_ms: 超时时间。
        """
        self.waiter.until(
            lambda: self.page.locator(
                ".el-dialog, .el-overlay-dialog, .el-message-box, .el-overlay-message-box"
            ).count()
            == 0,
            timeout_ms=timeout_ms,
            reason="dialog_closed",
        )

    def _locate_button(self, text: str, root: Locator) -> Locator:
        """定位弹窗按钮，优先使用 finder.button。"""
        try:
            return self.finder.button(text, root=root)
        except Exception:
            footer = root.locator(".el-dialog__footer, .el-message-box__btns").first
            if footer.count() == 0:
                footer = root
            button = footer.locator("button").filter(has_text=text).first
            if button.count() == 0:
                raise ActionFailedError(
                    f"未找到弹窗按钮: {text}",
                    code="DIALOG_BUTTON_NOT_FOUND",
                    context={
                        "selector": text,
                        "root_hint": str(root),
                        "count": 0,
                        "is_visible": root.is_visible(),
                        "is_enabled": root.is_enabled(),
                        "bbox": root.bounding_box(),
                        "computed_style": None,
                        "page_url": self.page.url,
                        "last_step": "dialog.button",
                    },
                    url=self.page.url,
                )
            return button


__all__ = ["DialogUtils"]
