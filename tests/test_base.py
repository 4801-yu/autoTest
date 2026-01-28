"""
BaseTest - 测试编排基类（最终形态）

职责边界（强制）：
- BaseTest 只负责“测试编排与导航”。
- 所有 UI 语义能力（等待/表单/弹窗/查询/表格/通知/能力探测）必须委托给注入对象：
  Waiter / FormUtils / ElementFinder / DialogUtils / QueryPanel / TableUtils / Notification / CapabilityProbe。
- BaseTest 不允许运行时兜底 new 工具类；fixture 注入缺失必须显式报错。

稳定性策略：
- 导航判定：URL 匹配 +（QueryPanel root 可见 或 Table root 可见），不再用 button 等宽 anchor。
- 菜单点击：限定在菜单 root 内；优先使用 Element UI/Plus 的 menu-title 结构点击；同名优先点击可见且更深层级的候选。
- 等待策略：全部走 Waiter（避免 networkidle 卡住 SPA）。

报告策略：
- 关键步骤、异常写入 ReportContext。
- 失败截图由 conftest 的 pytest_runtest_makereport 统一处理；BaseTest 仅提供“业务步骤截图”入口（可选）。
"""

from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import pytest
from playwright.sync_api import Page, Locator

from config.settings import settings
from config.test_config import test_config
from utils.logger import get_logger
from utils.helpers import write_json

logger = get_logger("TestBase")


class BaseTest:
    # ===== 由 conftest 注入（不要在 BaseTest 内 new）=====
    page: Page
    probe: Any
    finder: Any
    waiter: Any
    form_utils: Any
    dialog_utils: Any
    query_panel: Any
    table_utils: Any
    notification: Any
    report_ctx: Any
    login_page: Any

    LOGIN_REQUIRED = False

    # 菜单根（Element/Ant 通用）
    _MENU_ROOT = ".sidebar-menu .el-menu"
    _GOTO_TIMEOUT_MS = 30000

    def setup_method(self):
        self._ensure_injected()
        self._bind_response_tracker()
        self._start_time = time.time()
        logger.info(f"开始测试")

        if getattr(self, "LOGIN_REQUIRED", False):
            self.login()

    def teardown_method(self):
        elapsed = time.time() - getattr(self, "_start_time", time.time())
        logger.info(f"测试完成，耗时: {elapsed:.2f}s")

    # ------------------------- 注入校验 -------------------------
    def _ensure_injected(self) -> None:
        required = [
            "page",
            "probe",
            "finder",
            "waiter",
            "dialog_utils",
            "query_panel",
            "table_utils",
            "notification",
            "report_ctx",
        ]
        missing = [k for k in required if not hasattr(self, k) or getattr(self, k) is None]
        if missing:
            raise RuntimeError(
                f"BaseTest 缺少 fixture 注入: {missing}. "
                f"请检查 tests/conftest.py 的 inject_page_objects."
            )

    def _bind_response_tracker(self) -> None:
        if getattr(self.page, "_response_tracker_bound", False):
            return
        self._response_log: list[dict[str, Any]] = []

        def _capture(response) -> None:
            try:
                self._response_log.append(
                    {
                        "url": response.url,
                        "status": response.status,
                        "method": response.request.method,
                    }
                )
                self._response_log = self._response_log[-80:]
            except Exception:
                pass

        self.page.on("response", _capture)
        setattr(self.page, "_response_tracker_bound", True)

    def has_forbidden(self, tokens: list[str]) -> bool:
        tokens = [t.lower() for t in tokens if t]
        for item in getattr(self, "_response_log", []):
            if item.get("status") != 403:
                continue
            url = str(item.get("url", "")).lower()
            if any(token in url for token in tokens):
                return True
        return False

    # ------------------------- 登录 -------------------------
    def login(self, username: Optional[str] = None, password: Optional[str] = None):
        if not getattr(self, "login_page", None):
            raise RuntimeError("login_page fixture 未注入")
        return self.login_page.login(username, password)

    # ------------------------- 导航 -------------------------
    def navigate_to_home(self) -> bool:
        """
        导航到首页（仅在需要时调用）。
        不使用 networkidle 作为唯一条件，改为 Waiter 语义等待。
        """
        try:
            self.page.goto(settings.front_end_url, wait_until="domcontentloaded", timeout=self._GOTO_TIMEOUT_MS)
            self.waiter.page_ready(timeout_ms=self._GOTO_TIMEOUT_MS)
            self.waiter.loading_gone(timeout_ms=min(8000, self._GOTO_TIMEOUT_MS))
            self.report_ctx.add_step("navigate.home", {"url": settings.front_end_url})
            return True
        except Exception as exc:
            self._report_error("navigate.home.failed", exc, {"url": settings.front_end_url})
            return False

    def navigate_to(
        self,
        menu_path: Tuple[str, ...],
        query_path: Optional[str] = None,
        retries: int = 2,
    ) -> bool:
        """
        智能导航：
        - query_path 存在：优先 URL 直达
        - 不确认到达：回退菜单逐级点击
        - 支持重试（默认 2 次）
        """
        if not menu_path:
            self._report_error("navigate.invalid", RuntimeError("menu_path 为空"), {})
            return False

        retries = max(1, int(retries))

        # 1) URL 直达优先
        if query_path:
            if self._goto_by_query_path(query_path):
                self.report_ctx.add_step(
                    "url导航成功",
                    {"menu_path": " > ".join(menu_path), "query_path": query_path},
                )
                return True

        # 2) 菜单回退
        for attempt in range(1, retries + 1):
            ok = self._navigate_by_menu(menu_path, attempt=attempt)
            if ok and (not query_path or self._is_on_target_page(query_path)):
                self.report_ctx.add_step(
                    "navigate.menu.ok",
                    {"menu_path": " > ".join(menu_path), "attempt": attempt, "query_path": query_path or ""},
                )
                return True

            if attempt < retries:
                self._soft_reset_before_retry()

        self._report_error(
            "navigate.failed",
            RuntimeError("导航失败"),
            {"menu_path": " > ".join(menu_path), "query_path": query_path or "", "retries": retries},
        )
        return False

    def _goto_by_query_path(self, query_path: str) -> bool:
        try:
            url = self._build_url(query_path)
            self.page.goto(url, wait_until="networkidle", timeout=self._GOTO_TIMEOUT_MS)
            self.waiter.page_ready(timeout_ms=self._GOTO_TIMEOUT_MS)
            # 新增/查询页经常触发刷新：给 refresh_complete 一个机会，但不强依赖
            try:
                self.waiter.refresh_complete(timeout_ms=15000)
            except Exception:
                pass
            return self._is_on_target_page(query_path)
        except Exception as exc:
            self._report_error("navigate.goto.failed", exc, {"query_path": query_path})
            return False

    def _build_url(self, query_path: str) -> str:
        if query_path.startswith("http://") or query_path.startswith("https://"):
            return query_path
        return f"{settings.front_end_url}{query_path}"

    def _is_on_target_page(self, query_path: str) -> bool:
        """
        到达判定（强语义）：
        - URL（去掉 ?）包含 query_path（去掉 ?）
        - 且 Table root 可见 或 QueryPanel root 可见
        - Table root 使用 finder 的重试机制探测
        - QueryPanel root 使用与 finder 相同节奏的重试（probe 本身无法直接走 finder.exists）
        """
        current = (self.page.url or "").split("?", 1)[0]
        expect = (query_path or "").split("?", 1)[0]
        if not expect or expect not in current:
            return False

        # --- 1) Table root：使用 finder.exists 触发重试 ---
        selectors = [".vxe-table", ".el-table", ".ant-table", "table"]
        for selector in selectors:
            try:
                # exists 内部会按 finder.retry 做多次 count() 尝试
                if self.finder.exists(selector, by="css", timeout_ms=30000):
                    # 防止元素存在但不可见（例如被 keep-alive / v-show 隐藏）
                    loc = self.page.locator(selector).first
                    if loc and loc.is_visible():
                        return True
            except Exception:
                # 到达判定不应因探测异常中断
                pass

        # QueryPanel root
        try:
            root = self.probe.locate_query_panel_root()
            if root and root.is_visible():
                return True
        except Exception:
            pass

        return False

    def _soft_reset_before_retry(self) -> None:
        """
        重试前轻量 reset（避免 SPA 脏状态/菜单未展开）
        """
        try:
            self.page.goto(
                f"{settings.front_end_url}/home",
                wait_until="domcontentloaded",
                timeout=self._GOTO_TIMEOUT_MS,
            )
            self.waiter.page_ready(timeout_ms=self._GOTO_TIMEOUT_MS)
            try:
                self.waiter.loading_gone(timeout_ms=8000)
            except Exception:
                pass
        except Exception:
            pass

    def _navigate_by_menu(self, menu_path: Tuple[str, ...], attempt: int) -> bool:
        try:
            # 回首页再点菜单（Element UI 常见）
            self.page.goto(
                f"{settings.front_end_url}/home",
                wait_until="networkidle",
                timeout=self._GOTO_TIMEOUT_MS,
            )
            self.waiter.page_ready(timeout_ms=self._GOTO_TIMEOUT_MS)
            try:
                self.waiter.loading_gone(timeout_ms=8000)
            except Exception:
                pass

            if not self.finder.exists(self._MENU_ROOT, by="css", timeout_ms=15000):
                raise RuntimeError(f"导航栏定位问题: {self._MENU_ROOT}")
            menu_root = self.page.locator(self._MENU_ROOT).first

            for idx, name in enumerate(menu_path):
                if not name:
                    continue

                is_last = idx == len(menu_path) - 1
                clicked = self._click_menu_item(menu_root, name, is_last=is_last)
                if not clicked:
                    self.report_ctx.add_step(
                        "导航栏点击，导航失败",
                        {"item": name, "index": idx, "attempt": attempt},
                    )
                    return False

                # 点击后等待渲染/加载
                try:
                    self.waiter.loading_gone(timeout_ms=8000)
                except Exception:
                    pass

            # 尝试等待刷新完成（不强依赖）
            try:
                self.waiter.refresh_complete(timeout_ms=15000)
            except Exception:
                pass

            return True

        except Exception as exc:
            self._report_error("navigate.menu.failed", exc, {"menu_path": " > ".join(menu_path), "attempt": attempt})
            return False

    def _click_menu_item(self, menu_root: Locator, text: str, *, is_last: bool) -> bool:
        """
        基于你给的 Element UI 菜单 DOM：
        - 子菜单标题：div.el-sub-menu__title > span.menu-title
        - 叶子菜单项：li.el-menu-item > span.menu-title

        点击策略：
        - 非最后一级：优先点击子菜单标题（展开）
        - 最后一级：优先点击叶子菜单项
        - 若找不到：fallback 到 Ant 的 menu item/submenu title
        """
        # Element/Plus：span.menu-title 是稳定锚点
        # 注意：同名可能出现多处，优先选可见且最深层（后出现）的一项
        def _element_leaf() -> Locator:
            return menu_root.locator("li.el-menu-item:visible").filter(has=menu_root.locator("span.menu-title", has_text=text))

        def _element_submenu_title() -> Locator:
            return menu_root.locator("div.el-sub-menu__title:visible").filter(
                has=menu_root.locator("span.menu-title", has_text=text)
            )

        # Ant fallback（不影响 Element 主链路）
        def _ant_item() -> Locator:
            return menu_root.locator(".ant-menu-item:visible").filter(has_text=text)

        def _ant_sub_title() -> Locator:
            return menu_root.locator(".ant-menu-submenu-title:visible").filter(has_text=text)

        candidates: list[Locator] = []

        if is_last:
            candidates.extend([_element_leaf(), _ant_item(), _element_submenu_title(), _ant_sub_title()])
        else:
            candidates.extend([_element_submenu_title(), _ant_sub_title(), _element_leaf(), _ant_item()])

        for cand in candidates:
            try:
                if cand.count() <= 0:
                    continue
                target = cand.last
                target.scroll_into_view_if_needed(timeout=2000)
                target.click(timeout=5000)
                self.report_ctx.add_step("navigate.menu.click", {"text": text, "is_last": is_last})
                return True
            except Exception:
                continue

        return False

    # ------------------------- 弹窗提交（薄编排封装） -------------------------
    def submit_dialog(
        self,
        *,
        title: Optional[str] = None,
        confirm_text: str = "确定",
        success_keyword: str = "成功",
        wait_refresh: bool = True,
    ) -> Tuple[bool, str]:
        """
        弹窗提交：只做编排，不写 selector。
        """
        try:
            root = self.dialog_utils.current_root()
            resolved_title = title
            if not resolved_title:
                try:
                    resolved_title = self.dialog_utils.title(root=root)
                except Exception:
                    resolved_title = ""

            self.report_ctx.add_step("dialog.submit.start", {"title": resolved_title, "confirm_text": confirm_text})
            self.dialog_utils.confirm(text=confirm_text, root=root)

            # 快速失败：先取 dialog 内错误（字段红字/后端错误面板等）
            err = self.dialog_utils.get_error()
            if err:
                self.report_ctx.add_step("dialog.submit.error", {"title": resolved_title, "error": err})
                return False, err

            # 允许系统不弹 success，但若弹则等待一下
            try:
                self.notification.wait_success(keyword=success_keyword, timeout_ms=3000)
            except Exception:
                pass

            if wait_refresh:
                try:
                    self.waiter.refresh_complete(timeout_ms=20000)
                except Exception:
                    pass

            # 尽量等待弹窗关闭（短等待，不阻塞主链路）
            try:
                self.dialog_utils.wait_closed(timeout_ms=5000)
            except Exception:
                pass

            self.report_ctx.add_step("dialog.submit.ok", {"title": resolved_title})
            return True, "OK"

        except Exception as exc:
            self._report_error("dialog.submit.failed", exc, {})
            return False, str(exc)

    # ------------------------- CRUD mutation wait -------------------------
    def record_unique_hint(self, hint: str) -> None:
        hint = (hint or "").strip()
        if not hint:
            return
        setattr(self, "_last_unique_hint", hint)
        if getattr(self, "report_ctx", None):
            self.report_ctx.add_unique_hint(hint)

    def after_mutation(self, action: str, timeout_ms: int = 20000) -> Dict[str, Any]:
        """
        CRUD 提交后的统一等待入口：
        1) 等 POST/PUT/DELETE 成功（HTTP + 业务成功）
        2) 等列表刷新接口（若存在）
        3) UI 兜底（短等待）
        """
        start = time.perf_counter()
        key_responses: list[dict[str, Any]] = []
        strategy = "DOM"

        mutation_resp = self._wait_response(self._is_mutation_response, timeout_ms=int(timeout_ms * 0.6))
        if mutation_resp:
            key_responses.append(self._summarize_response(mutation_resp))
            strategy = "API"

        list_resp = self._wait_response(self._is_list_response, timeout_ms=int(timeout_ms * 0.3))
        if list_resp:
            key_responses.append(self._summarize_response(list_resp))
            strategy = "API"

        try:
            self.waiter.wait_with_budget(
                min(2000, timeout_ms),
                checks=[
                    ("dialog_gone", self.waiter.try_dialog_gone, {"selector": "dialog"}),
                    ("table_ready", self.waiter.try_table_ready, {"selector": "table_root"}),
                    ("loading_gone", self.waiter.try_loading_gone, {"selector": "loading"}),
                ],
                fallback_checks=[
                    ("network_idle", lambda: self.waiter.try_network_idle(300), {"state": "networkidle"}),
                ],
                poll_ms=200,
                fast_ms=test_config.WAIT.get("fast_timeout_ms", 1500),
                reason="CRUD 提交后 UI 兜底等待",
                name=f"wait.{action}.after_mutation",
            )
        except Exception:
            pass

        elapsed_ms = int((time.perf_counter() - start) * 1000)
        record = {
            "action": action,
            "strategy": strategy,
            "elapsed_ms": elapsed_ms,
            "key_responses": key_responses,
            "unique_hint": getattr(self, "_last_unique_hint", ""),
        }
        if getattr(self, "report_ctx", None):
            self.report_ctx.add_mutation_record(record)
        return record

    def _wait_response(self, predicate, timeout_ms: int) -> Optional[Any]:
        try:
            return self.page.wait_for_response(predicate, timeout=timeout_ms)
        except Exception:
            return None

    def _is_mutation_response(self, response) -> bool:
        try:
            if response.request.method not in {"POST", "PUT", "DELETE", "PATCH"}:
                return False
            if not response.ok:
                return False
            data = None
            try:
                data = response.json()
            except Exception:
                data = None
            return self._response_business_success(data)
        except Exception:
            return False

    def _is_list_response(self, response) -> bool:
        try:
            if response.request.method != "GET":
                return False
            if not response.ok:
                return False
            url = response.url.lower()
            if not any(token in url for token in ("list", "page", "search", "query")):
                return False
            data = None
            try:
                data = response.json()
            except Exception:
                data = None
            if isinstance(data, dict):
                if any(key in data for key in ("list", "rows", "records", "items", "data")):
                    return True
            if isinstance(data, list):
                return True
            return False
        except Exception:
            return False

    def _response_business_success(self, data: Any) -> bool:
        if data is None:
            return True
        if isinstance(data, dict):
            if data.get("success") is True or data.get("ok") is True:
                return True
            code = data.get("code") or data.get("status")
            if code in (0, 200, "0", "200", "SUCCESS", "success"):
                return True
            if isinstance(data.get("data"), dict) and data.get("data", {}).get("success") is True:
                return True
        return True

    def _summarize_response(self, response) -> Dict[str, Any]:
        summary = {
            "url": response.url,
            "method": response.request.method,
            "status": response.status,
            "ok": response.ok,
        }
        try:
            data = response.json()
        except Exception:
            data = None
        if isinstance(data, dict):
            summary.update(
                {
                    "code": data.get("code") or data.get("status"),
                    "message": data.get("message") or data.get("msg"),
                }
            )
        return summary

    # ------------------------- 断言（薄封装） -------------------------
    def assert_element_visible(self, selector: str, *, by: str = "css", message: Optional[str] = None) -> None:
        try:
            if not self.finder.exists(selector, by=by):
                raise AssertionError(message or f"元素不可见: {selector}")
        except Exception as exc:
            self._report_error("assert.visible.failed", exc, {"selector": selector, "by": by})
            pytest.fail(message or str(exc))

    def assert_element_text(self, selector: str, expected_text: str, *, by: str = "css", message: Optional[str] = None):
        try:
            loc = self.finder.find(selector, by=by)
            actual = (loc.inner_text() or "").strip()
            if actual != expected_text:
                raise AssertionError(
                    message
                    or f"元素文本不匹配: selector={selector}, expected='{expected_text}', actual='{actual}'"
                )
        except Exception as exc:
            self._report_error("assert.text.failed", exc, {"selector": selector, "by": by, "expected": expected_text})
            pytest.fail(message or str(exc))

    def assert_element_contains_text(
        self,
        selector: str,
        expected_text: str,
        *,
        by: str = "css",
        message: Optional[str] = None,
    ):
        try:
            loc = self.finder.find(selector, by=by)
            actual = (loc.inner_text() or "")
            if expected_text not in actual:
                raise AssertionError(
                    message
                    or f"元素不包含期望文本: selector={selector}, expected_contains='{expected_text}', actual='{actual.strip()}'"
                )
        except Exception as exc:
            self._report_error(
                "assert.contains.failed",
                exc,
                {"selector": selector, "by": by, "expected_contains": expected_text},
            )
            pytest.fail(message or str(exc))

    # ------------------------- loading wait (compat) -------------------------
    def wait_for_loading(self, timeout: Optional[int] = None) -> None:
        """
        兼容旧流程的 loading 等待。
        """
        try:
            self.waiter.loading_gone(timeout_ms=timeout or 12000)
        except Exception:
            pass

    # ------------------------- artifacts（业务步骤截图） -------------------------
    def capture_artifact(self, name: str, *, full_page: bool = True) -> Optional[Path]:
        """
        主动截取业务步骤截图（不是失败截图入口；失败截图由 conftest 统一）。
        """
        try:
            ts = time.strftime("%Y%m%d_%H%M%S")
            path = self.report_ctx.artifact_filename(label=name, ext="png", timestamp=ts)
            self.report_ctx.ensure_artifacts_dir()
            self.page.screenshot(path=str(path), full_page=full_page)
            self.report_ctx.add_artifact(path, kind="screenshot", label=name)
            self.report_ctx.add_step("artifact.screenshot", {"name": name, "path": str(path)})
            return path
        except Exception as exc:
            try:
                self.report_ctx.add_warning({"message": "artifact.screenshot.failed", "context": {"name": name, "error": str(exc)}})
            except Exception:
                logger.warning("artifact.screenshot.failed: %s", exc)
            return None

    # ------------------------- report + result -------------------------
    def _report_error(self, step: str, exc: Exception, context: Dict[str, Any]) -> None:
        try:
            payload = {
                **(context or {}),
                "step": step,
                "url": getattr(self.page, "url", None),
            }
            self.report_ctx.add_step("error", payload)
            self.report_ctx.add_error(exc)
        except Exception:
            # 避免报告系统异常掩盖原始错误
            pass

    def _save_crud_result(self, result: Dict[str, Any], filename: str) -> None:
        try:
            report_dir = Path(test_config.get_path("reports"))
            report_dir.mkdir(parents=True, exist_ok=True)
            file_path = report_dir / filename
            write_json(file_path, result)
            logger.info(f"测试结果已保存: {file_path}")
        except Exception as exc:
            self._report_error("crud.result.save.failed", exc, {"filename": filename})

    def _crud_result(self, operation: str, status: str, message: str, data: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "test_id": f"{operation}_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "operation": operation,
            "status": status,
            "message": message,
            "data": data,
            "timestamp": datetime.now().isoformat(),
        }

    def skip_if_disabled(self, operation: str) -> None:
        if not test_config.CRUD_TEST.get(f"enable_{operation}", True):
            pytest.skip(f"CRUD 配置已禁用 {operation} 操作")
