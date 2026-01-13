"""
模块职责:
- 作为 UI 定位中心，统一负责 Locator 稳定定位、重试与诊断信息采集。
- 通过 CapabilityProbe 与 ReportContext 记录定位过程与失败上下文。

典型使用方式:
    probe = CapabilityProbe(page)
    report = get_report_context(request.node)
    finder = ElementFinder(page, probe, report=report)
    save_btn = finder.button("保存")
    save_btn.click()

常见失败原因与排查:
- 选择器错误或元素尚未渲染: 使用 diagnose() 查看 count/visible/url。
- 页面加载未完成: 使用 Waiter.page_ready 或 Waiter.loading_gone 等等待语义。
- 定位策略不匹配: 尝试调整 by 参数（css/xpath/text/role）。
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Literal, Union

from playwright.sync_api import Page, Locator, TimeoutError

from utils.helpers import ElementNotFoundError, UIAutomationError
from utils.logger import get_logger
from utils.ui.capability_probe import CapabilityProbe
from utils.reports.report_context import ReportContext

logger = get_logger("ElementFinder")


@dataclass
class RetryConfig:
    """定位重试配置。

    Args:
        max_attempts: 最大重试次数。
        interval_ms: 每次重试间隔（毫秒）。
    """

    max_attempts: int = 3
    interval_ms: int = 300


class ElementFinder:
    """定位中心：稳定定位 + 重试 + 诊断信息采集。"""

    def __init__(
        self,
        page: Page,
        probe: CapabilityProbe,
        report: Optional[ReportContext] = None,
        default_timeout_ms: int = 30000,
        retry: Optional[RetryConfig] = None,
    ) -> None:
        """
        初始化定位中心。

        Args:
            page: Playwright 页面对象。
            probe: 运行时能力探测器。
            report: 测试报告上下文，可用于记录诊断信息。
            default_timeout_ms: 默认超时时间（毫秒）。
            retry: 重试配置。

        Example:
            finder = ElementFinder(page, CapabilityProbe(page))
            finder.find(".el-button")
        """
        self.page = page
        self.probe = probe
        self.report = report
        self.default_timeout_ms = default_timeout_ms
        self.retry = retry or RetryConfig()

    def find(
        self,
        selector: str,
        *,
        by: Literal["css", "xpath", "text", "role", "placeholder", "label"] = "css",
        root: Optional[Locator] = None,
        timeout_ms: Optional[int] = None,
        strict: bool = True,
    ) -> Locator:
        """
        稳定定位单个元素。

        Args:
            selector: 选择器或文本。
            by: 定位策略。
            root: 可选根节点。
            timeout_ms: 超时时间（毫秒）。
            strict: 是否要求唯一元素。

        Returns:
            Locator 对象。

        Raises:
            ElementNotFoundError: 未找到元素或不满足 strict 条件。

        Example:
            finder.find("保存", by="text")
        """
        timeout = timeout_ms or self.default_timeout_ms
        last_error: Optional[Exception] = None
        for attempt in range(1, self.retry.max_attempts + 1):
            locator = self._create_locator(selector, by=by, root=root)
            try:
                locator.wait_for(state="attached", timeout=timeout)
            except TimeoutError as exc:
                last_error = exc
            else:
                count = locator.count()
                if count == 0:
                    last_error = ElementNotFoundError(
                        f"元素未找到: {by}='{selector}'",
                        code="ELEMENT_NOT_FOUND",
                        context=self._diagnose_context(locator, selector=selector, root=root),
                        url=self.page.url,
                    )
                elif strict and count > 1:
                    last_error = ElementNotFoundError(
                        f"元素匹配过多: {by}='{selector}', count={count}",
                        code="ELEMENT_NOT_FOUND",
                        context=self._diagnose_context(locator, selector=selector, root=root),
                        url=self.page.url,
                    )
                else:
                    return locator.first
            logger.debug("定位失败，准备重试", extra={"attempt": attempt, "selector": selector})
            time.sleep(self.retry.interval_ms / 1000)
        raise self._raise_not_found(selector, by, root, last_error)

    def all(
        self,
        selector: str,
        *,
        by: Literal["css", "xpath", "text", "role", "placeholder", "label"] = "css",
        root: Optional[Locator] = None,
        timeout_ms: Optional[int] = None,
    ) -> List[Locator]:
        """
        定位全部元素。

        Args:
            selector: 选择器或文本。
            by: 定位策略。
            root: 可选根节点。
            timeout_ms: 超时时间（毫秒）。

        Returns:
            Locator 列表。

        Raises:
            ElementNotFoundError: 未找到任何元素。

        Example:
            finder.all(".el-table__row")
        """
        locator = self._create_locator(selector, by=by, root=root)
        timeout = timeout_ms or self.default_timeout_ms
        try:
            locator.first.wait_for(state="attached", timeout=timeout)
        except TimeoutError as exc:
            raise self._raise_not_found(selector, by, root, exc) from exc
        if locator.count() == 0:
            raise self._raise_not_found(selector, by, root, None)
        return locator.all()

    def exists(
        self,
        selector: str,
        *,
        by: Literal["css", "xpath", "text", "role", "placeholder", "label"] = "css",
        root: Optional[Locator] = None,
        timeout_ms: int = 1500,
    ) -> bool:
        """
        判断元素是否存在。

        Args:
            selector: 选择器或文本。
            by: 定位策略。
            root: 可选根节点。
            timeout_ms: 超时时间（毫秒）。

        Returns:
            是否存在。

        Example:
            if finder.exists(".el-dialog"):
                ...
        """
        locator = self._create_locator(selector, by=by, root=root)
        try:
            locator.first.wait_for(state="attached", timeout=timeout_ms)
            return locator.count() > 0
        except TimeoutError:
            return False

    def button(self, text: str, *, root: Optional[Locator] = None) -> Locator:
        """
        定位按钮（基于角色 + 文本）。

        Args:
            text: 按钮文本。
            root: 可选根节点。

        Returns:
            按钮 Locator。

        Raises:
            ElementNotFoundError: 未找到按钮。

        Example:
            finder.button("确定").click()
        """
        locator = self._create_locator(text, by="role", root=root, role_name=text)
        if locator.count() == 0:
            locator = self._create_locator(f"button:has-text('{text}')", by="css", root=root)
        if locator.count() == 0:
            raise self._raise_not_found(text, "button", root, None)
        return locator.first

    def dialog(self, title: Optional[str] = None) -> Locator:
        """
        定位当前对话框根节点（仅定位，不执行操作）。

        Args:
            title: 可选标题文本。

        Returns:
            对话框根节点 Locator。

        Raises:
            ElementNotFoundError: 未找到对话框。

        Example:
            dialog_root = finder.dialog("新增")
        """
        root = self._create_locator(".el-dialog, .el-overlay-dialog, .el-message-box, .el-overlay-message-box")
        if title:
            root = root.filter(has=self.page.get_by_text(title))
        if root.count() == 0:
            raise self._raise_not_found(title or "dialog", "dialog", None, None)
        return root.first

    def diagnose(self, locator_or_selector: Union[str, Locator], *, by: str = "css") -> Dict[str, Any]:
        """
        采集元素诊断信息。

        Args:
            locator_or_selector: Locator 或选择器。
            by: 当传入选择器时的定位方式。

        Returns:
            诊断信息字典。

        Example:
            info = finder.diagnose(".el-table")
        """
        if isinstance(locator_or_selector, Locator):
            locator = locator_or_selector
            selector = None
        else:
            selector = locator_or_selector
            locator = self._create_locator(selector, by=by)
        return self._diagnose_context(locator, selector=selector, root=None)

    def _create_locator(
        self,
        selector: str,
        *,
        by: str,
        root: Optional[Locator] = None,
        role_name: Optional[str] = None,
    ) -> Locator:
        """根据策略创建 Locator。"""
        scope = root or self.page
        by = by.lower()
        if by == "css":
            return scope.locator(selector)
        if by == "xpath":
            return scope.locator(f"xpath={selector}")
        if by == "text":
            return scope.get_by_text(selector, exact=False)
        if by == "role":
            return scope.get_by_role("button", name=role_name or selector)
        if by == "placeholder":
            return scope.get_by_placeholder(selector)
        if by == "label":
            return scope.get_by_label(selector)
        raise ValueError(f"不支持的定位方式: {by}")

    def _diagnose_context(
        self, locator: Locator, *, selector: Optional[str], root: Optional[Locator]
    ) -> Dict[str, Any]:
        """采集诊断上下文。"""
        context: Dict[str, Any] = {
            "selector": selector,
            "root_hint": str(root) if root else None,
            "count": locator.count(),
            "is_visible": locator.first.is_visible() if locator.count() else False,
            "is_enabled": locator.first.is_enabled() if locator.count() else False,
            "bbox": locator.first.bounding_box() if locator.count() else None,
            "computed_style": None,
            "page_url": self.page.url,
            "last_step": "element_finder",
        }
        if locator.count() > 0:
            try:
                context["computed_style"] = locator.first.evaluate(
                    """
                    (node) => {
                        const style = window.getComputedStyle(node);
                        return {
                            display: style.display,
                            visibility: style.visibility,
                            opacity: style.opacity,
                        };
                    }
                    """
                )
            except Exception:
                context["computed_style"] = None
        return context

    def _raise_not_found(
        self,
        selector: Optional[str],
        by: str,
        root: Optional[Locator],
        last_error: Optional[Exception],
    ) -> ElementNotFoundError:
        """统一抛出定位失败异常，并写入 report。"""
        locator = self._create_locator(selector or "", by="css", root=root) if selector else self.page.locator(":scope")
        context = self._diagnose_context(locator, selector=selector, root=root)
        error = ElementNotFoundError(
            f"元素未找到: {by}='{selector}'",
            code="ELEMENT_NOT_FOUND",
            context=context,
            url=self.page.url,
        )
        if self.report:
            self.report.add_error(error)
        if last_error and isinstance(last_error, UIAutomationError):
            return last_error
        return error


__all__ = ["ElementFinder", "RetryConfig"]
