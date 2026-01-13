"""
模块职责:
    QueryPanel 是查询面板语义中心，负责定位查询区域、填充字段与提交/重置。

典型使用方式:
    panel = QueryPanel(page, finder, waiter, form, probe, report)
    panel.set("名称", "示例")
    panel.submit()

常见失败原因与排查:
    - 查询面板根节点识别失败（检查 CapabilityProbe.locate_query_panel_root）
    - 查询按钮文本与预期不一致
"""
from __future__ import annotations

from typing import Any, List, Optional

from playwright.sync_api import Locator, Page

from utils.helpers import ActionFailedError
from utils.logger import get_logger
from utils.reports.report_context import ReportContext
from utils.element.element_finder import ElementFinder
from utils.ui.capability_probe import CapabilityProbe
from utils.ui.form_utils import FormUtils
from utils.ui.waiter import Waiter

logger = get_logger("QueryPanel")


class QueryPanel:
    """
    查询面板操作中心。
    """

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
        初始化 QueryPanel。

        Args:
            page: Playwright Page 实例。
            finder: ElementFinder。
            waiter: Waiter。
            form: FormUtils。
            probe: CapabilityProbe。
            report: ReportContext。
        """
        self.page = page
        self.finder = finder
        self.waiter = waiter
        self.form = form
        self.probe = probe
        self.report = report

    def root(self) -> Locator:
        """
        获取查询面板根节点。

        Returns:
            Locator。
        """
        root = self.probe.locate_query_panel_root()
        if root is None:
            raise ActionFailedError(
                "未找到查询面板",
                code="QUERY_PANEL_NOT_FOUND",
                context={},
                url=self.page.url,
            )
        return root

    def ensure_expanded(self) -> None:
        """
        确保查询面板展开（如存在“展开/收起”按钮）。
        """
        root = self.root()
        toggle = root.locator("button:has-text('展开'), button:has-text('更多')")
        if toggle.count() > 0 and toggle.first.is_visible():
            toggle.first.click()

    def set(self, label: str, value: Any) -> Any:
        """
        设置查询字段。

        Args:
            label: 字段标签。
            value: 填充值。

        Returns:
            实际填充值。
        """
        return self.form.fill(self.root(), label, value, strict=False)

    def submit(self, button_text: str = "查询") -> None:
        """
        点击查询按钮。

        Args:
            button_text: 按钮文本。
        """
        button = self.finder.button(button_text, root=self.root())
        button.click()
        if self.report:
            self.report.add_step("query.submit", {"text": button_text})

    def reset(self, button_text: str = "重置") -> None:
        """
        点击重置按钮。

        Args:
            button_text: 按钮文本。
        """
        button = self.finder.button(button_text, root=self.root())
        button.click()
        if self.report:
            self.report.add_step("query.reset", {"text": button_text})

    def get_query_titles(self) -> List[str]:
        """
        获取查询字段标题列表。

        Returns:
            标签列表。
        """
        fields = self.form.extract_fields(self.root())
        return [field.label for field in fields]
