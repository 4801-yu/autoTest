"""
模块职责:
    ElementFinder 是 UI 自动化的“定位中心”，负责稳定定位 Locator、重试以及诊断信息采集。

典型使用方式:
    finder = ElementFinder(page, probe, report)
    submit = finder.button("查询")
    dialog_root = finder.dialog()

常见失败原因与排查:
    - 选择器不稳定或页面尚未渲染完成
    - dialog 根节点被遮挡/隐藏导致可见性判断失败
    - 使用了错误的定位方式（css/xpath/text/role/placeholder/label）
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Literal, Optional
import time

from playwright.sync_api import Locator, Page, TimeoutError as PlaywrightTimeoutError

from utils.helpers import ElementNotFoundError
from utils.logger import get_logger
from utils.reports.report_context import ReportContext
from utils.ui.capability_probe import CapabilityProbe

logger = get_logger("ElementFinder")


@dataclass(frozen=True)
class RetryConfig:
    """重试配置。"""

    max_attempts: int = 3
    interval_ms: int = 300


class ElementFinder:
    """
    元素定位中心。

    负责:
        - 统一定位方式（css/xpath/text/role/placeholder/label）
        - 稳定重试与可见性检查
        - 失败时采集诊断信息并抛出统一异常
    """

    def __init__(
        self,
        page: Page,
        probe: CapabilityProbe,
        report: Optional[ReportContext] = None,
        default_timeout_ms: int = 30000,
        retry: Optional[RetryConfig] = None,
    ) -> None:
        """
        初始化 ElementFinder。

        Args:
            page: Playwright Page 实例。
            probe: CapabilityProbe，用于组件差异探测。
            report: ReportContext，可选的测试过程总线。
            default_timeout_ms: 默认超时时间（毫秒）。
            retry: 重试配置。

        示例:
            finder = ElementFinder(page, probe)
            finder.find(".el-table")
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
        稳定查找单个元素。

        Args:
            selector: 选择器/文本。
            by: 定位方式。
            root: 可选的根节点。
            timeout_ms: 超时时间（毫秒）。
            strict: 严格模式（匹配多个时是否报错）。

        Returns:
            Locator 对象。

        Raises:
            ElementNotFoundError: 未找到元素或定位失败。

        示例:
            finder.find(\"提交\", by=\"text\")
        """
        locator = self._retry_find(selector, by=by, root=root, timeout_ms=timeout_ms)
        if locator.count() == 0:
            raise self._not_found(selector, by=by, root=root)
        if strict and locator.count() > 1:
            logger.warning("找到多个匹配元素，使用第一个: %s=%s", by, selector)
        return locator.first

    def all(
        self,
        selector: str,
        *,
        by: Literal["css", "xpath", "text", "role", "placeholder", "label"] = "css",
        root: Optional[Locator] = None,
        timeout_ms: Optional[int] = None,
    ) -> List[Locator]:
        """
        查找多个元素。

        Args:
            selector: 选择器/文本。
            by: 定位方式。
            root: 可选根节点。
            timeout_ms: 超时时间（毫秒）。

        Returns:
            Locator 列表。

        Raises:
            ElementNotFoundError: 未找到元素。
        """
        locator = self._retry_find(selector, by=by, root=root, timeout_ms=timeout_ms)
        if locator.count() == 0:
            raise self._not_found(selector, by=by, root=root)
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
            selector: 选择器/文本。
            by: 定位方式。
            root: 可选根节点。
            timeout_ms: 超时时间。

        Returns:
            是否存在。
        """
        try:
            locator = self._retry_find(selector, by=by, root=root, timeout_ms=timeout_ms)
            return locator.count() > 0
        except ElementNotFoundError:
            return False

    def button(self, text: str, *, root: Optional[Locator] = None) -> Locator:
        """
        查找按钮元素。

        Args:
            text: 按钮文本。
            root: 可选根节点。

        Returns:
            按钮 Locator。

        Raises:
            ElementNotFoundError: 未找到按钮。
        """
        locator = self._create_locator(
            text, by="role", root=root, role_name="button", role_exact=True
        )
        if locator.count() == 0:
            locator = self._create_locator(
                f"//button[.//span[normalize-space()='{text}'] or normalize-space()='{text}']",
                by="xpath",
                root=root,
            )
        if locator.count() == 0:
            raise self._not_found(text, by="button", root=root)
        return locator.first

    def get_text(
        self,
        selector: str,
        *,
        by: Literal["css", "xpath", "text", "role", "placeholder", "label"] = "css",
        root: Optional[Locator] = None,
    ) -> str:
        """
        读取元素文本（辅助方法）。

        Args:
            selector: 选择器/文本。
            by: 定位方式。
            root: 可选根节点。

        Returns:
            文本内容。
        """
        locator = self.find(selector, by=by, root=root)
        return (locator.text_content() or "").strip()

    def dialog(self, title: Optional[str] = None) -> Locator:
        """
        定位弹窗根节点（只负责定位，不做操作）。

        Args:
            title: 弹窗标题（可选）。

        Returns:
            弹窗根节点 Locator。
        """
        dialog_selector = (
            ".el-dialog:visible, .el-overlay-dialog:visible, "
            ".el-message-box:visible, .overlay-message-box:visible, "
            "[role='dialog']:visible"
        )
        locator = self.page.locator(dialog_selector)
        if title:
            locator = locator.filter(has_text=title)
        return locator.first

    def diagnose(self, locator_or_selector: Any, *, by: str = "css") -> Dict[str, Any]:
        """
        统一诊断信息采集。

        Args:
            locator_or_selector: Locator 或 selector。
            by: 定位方式（当传入 selector 时使用）。

        Returns:
            诊断信息字典。
        """
        locator = (
            locator_or_selector
            if isinstance(locator_or_selector, Locator)
            else self._create_locator(locator_or_selector, by=by)
        )
        info: Dict[str, Any] = {
            "count": 0,
            "is_visible": False,
            "is_enabled": False,
            "bbox": None,
            "page_url": self.page.url,
        }
        try:
            info["count"] = locator.count()
            if info["count"] > 0:
                target = locator.first
                info["is_visible"] = target.is_visible()
                info["is_enabled"] = target.is_enabled()
                info["bbox"] = target.bounding_box()
                info["computed_style"] = self._computed_style(target)
        except Exception as exc:
            info["error"] = str(exc)
        return info

    def _retry_find(
        self,
        selector: str,
        *,
        by: str,
        root: Optional[Locator],
        timeout_ms: Optional[int],
    ) -> Locator:
        timeout_ms = timeout_ms or self.default_timeout_ms
        attempt = 0
        last_error: Optional[Exception] = None
        while attempt < self.retry.max_attempts:
            try:
                locator = self._create_locator(selector, by=by, root=root)
                if locator.count() > 0:
                    return locator
            except PlaywrightTimeoutError as exc:
                last_error = exc
            except Exception as exc:  # pragma: no cover - defensive
                last_error = exc
            attempt += 1
            time.sleep(self.retry.interval_ms / 1000)
        if last_error:
            logger.debug("定位失败: %s", last_error)
        raise self._not_found(selector, by=by, root=root)

    def _create_locator(
        self,
        selector: str,
        *,
        by: str,
        root: Optional[Locator] = None,
        role_name: Optional[str] = None,
        role_exact: bool = False,
    ) -> Locator:
        context = root or self.page
        by = by.lower()
        if by == "css":
            return context.locator(selector)
        if by == "xpath":
            return context.locator(f"xpath={selector}")
        if by == "text":
            return context.get_by_text(selector, exact=role_exact)
        if by == "placeholder":
            return context.get_by_placeholder(selector)
        if by == "role":
            return context.get_by_role(role_name or selector, name=selector, exact=role_exact)
        if by == "label":
            return context.get_by_label(selector)
        raise ValueError(f"不支持的定位方式: {by}")

    def _not_found(self, selector: str, *, by: str, root: Optional[Locator]) -> ElementNotFoundError:
        context = self.diagnose(selector, by="css") if selector else {}
        context.update(
            {
                "selector": selector,
                "by": by,
                "root_hint": str(root) if root else "",
                "last_step": "find",
            }
        )
        error = ElementNotFoundError(
            f"元素未找到: {by}='{selector}'",
            context=context,
            url=self.page.url,
            code="ELEMENT_NOT_FOUND",
        )
        if self.report:
            self.report.add_error(error)
        return error

    def _computed_style(self, locator: Locator) -> Dict[str, Any]:
        """尽力采集 computed style 作为诊断信息。"""
        try:
            return locator.evaluate(
                "(el) => {\n"
                "  const styles = window.getComputedStyle(el);\n"
                "  return {\n"
                "    display: styles.display,\n"
                "    visibility: styles.visibility,\n"
                "    opacity: styles.opacity,\n"
                "  };\n"
                "}"
            )
        except Exception:
            return {}
