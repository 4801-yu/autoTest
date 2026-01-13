"""
模块职责:
- 等待语义中心：页面、网络、弹窗、表格、loading 等统一等待入口。
- 通过轮询 + 退避策略实现稳定等待。

典型使用方式:
    waiter = Waiter(page, finder, probe)
    waiter.page_ready()
    waiter.loading_gone()

常见失败原因与排查:
- 网络请求未完成: 使用 network_idle。
- 页面骨架尚未渲染: 使用 page_ready。
- loading 遮罩未消失: 使用 loading_gone。
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, Optional

from playwright.sync_api import Page, Locator

from utils.helpers import WaitTimeoutError
from utils.logger import get_logger
from utils.reports.report_context import ReportContext
from utils.ui.capability_probe import CapabilityProbe
from utils.element.element_finder import ElementFinder

logger = get_logger("Waiter")


@dataclass
class BackoffConfig:
    """退避配置。"""

    multiplier: float = 1.5
    max_interval_ms: int = 2000


class Waiter:
    """等待中心：统一承载等待语义。"""

    def __init__(
        self,
        page: Page,
        finder: ElementFinder,
        probe: CapabilityProbe,
        report: Optional[ReportContext] = None,
    ) -> None:
        """
        初始化等待器。

        Args:
            page: Playwright 页面对象。
            finder: 定位中心。
            probe: 能力探测器。
            report: 报告上下文。

        Example:
            waiter = Waiter(page, finder, probe)
            waiter.page_ready()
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
        通用等待条件。

        Args:
            condition: 返回布尔值的条件函数。
            timeout_ms: 超时时间。
            interval_ms: 初始轮询间隔。
            backoff: 退避配置。
            reason: 等待原因描述。

        Raises:
            WaitTimeoutError: 条件超时未满足。

        Example:
            waiter.until(lambda: page.url.endswith("/home"), reason="等待首页")
        """
        start = time.time()
        interval = interval_ms
        backoff = backoff or BackoffConfig()
        while True:
            if condition():
                return
            elapsed_ms = (time.time() - start) * 1000
            if elapsed_ms >= timeout_ms:
                error = WaitTimeoutError(
                    f"等待超时: {reason or 'condition'}",
                    code="WAIT_TIMEOUT",
                    context={
                        "last_step": reason or "waiter.until",
                        "page_url": self.page.url,
                        "selector": None,
                        "root_hint": None,
                        "count": None,
                        "is_visible": None,
                        "is_enabled": None,
                        "bbox": None,
                        "computed_style": None,
                    },
                    url=self.page.url,
                )
                if self.report:
                    self.report.add_error(error)
                raise error
            time.sleep(interval / 1000)
            interval = min(int(interval * backoff.multiplier), backoff.max_interval_ms)

    def network_idle(self, timeout_ms: int = 30000) -> None:
        """
        等待网络空闲。

        Args:
            timeout_ms: 超时时间。
        """
        self.page.wait_for_load_state("networkidle", timeout=timeout_ms)

    def page_ready(self, timeout_ms: int = 30000) -> None:
        """
        等待页面 DOMContentLoaded 与关键锚点加载。

        Args:
            timeout_ms: 超时时间。
        """
        self.page.wait_for_load_state("domcontentloaded", timeout=timeout_ms)
        self.until(lambda: self.page.locator("button, .el-table, .vxe-table").count() > 0,
                   timeout_ms=timeout_ms, reason="page_ready")

    def loading_gone(self, timeout_ms: int = 30000) -> None:
        """
        等待常见 loading 消失。

        Args:
            timeout_ms: 超时时间。
        """
        self.until(
            lambda: self.page.locator(".el-loading-mask, .vxe-loading, .ant-spin").count() == 0,
            timeout_ms=timeout_ms,
            reason="loading_gone",
        )

    def dialog_ready(self, timeout_ms: int = 30000) -> Locator:
        """
        等待弹窗出现并返回顶层弹窗根节点。

        Args:
            timeout_ms: 超时时间。

        Returns:
            弹窗根节点 Locator。
        """
        self.until(
            lambda: self.page.locator(
                ".el-dialog, .el-overlay-dialog, .el-message-box, .el-overlay-message-box"
            ).count()
            > 0,
            timeout_ms=timeout_ms,
            reason="dialog_ready",
        )
        return self.page.locator(
            ".el-dialog, .el-overlay-dialog, .el-message-box, .el-overlay-message-box"
        ).last

    def table_ready(self, timeout_ms: int = 30000) -> None:
        """
        等待表格渲染完成（vxe/非vxe）。

        Args:
            timeout_ms: 超时时间。
        """
        table = self.probe.locate_table_root()
        self.until(lambda: table.count() > 0, timeout_ms=timeout_ms, reason="table_ready")
        self.loading_gone(timeout_ms=timeout_ms)

    def refresh_complete(self, timeout_ms: int = 30000) -> None:
        """
        等待刷新完成（网络空闲 + 表格稳定）。

        Args:
            timeout_ms: 超时时间。
        """
        self.network_idle(timeout_ms=timeout_ms)
        self.table_ready(timeout_ms=timeout_ms)


__all__ = ["Waiter", "BackoffConfig"]
