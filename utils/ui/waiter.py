"""
模块职责:
    Waiter 是 UI 自动化的“等待中心”，统一页面/网络/弹窗/表格/加载完成的等待语义。

典型使用方式:
    waiter = Waiter(page, finder, probe, report)
    waiter.page_ready()
    waiter.table_ready()

常见失败原因与排查:
    - 页面还在渲染或网络未空闲
    - loading mask 未消失
    - 组件类型识别错误（检查 CapabilityProbe）
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional
import time

from playwright.sync_api import Locator, Page

from utils.helpers import WaitTimeoutError
from utils.logger import get_logger
from utils.reports.report_context import ReportContext
from utils.ui.capability_probe import CapabilityProbe
from utils.element.element_finder import ElementFinder

logger = get_logger("Waiter")


@dataclass(frozen=True)
class BackoffConfig:
    """退避配置。"""

    factor: float = 1.5
    max_interval_ms: int = 2000
    jitter_ms: int = 50


class Waiter:
    """
    等待语义中心。

    提供:
        - until: 通用条件等待
        - network_idle/page_ready/loading_gone
        - dialog_ready/table_ready/refresh_complete
    """

    def __init__(
        self,
        page: Page,
        finder: ElementFinder,
        probe: CapabilityProbe,
        report: Optional[ReportContext] = None,
    ) -> None:
        """
        初始化 Waiter。

        Args:
            page: Playwright Page 实例。
            finder: ElementFinder。
            probe: CapabilityProbe。
            report: ReportContext。
        """
        self.page = page
        self.finder = finder
        self.probe = probe
        self.report = report

    def until(
        self,
        condition: Callable[[], bool],
        *,
        timeout_ms: int = 30000,
        interval_ms: int = 250,
        backoff: Optional[BackoffConfig] = None,
        reason: str = "",
    ) -> None:
        """
        通用等待条件成立。

        Args:
            condition: 条件函数。
            timeout_ms: 超时时间（毫秒）。
            interval_ms: 初始间隔（毫秒）。
            backoff: 退避策略。
            reason: 等待原因（用于诊断）。

        Raises:
            WaitTimeoutError: 超时未满足条件。

        示例:
            waiter.until(lambda: page.url.endswith(\"/home\"), reason=\"等待首页加载\")
        """
        start = time.time()
        attempt = 0
        backoff = backoff or BackoffConfig()
        while (time.time() - start) * 1000 < timeout_ms:
            try:
                if condition():
                    return
            except Exception as exc:
                logger.debug("等待条件检查失败: %s", exc)
            sleep_ms = min(
                int(interval_ms * (backoff.factor ** attempt)),
                backoff.max_interval_ms,
            )
            sleep_ms = max(0, sleep_ms + backoff.jitter_ms)
            time.sleep(sleep_ms / 1000)
            attempt += 1
        error = WaitTimeoutError(
            f"等待超时: {reason}",
            code="WAIT_TIMEOUT",
            context={"reason": reason, "last_step": "wait"},
            url=self.page.url,
        )
        if self.report:
            self.report.add_error(error)
        raise error

    def network_idle(self, timeout_ms: int = 30000) -> None:
        """
        等待网络空闲。

        Args:
            timeout_ms: 超时时间。
        """
        self.page.wait_for_load_state("networkidle", timeout=timeout_ms)

    def page_ready(self, timeout_ms: int = 30000) -> None:
        """
        等待页面 DOMContentLoaded 并尽量清除 loading。

        Args:
            timeout_ms: 超时时间。
        """
        self.page.wait_for_load_state("domcontentloaded", timeout=timeout_ms)
        if self.probe.has_loading_mask():
            self.loading_gone(timeout_ms=timeout_ms)

    def loading_gone(self, timeout_ms: int = 30000) -> None:
        """
        等待 loading mask/spinner 消失。

        Args:
            timeout_ms: 超时时间。
        """
        selectors = [
            ".el-loading-mask",
            ".vxe-loading",
            ".vxe-table--loading",
            ".ant-spin",
            ".el-skeleton",
        ]
        for selector in selectors:
            try:
                self.page.locator(selector).first.wait_for(state="hidden", timeout=timeout_ms)
            except Exception:
                continue

    def dialog_ready(self, timeout_ms: int = 30000) -> Locator:
        """
        等待弹窗出现并返回其根节点。

        Args:
            timeout_ms: 超时时间。

        Returns:
            dialog 根节点 Locator。
        """
        def _visible_dialogs() -> Locator:
            # 必须包含常见弹窗根节点，且仅保留可见项，避免集合 locator 造成操作歧义。
            selector = (
                ".el-dialog:visible, .el-overlay-dialog:visible, "
                ".el-message-box:visible, .overlay-message-box:visible, "
                ".ant-modal:visible, [role='dialog']:visible"
            )
            return self.page.locator(selector)

        self.until(
            lambda: _visible_dialogs().count() > 0,
            timeout_ms=timeout_ms,
            reason="等待弹窗出现",
        )
        # 取最后一个可见弹窗作为“顶层”，通常对应最新打开或视觉最上层的弹窗。
        return _visible_dialogs().last

    def table_ready(self, timeout_ms: int = 30000) -> None:
        """
        等待表格渲染完成（vxe/非vxe）。

        Args:
            timeout_ms: 超时时间。
        """
        def _table_visible() -> bool:
            table_root = self.probe.locate_table_root()
            return table_root is not None and table_root.count() > 0 and table_root.first.is_visible()

        self.until(_table_visible, timeout_ms=timeout_ms, reason="等待表格渲染")
        self.loading_gone(timeout_ms=timeout_ms)

    def refresh_complete(self, timeout_ms: int = 30000) -> None:
        """
        用于提交后刷新完成的等待（网络 + 表格稳定）。

        Args:
            timeout_ms: 超时时间。
        """
        self.network_idle(timeout_ms=timeout_ms)
        self.table_ready(timeout_ms=timeout_ms)
