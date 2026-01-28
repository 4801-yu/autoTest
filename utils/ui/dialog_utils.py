"""
模块职责:
    DialogUtils 是弹窗体系唯一入口，统一 el-dialog / overlay-dialog / message-box 的定位与操作。

典型使用方式:
    dialog = DialogUtils(page, finder, waiter, form, probe, notification, report)
    dialog.fill("名称", "示例")
    dialog.confirm()

常见失败原因与排查:
    - 弹窗根节点未出现或被遮挡
    - 弹窗按钮文本不一致（检查按钮文本配置）
"""
from __future__ import annotations

from typing import Any, Optional

from playwright.sync_api import Locator, Page

from utils.helpers import ActionFailedError, ElementNotFoundError
from utils.logger import get_logger
from utils.reports.report_context import ReportContext
from utils.element.element_finder import ElementFinder
from utils.ui.capability_probe import CapabilityProbe
from utils.ui.form_utils import FormUtils
from utils.ui.notification import Notification
from utils.ui.waiter import Waiter

logger = get_logger("DialogUtils")


class DialogUtils:
    """
    弹窗操作中心。
    """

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
        初始化 DialogUtils。

        Args:
            page: Playwright Page 实例。
            finder: ElementFinder。
            waiter: Waiter。
            form: FormUtils。
            probe: CapabilityProbe。
            notification: Notification。
            report: ReportContext。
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
        return self.wait_dialog_open()

    def wait_dialog_open(self, title: Optional[str] = None) -> Locator:
        """
        等待弹窗打开（按 title 可选过滤）。

        Args:
            title: 可选弹窗标题。

        Returns:
            弹窗根节点 Locator。
        """
        def _ready() -> bool:
            dialog = self.get_active_dialog()
            if dialog is None:
                return False
            if title:
                return title in self.title(root=dialog)
            return True

        self.waiter.until(
            _ready,
            timeout_ms=15000,
            reason="等待弹窗打开",
            name="wait.dialog_open",
            detail={"title": title or ""},
        )
        return self.get_active_dialog() or self.waiter.dialog_ready()

    def wait_dialog_close(self, timeout_ms: int = 30000) -> None:
        """
        等待弹窗关闭（无可见 dialog）。

        Args:
            timeout_ms: 超时时间。
        """
        self.waiter.until(
            lambda: self._visible_dialogs().count() == 0,
            timeout_ms=timeout_ms,
            reason="等待弹窗关闭",
            name="wait.dialog_close",
            detail={"selector": "visible_dialogs"},
        )

    def get_active_dialog(self) -> Optional[Locator]:
        """
        获取当前激活的弹窗（基于 aria-modal + z-index）。

        Returns:
            弹窗根节点 Locator 或 None。
        """
        dialogs = self._visible_dialogs()
        if dialogs.count() == 0:
            return None

        try:
            active_index = self.page.evaluate(
                """(selector) => {
                    const nodes = Array.from(document.querySelectorAll(selector));
                    if (!nodes.length) return -1;
                    let bestIndex = 0;
                    let bestScore = -1;
                    nodes.forEach((node, idx) => {
                        const style = window.getComputedStyle(node);
                        const z = parseInt(style.zIndex || "0", 10);
                        const ariaModal = (node.getAttribute("aria-modal") || "").toLowerCase() === "true";
                        const score = (ariaModal ? 100000 : 0) + (isNaN(z) ? 0 : z) + idx;
                        if (score > bestScore) {
                            bestScore = score;
                            bestIndex = idx;
                        }
                    });
                    return bestIndex;
                }""",
                self._visible_dialog_selector(),
            )
            if isinstance(active_index, int) and active_index >= 0:
                return dialogs.nth(active_index)
        except Exception:
            pass
        return dialogs.last

    def title(self, root: Optional[Locator] = None) -> str:
        """
        获取弹窗标题。

        Args:
            root: 弹窗根节点。

        Returns:
            标题文本。
        """
        root = root or self.current_root()
        title_locator = root.locator(
            ".el-dialog__title, .el-message-box__title, .ant-modal-title"
        )
        return (title_locator.first.text_content() or "").strip()

    def fill(self, label: str, value: Any, *, root: Optional[Locator] = None) -> Any:
        """
        在弹窗中填充表单字段。

        Args:
            label: 字段标签。
            value: 填充值。
            root: 弹窗根节点。

        Returns:
            实际填充值。
        """
        root = root or self.current_root()
        result = self.form.fill(root, label, value)
        if self.report:
            self.report.add_dialog_action(self.title(root), "fill", {"label": label, "value": value})
        return result

    def confirm(self, text: str = "确定", *, root: Optional[Locator] = None) -> None:
        """
        点击确认按钮。

        Args:
            text: 按钮文本。
            root: 弹窗根节点。
        """
        root = root or self.current_root()
        self._click_button(text, root)
        if self.report:
            self.report.add_dialog_action(self.title(root), "confirm", {"text": text})

    def cancel(self, text: str = "取消", *, root: Optional[Locator] = None) -> None:
        """
        点击取消按钮。

        Args:
            text: 按钮文本。
            root: 弹窗根节点。
        """
        root = root or self.current_root()
        self._click_button(text, root)
        if self.report:
            self.report.add_dialog_action(self.title(root), "cancel", {"text": text})

    def close(self, *, root: Optional[Locator] = None) -> None:
        """
        关闭弹窗。

        Args:
            root: 弹窗根节点。
        """
        root = root or self.current_root()
        close_btn = root.locator(
            ".el-dialog__headerbtn, .el-message-box__headerbtn, .ant-modal-close"
        )
        if close_btn.count() == 0:
            raise ElementNotFoundError(
                "未找到关闭按钮",
                code="DIALOG_CLOSE_NOT_FOUND",
                context={"root_hint": str(root)},
                url=self.page.url,
            )
        close_btn.first.click()
        if self.report:
            self.report.add_dialog_action(self.title(root), "close", {})

    def get_error(self) -> Optional[str]:
        """
        获取弹窗内错误信息或通知错误。

        Returns:
            错误文案或 None。
        """
        message = self.notification.wait_error(timeout_ms=1500)
        if message:
            return message
        root = self.current_root()
        error_locator = root.locator(
            ".el-form-item__error, .error-message, .ant-form-item-explain-error"
        )
        if error_locator.count() == 0:
            return None
        return (error_locator.first.text_content() or "").strip()

    def wait_closed(self, timeout_ms: int = 30000) -> None:
        """
        等待弹窗关闭。

        Args:
            timeout_ms: 超时时间。
        """
        self.wait_dialog_close(timeout_ms=timeout_ms)

    def _visible_dialog_selector(self) -> str:
        return (
            ".el-dialog:visible, .el-overlay-dialog:visible, .el-message-box:visible, "
            ".ant-modal:visible, [role='dialog']:visible"
        )

    def _visible_dialogs(self) -> Locator:
        return self.page.locator(self._visible_dialog_selector())

    def _click_button(self, text: str, root: Locator) -> None:
        """点击弹窗按钮，优先使用 finder.button。"""
        try:
            button = self.finder.button(text, root=root)
            button.click()
            return
        except ElementNotFoundError:
            footer = root.locator(".el-dialog__footer, .el-message-box__btns, .ant-modal-footer")
            if footer.count() == 0:
                raise ActionFailedError(
                    f"未找到弹窗按钮: {text}",
                    code="DIALOG_BUTTON_NOT_FOUND",
                    context={"text": text, "root_hint": str(root)},
                    url=self.page.url,
                )
            candidate = footer.locator(
                f"xpath=.//button[.//span[normalize-space()='{text}'] or normalize-space()='{text}']"
            )
            if candidate.count() == 0:
                raise ActionFailedError(
                    f"未找到弹窗按钮: {text}",
                    code="DIALOG_BUTTON_NOT_FOUND",
                    context={"text": text, "root_hint": str(root)},
                    url=self.page.url,
                )
            candidate.first.click()
