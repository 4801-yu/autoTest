"""
模块职责:
- 查询面板语义中心：定位查询区域、展开折叠、填充并提交查询。

典型使用方式:
    panel = QueryPanel(page, finder, waiter, form, probe)
    panel.set("名称", "示例")
    panel.submit()

常见失败原因与排查:
- 查询区域定位失败: 检查页面结构或 CapabilityProbe.locate_query_panel_root。
"""
from __future__ import annotations

from typing import Any, List, Optional

from playwright.sync_api import Page, Locator

from utils.logger import get_logger
from utils.reports.report_context import ReportContext
from utils.element.element_finder import ElementFinder
from utils.ui.capability_probe import CapabilityProbe
from utils.ui.form_utils import FormUtils
from utils.ui.waiter import Waiter

logger = get_logger("QueryPanel")


class QueryPanel:
    """查询面板语义中心。"""

    def __init__(
        self,
        page: Page,
        finder: ElementFinder,
        waiter: Waiter,
        form: FormUtils,
        probe: CapabilityProbe,
        report: Optional[ReportContext] = None,
    ) -> None:
        """
        初始化查询面板工具。

        Args:
            page: Playwright 页面对象。
            finder: 定位中心。
            waiter: 等待中心。
            form: 表单工具。
            probe: 能力探测器。
            report: 报告上下文。
        """
        self.page = page
        self.finder = finder
        self.waiter = waiter
        self.form = form
        self.probe = probe
        self.report = report

    def root(self) -> Locator:
        """获取查询面板根节点。"""
        return self.probe.locate_query_panel_root()

    def ensure_expanded(self) -> None:
        """确保查询面板展开。"""
        panel = self.root()
        toggle = panel.locator(".expand, .el-collapse-item__header").first
        if toggle.count() and "展开" in toggle.inner_text():
            toggle.click()

    def set(self, label: str, value: Any) -> Any:
        """
        设置查询字段值。

        Args:
            label: 字段标签。
            value: 输入值。

        Returns:
            实际填充值。
        """
        panel = self.root()
        actual = self.form.fill(panel, label, value, strict=False)
        if self.report:
            self.report.add_step("query_set", {"label": label, "value": actual})
        return actual

    def submit(self, button_text: str = "查询") -> None:
        """
        点击查询按钮。

        Args:
            button_text: 按钮文本。
        """
        panel = self.root()
        button = self.finder.button(button_text, root=panel)
        button.click()
        if self.report:
            self.report.add_step("query_submit", {"button": button_text})

    def reset(self, button_text: str = "重置") -> None:
        """点击重置按钮。"""
        panel = self.root()
        button = self.finder.button(button_text, root=panel)
        button.click()
        if self.report:
            self.report.add_step("query_reset", {"button": button_text})

    def get_query_titles(self) -> List[str]:
        """
        获取查询字段标签列表。

        Returns:
            字段标签列表。
        """
        panel = self.root()
        fields = self.form.extract_fields(panel)
        return [field.label for field in fields]


__all__ = ["QueryPanel"]
