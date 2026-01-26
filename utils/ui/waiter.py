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
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple
import time

from playwright.sync_api import Locator, Page

from utils.helpers import WaitTimeoutError
from utils.logger import get_logger
from utils.reports.report_context import ReportContext
from utils.ui.capability_probe import CapabilityProbe
from utils.element.element_finder import ElementFinder
from config.test_config import test_config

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
        name: str = "wait.until",
        detail: Optional[Dict[str, Any]] = None,
        fast_timeout_ms: Optional[int] = None,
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
        timeout_ms = max(int(timeout_ms), 0)
        interval_ms = max(int(interval_ms), 50)
        fast_timeout_ms = (
            max(int(fast_timeout_ms), 0)
            if fast_timeout_ms is not None
            else min(self._timeout("fast_timeout_ms", 1500), timeout_ms)
        )

        started_at = self._now_ts()
        start = time.perf_counter()
        deadline = start + (timeout_ms / 1000 if timeout_ms else 0)
        fast_deadline = start + (fast_timeout_ms / 1000 if fast_timeout_ms else 0)
        attempt = 0
        backoff = backoff or BackoffConfig()
        last_error = ""

        while True:
            now = time.perf_counter()
            if timeout_ms == 0 or now > deadline:
                break
            try:
                if condition():
                    self._record_wait(name, start, timeout_ms, "success", reason, detail, started_at=started_at)
                    return
            except Exception as exc:  # noqa: BLE001
                last_error = str(exc)
                logger.debug("等待条件检查失败: %s", exc)

            if now < fast_deadline:
                sleep_ms = interval_ms
            else:
                sleep_ms = min(int(interval_ms * (backoff.factor**attempt)), backoff.max_interval_ms)
                sleep_ms = max(0, sleep_ms + backoff.jitter_ms)
                attempt += 1
            time.sleep(sleep_ms / 1000)

        self._record_wait(name, start, timeout_ms, "timeout", reason, detail, error=last_error, started_at=started_at)
        error = WaitTimeoutError(
            f"等待超时: {reason}",
            code="WAIT_TIMEOUT",
            context={"reason": reason, "last_step": name, "detail": detail or {}, "last_error": last_error},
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
        started_at = self._now_ts()
        start = time.perf_counter()
        try:
            self.page.wait_for_load_state("networkidle", timeout=timeout_ms)
            self._record_wait(
                "wait.network_idle",
                start,
                timeout_ms,
                "success",
                "等待网络空闲",
                {"state": "networkidle"},
                started_at=started_at,
            )
        except Exception as exc:  # noqa: BLE001
            self._record_wait(
                "wait.network_idle",
                start,
                timeout_ms,
                "timeout",
                "等待网络空闲",
                {"state": "networkidle"},
                error=str(exc),
                started_at=started_at,
            )
            raise

    def page_ready(self, timeout_ms: int = 30000) -> None:
        """
        等待页面 DOMContentLoaded 并尽量清除 loading。

        Args:
            timeout_ms: 超时时间。
        """
        timeout_ms = self._timeout("page_ready_timeout_ms", timeout_ms)
        started_at = self._now_ts()
        start = time.perf_counter()
        fast_timeout = min(self._timeout("fast_timeout_ms", 1500), timeout_ms)
        detail = {"state": "domcontentloaded"}
        error_msg = ""
        try:
            self.page.wait_for_load_state("domcontentloaded", timeout=fast_timeout)
        except Exception as exc:  # noqa: BLE001
            error_msg = str(exc)
            remaining = max(timeout_ms - fast_timeout, 0)
            if remaining > 0:
                try:
                    self.page.wait_for_load_state("domcontentloaded", timeout=remaining)
                except Exception as exc2:  # noqa: BLE001
                    error_msg = str(exc2)
                    self._record_wait(
                        "wait.page_ready",
                        start,
                        timeout_ms,
                        "timeout",
                        "等待页面加载",
                        detail,
                        error=error_msg,
                        started_at=started_at,
                    )
                    error = WaitTimeoutError(
                        "等待页面加载超时",
                        code="PAGE_READY_TIMEOUT",
                        context={"reason": "等待页面加载", "detail": detail, "error": error_msg},
                        url=self.page.url,
                    )
                    if self.report:
                        self.report.add_error(error)
                    raise error from exc2
            else:
                self._record_wait(
                    "wait.page_ready",
                    start,
                    timeout_ms,
                    "timeout",
                    "等待页面加载",
                    detail,
                    error=error_msg,
                    started_at=started_at,
                )
                error = WaitTimeoutError(
                    "等待页面加载超时",
                    code="PAGE_READY_TIMEOUT",
                    context={"reason": "等待页面加载", "detail": detail, "error": error_msg},
                    url=self.page.url,
                )
                if self.report:
                    self.report.add_error(error)
                raise error from exc

        if self.probe.has_loading_mask():
            try:
                self.loading_gone(timeout_ms=self._timeout("loading_gone_timeout_ms", timeout_ms))
            except Exception:
                pass
        self._record_wait(
            "wait.page_ready",
            start,
            timeout_ms,
            "success",
            "等待页面加载",
            detail,
            started_at=started_at,
        )

    def loading_gone(self, timeout_ms: int = 30000) -> None:
        """
        等待 loading mask/spinner 消失。

        Args:
            timeout_ms: 超时时间。
        """
        timeout_ms = self._timeout("loading_gone_timeout_ms", timeout_ms)
        selectors = [
            ".el-loading-mask",
            ".vxe-loading",
            ".vxe-table--loading",
            ".ant-spin",
            ".el-skeleton",
        ]
        started_at = self._now_ts()
        start = time.perf_counter()

        def _loading_visible() -> bool:
            for selector in selectors:
                try:
                    if self.page.locator(selector).first.is_visible():
                        return True
                except Exception:
                    continue
            return False

        detail = {"selectors": selectors}
        try:
            if not _loading_visible():
                self._record_wait(
                    "wait.loading_gone",
                    start,
                    timeout_ms,
                    "success",
                    "等待 loading 消失",
                    detail,
                    started_at=started_at,
                )
                return
            self.until(
                lambda: not _loading_visible(),
                timeout_ms=timeout_ms,
                interval_ms=200,
                reason="等待 loading 消失",
                name="wait.loading_gone",
                detail=detail,
                fast_timeout_ms=self._timeout("fast_timeout_ms", 1500),
            )
        except WaitTimeoutError:
            raise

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

        timeout_ms = self._timeout("dialog_ready_timeout_ms", timeout_ms)
        self.until(
            lambda: _visible_dialogs().count() > 0,
            timeout_ms=timeout_ms,
            reason="等待弹窗出现",
            name="wait.dialog_ready",
            detail={"selector": "visible_dialogs"},
        )
        # 取最后一个可见弹窗作为“顶层”，通常对应最新打开或视觉最上层的弹窗。
        return _visible_dialogs().last

    def dialog_gone(self, timeout_ms: int = 30000) -> None:
        """
        等待弹窗关闭（无可见 dialog）。

        Args:
            timeout_ms: 超时时间。
        """
        timeout_ms = self._timeout("dialog_gone_timeout_ms", timeout_ms)

        def _no_visible_dialog() -> bool:
            selector = (
                ".el-dialog:visible, .el-overlay-dialog:visible, "
                ".el-message-box:visible, .overlay-message-box:visible, "
                ".ant-modal:visible, [role='dialog']:visible"
            )
            return self.page.locator(selector).count() == 0

        self.until(
            _no_visible_dialog,
            timeout_ms=timeout_ms,
            reason="等待弹窗关闭",
            name="wait.dialog_gone",
            detail={"selector": "visible_dialogs"},
        )

    def table_ready(self, timeout_ms: int = 30000) -> None:
        """
        等待表格渲染完成（vxe/非vxe）。

        Args:
            timeout_ms: 超时时间。
        """
        timeout_ms = self._timeout("table_ready_timeout_ms", timeout_ms)

        def _table_visible() -> bool:
            table_root = self.probe.locate_table_root()
            return table_root is not None and table_root.count() > 0 and table_root.first.is_visible()

        self.until(
            _table_visible,
            timeout_ms=timeout_ms,
            reason="等待表格渲染",
            name="wait.table_ready",
            detail={"selector": "table_root"},
        )
        try:
            self.loading_gone(timeout_ms=self._timeout("loading_gone_timeout_ms", timeout_ms))
        except Exception:
            pass

    def refresh_complete(self, timeout_ms: int = 30000) -> None:
        """
        用于提交后刷新完成的等待（网络 + 表格稳定）。

        Args:
            timeout_ms: 超时时间。
        """
        timeout_ms = self._timeout("refresh_timeout_ms", timeout_ms)
        started_at = self._now_ts()
        start = time.perf_counter()
        detail = {"scope": "table"}
        error_msg = ""
        has_table = False

        try:
            self.loading_gone(timeout_ms=min(timeout_ms, self._timeout("loading_gone_timeout_ms", 8000)))
        except Exception as exc:  # noqa: BLE001
            error_msg = str(exc)

        try:
            table_root = self.probe.locate_table_root()
            has_table = bool(table_root and table_root.count() > 0)
            detail["has_table"] = has_table
        except Exception:
            detail["has_table"] = False

        try:
            if has_table:
                self.table_ready(timeout_ms=timeout_ms)
            else:
                self.loading_gone(timeout_ms=min(timeout_ms, self._timeout("loading_gone_timeout_ms", 8000)))
        except Exception as exc:  # noqa: BLE001
            error_msg = str(exc)
            self._record_wait(
                "wait.refresh_complete",
                start,
                timeout_ms,
                "timeout",
                "等待刷新完成",
                detail,
                error=error_msg,
                started_at=started_at,
            )
            error = WaitTimeoutError(
                "等待刷新完成超时",
                code="REFRESH_TIMEOUT",
                context={"reason": "等待刷新完成", "detail": detail, "error": error_msg},
                url=self.page.url,
            )
            if self.report:
                self.report.add_error(error)
            raise error from exc

        self._record_wait(
            "wait.refresh_complete",
            start,
            timeout_ms,
            "success",
            "等待刷新完成",
            detail,
            started_at=started_at,
        )

    def wait_with_budget(
        self,
        budget_ms: int,
        *,
        checks: Sequence[Tuple[str, Callable[[], bool], Dict[str, Any] | None]],
        poll_ms: int = 200,
        fast_ms: Optional[int] = None,
        fallback_checks: Optional[Sequence[Tuple[str, Callable[[], bool], Dict[str, Any] | None]]] = None,
        reason: str = "",
        name: str = "wait.with_budget",
        detail: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """
        预算式等待：在 budget_ms 内轮询 checks，只要任一条件满足即返回 True。
        支持 fast_ms 内只跑主 checks，超过 fast_ms 后追加 fallback_checks。
        """
        budget_ms = max(int(budget_ms), 0)
        poll_ms = max(int(poll_ms), 50)
        fast_ms = max(int(fast_ms or self._timeout("fast_timeout_ms", 1500)), 0)
        detail = dict(detail or {})
        detail["checks"] = [name for name, _, _ in checks]
        if fallback_checks:
            detail["fallback_checks"] = [name for name, _, _ in fallback_checks]

        started_at = self._now_ts()
        start = time.perf_counter()
        deadline = start + (budget_ms / 1000 if budget_ms else 0)
        errors: Dict[str, str] = {}
        attempts = 0

        def _run(check_list: Iterable[Tuple[str, Callable[[], bool], Dict[str, Any] | None]]) -> Optional[str]:
            for check_name, fn, extra in check_list:
                try:
                    if fn():
                        if extra:
                            detail.setdefault("hit_detail", {}).update(extra)
                        return check_name
                except Exception as exc:  # noqa: BLE001
                    errors[check_name] = str(exc)
            return None

        while True:
            now = time.perf_counter()
            if budget_ms == 0 or now > deadline:
                break
            check_list: List[Tuple[str, Callable[[], bool], Dict[str, Any] | None]] = list(checks)
            if fallback_checks and (now - start) * 1000 >= fast_ms:
                check_list.extend(list(fallback_checks))
            hit = _run(check_list)
            attempts += 1
            if hit:
                detail["hit"] = hit
                detail["attempts"] = attempts
                self._record_wait(name, start, budget_ms, "success", reason, detail, started_at=started_at)
                return True
            time.sleep(poll_ms / 1000)

        detail["attempts"] = attempts
        if errors:
            detail["errors"] = errors
        self._record_wait(name, start, budget_ms, "timeout", reason, detail, error="budget_exhausted", started_at=started_at)
        return False

    def try_dialog_gone(self) -> bool:
        selector = (
            ".el-dialog:visible, .el-overlay-dialog:visible, "
            ".el-message-box:visible, .overlay-message-box:visible, "
            ".ant-modal:visible, [role='dialog']:visible"
        )
        try:
            return self.page.locator(selector).count() == 0
        except Exception:
            return False

    def try_table_ready(self) -> bool:
        try:
            table_root = self.probe.locate_table_root()
            return bool(table_root and table_root.count() > 0 and table_root.first.is_visible())
        except Exception:
            return False

    def try_loading_gone(self) -> bool:
        selectors = [
            ".el-loading-mask",
            ".vxe-loading",
            ".vxe-table--loading",
            ".ant-spin",
            ".el-skeleton",
        ]
        for selector in selectors:
            try:
                if self.page.locator(selector).first.is_visible():
                    return False
            except Exception:
                continue
        return True

    def try_network_idle(self, timeout_ms: int = 300) -> bool:
        try:
            self.page.wait_for_load_state("networkidle", timeout=timeout_ms)
            return True
        except Exception:
            return False

    def _timeout(self, key: str, fallback: int) -> int:
        return int(test_config.WAIT.get(key, fallback))

    def _record_wait(
        self,
        name: str,
        start: float,
        timeout_ms: int,
        result: str,
        reason: str,
        detail: Optional[Dict[str, Any]] = None,
        error: str = "",
        started_at: str = "",
    ) -> None:
        duration_ms = int((time.perf_counter() - start) * 1000)
        if self.report:
            self.report.add_wait_record(
                name,
                duration_ms=duration_ms,
                timeout_ms=int(timeout_ms),
                result=result,
                reason=reason,
                detail=detail or {},
                stage=getattr(self.report, "stage", ""),
                error=error,
                started_at=started_at or self._now_ts(),
                ended_at=self._now_ts(),
                url=getattr(self.page, "url", ""),
            )

    @staticmethod
    def _now_ts() -> str:
        return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
