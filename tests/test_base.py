"""
BaseTest - 测试基础类（依赖 pytest fixture）

核心优化点：
1) 导航策略：优先 query_path(URL) 直达；若未到目标页，再回退菜单点击并可重试。
2) 更稳健的“是否到达目标页”判定：URL + 页面锚点双校验。
3) _navigate_to_page 点击链路更健壮：可见性过滤、scroll into view、点击重试、等待加载。
4) 统一等待：wait_for_loading / wait_for_ready_anchor。
"""

import time
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, Tuple, List

import pytest
from playwright.sync_api import Page, Locator

from config.settings import settings
from config.test_config import test_config
from utils.logger import get_logger
from utils.ui import FormHandler, DialogUtils, TableUtils

logger = get_logger("TestBase")


class BaseTest:
    """测试基础类 - 所有测试类的基类"""

    # pytest fixture 注入
    page: Page
    finder: Any  # ElementFinder
    actions: Any  # ElementActions
    login_page: Any

    LOGIN_REQUIRED = False

    front_end_url = settings.front_end_url
    back_end_url = settings.back_end_url

    # --------- 可调常量（建议集中管理）---------
    _MENU_ROOT_SELECTOR = ".el-menu"
    _LOADING_MASK_SELECTOR = ".el-loading-mask, .vxe-loading"
    _READY_ANCHOR_SELECTOR = "button, .vxe-table, .el-table"
    _DEFAULT_GOTO_TIMEOUT_MS = 15000
    _DEFAULT_NAV_RETRIES = 2  # 菜单整链路重试次数（不是单次点击重试）

    def setup_method(self, method):
        """每个测试方法前的设置"""
        test_name = method.__name__
        self.start_time = time.time()
        logger.info(f"开始测试: {test_name}")

        # 登录系统（可选）
        if getattr(self, "LOGIN_REQUIRED", False):
            self.login()

    def teardown_method(self, method):
        """每个测试方法后的清理"""
        test_name = method.__name__
        elapsed = time.time() - self.start_time

        # 成功截图
        if test_config.SCREENSHOT.get("on_success", True):
            self._take_screenshot(test_name)

        logger.info(f"测试完成: {test_name}，耗时: {elapsed:.2f}s")

    # ---------------- 页面操作 ----------------
    def navigate_to_home(self) -> bool:
        """导航到首页"""
        try:
            self.page.goto(settings.front_end_url, wait_until="domcontentloaded")
            self.page.wait_for_load_state("networkidle")
            logger.info(f"已导航到首页: {settings.front_end_url}")
            return True
        except Exception as e:
            logger.error(f"导航到首页失败: {e}")
            return False

    def navigate_to(
        self,
        menu_path: Tuple[str, ...],
        query_path: Optional[str] = None,
        retries: Optional[int] = None,
    ) -> bool:
        """
        智能导航（兼容旧签名）：
        1) 若传 query_path：优先 URL 直达并校验；
        2) 若未到目标页：再走菜单点击链路（支持整链路重试）。
        """
        if not menu_path:
            logger.error("navigate_to: menu_path 为空")
            return False

        retries = self._DEFAULT_NAV_RETRIES if retries is None else max(1, int(retries))

        # 1) 优先 URL/查询 path
        if query_path:
            if self._goto_by_query_path(query_path):
                logger.info(f"已通过 query_path 直达: {query_path}")
                return True
            logger.warning(f"query_path 直达未确认到达，回退菜单导航: {query_path}")

        # 2) 回退菜单点击（整链路重试）
        for attempt in range(1, retries + 1):
            ok = self._navigate_to_page(menu_path)
            if ok:
                if not query_path or self._is_on_target_page(query_path):
                    logger.info(f"已导航到: {' > '.join(menu_path)}")
                    return True
                logger.warning(
                    f"菜单导航完成，但未确认到达 query_path，attempt={attempt}/{retries}"
                )

            # 重试前做一次轻量 reset，降低 SPA 脏状态影响
            if attempt < retries:
                self._soft_reset_before_retry()

        logger.error(f"导航失败: {' > '.join(menu_path)}")
        return False

    # ---------------- 登录 ----------------
    def login(self, username: str = None, password: str = None):
        """登录系统"""
        if not self.login_page:
            raise RuntimeError("login_page fixture 未注入")
        return self.login_page.login(username, password)

    # ---------------- 等待 ----------------
    def wait_for_loading(self, timeout: int = None):
        """等待页面 loading 消失"""
        timeout = timeout or test_config.TEST_CONFIG.get("wait_timeout", 5000)
        try:
            self.page.wait_for_selector(self._LOADING_MASK_SELECTOR, state="hidden", timeout=timeout)
        except Exception:
            pass
        self.page.wait_for_timeout(300)

    def wait_for_ready_anchor(self, timeout_ms: int = 10000):
        """等待页面关键锚点出现（表格/按钮等）"""
        self.wait_for_loading(timeout=min(timeout_ms, 5000))
        self.page.wait_for_selector(self._READY_ANCHOR_SELECTOR, timeout=timeout_ms)

    # ---------------- 断言 ----------------
    def assert_element_visible(self, selector: str, message: str = None):
        """断言元素可见"""
        if not self.finder.exists(selector):
            error_msg = message or f"元素 {selector} 不可见"
            pytest.fail(error_msg)

    def assert_element_text(self, selector: str, expected_text: str, message: str = None):
        """断言元素文本完全匹配"""
        actual_text = self.finder.get_text(selector)
        if actual_text != expected_text:
            error_msg = message or f"元素 {selector} 文本不匹配: 期望 '{expected_text}', 实际 '{actual_text}'"
            pytest.fail(error_msg)

    def assert_element_contains_text(self, selector: str, expected_text: str, message: str = None):
        """断言元素包含文本"""
        actual_text = self.finder.get_text(selector)
        if expected_text not in actual_text:
            error_msg = message or f"元素 {selector} 不包含文本 '{expected_text}', 实际 '{actual_text}'"
            pytest.fail(error_msg)

    # ---------------- 截图 ----------------
    def _take_screenshot(self, test_name: str):
        """截图"""
        try:
            screenshot_dir = settings.SCREENSHOTS_DIR
            screenshot_dir.mkdir(parents=True, exist_ok=True)
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            filename = f"{test_name}_{timestamp}.png"
            path = screenshot_dir / filename
            self.page.screenshot(path=str(path), full_page=True)
            logger.info(f"截图已保存: {path}")
        except Exception as e:
            logger.error(f"截图失败: {e}")

    # ---------------- 导航核心：URL 直达 + 菜单回退 ----------------
    def _goto_by_query_path(self, query_path: str) -> bool:
        """通过 query_path 直达页面，并校验是否到达。"""
        try:
            url = self._build_url(query_path)
            self.page.goto(url, wait_until="domcontentloaded", timeout=self._DEFAULT_GOTO_TIMEOUT_MS)
            # 网络稳定后再判定
            try:
                self.page.wait_for_load_state("networkidle", timeout=self._DEFAULT_GOTO_TIMEOUT_MS)
            except Exception:
                pass

            # 判定是否已到目标页
            return self._is_on_target_page(query_path)
        except Exception as e:
            logger.debug(f"_goto_by_query_path 失败: query_path={query_path}, err={e}")
            return False

    def _build_url(self, query_path: str) -> str:
        """允许 query_path 传完整 URL 或相对 path。"""
        if query_path.startswith("http://") or query_path.startswith("https://"):
            return query_path
        return f"{settings.front_end_url}{query_path}"

    def _is_on_target_page(self, query_path: str) -> bool:
        """
        判定是否到达目标页面：
        1) 当前 URL（去掉 ? 后）包含 query_path（去掉 ? 后）
        2) 页面 ready anchor 存在（按钮/表格）
        """
        try:
            current = (self.page.url or "").split("?")[0]
            expect = (query_path or "").split("?")[0]
            if not expect:
                return False

            if expect in current:
                # 进一步确认页面已渲染
                self.wait_for_ready_anchor(timeout_ms=8000)
                return True
            return False
        except Exception:
            return False

    def _soft_reset_before_retry(self):
        """整链路重试前的轻量 reset（降低 SPA 状态影响）"""
        try:
            self.page.goto(f"{settings.front_end_url}/home", wait_until="domcontentloaded")
            self.page.wait_for_timeout(500)
        except Exception:
            pass

    # ---------------- CRUD 复用方法 ----------------
    def _navigate_to_page(self, menu_path: Tuple[str, ...]) -> bool:
        """
        菜单点击导航（保留你现有语义，但增强稳定性）：
        - 先回到 /home
        - 等待菜单出现
        - 逐层点击 menuName（可见元素过滤 + scroll + click 重试）
        - 最终等待页面 ready anchor
        """
        try:
            logger.info(f"导航到页面: {' > '.join(menu_path)}")

            # 回到首页
            self.page.goto(f"{settings.front_end_url}/home", wait_until="domcontentloaded")
            self.page.wait_for_timeout(800)

            # 等待菜单加载
            self.page.wait_for_selector(self._MENU_ROOT_SELECTOR, timeout=10000)
            self.wait_for_loading(timeout=8000)

            # 按层级点击菜单
            for level, item in enumerate(menu_path):
                if not item:
                    continue
                if not self._click_menu_item(item=item, level=level):
                    logger.warning(f"无法点击菜单项: {item}")
                    return False

                # 层级间给一点渲染时间
                self.page.wait_for_timeout(200)
                self.wait_for_loading(timeout=5000)

            # 等待页面加载完成
            self.wait_for_ready_anchor(timeout_ms=10000)
            logger.info("页面导航成功")
            return True

        except Exception as e:
            logger.error(f"页面导航失败: {e}")
            return False

    def _click_menu_item(self, item: str, level: int, max_attempts: int = 3) -> bool:
        """
        点击单个菜单项：
        - 使用 get_by_text(exact=True) 找到所有匹配
        - 过滤可见项
        - 尽量点击最“靠后”的可见项（减少同名菜单干扰）
        - scroll into view + click 重试
        """
        for attempt in range(1, max_attempts + 1):
            try:
                candidates = self.page.get_by_text(item, exact=True).all()
                visible = [el for el in candidates if el.is_visible()]

                if not visible:
                    self.page.wait_for_timeout(250)
                    continue

                # 同名较多时，优先点击靠后的可见项（你原逻辑在 level>0 时也更偏向后者）:contentReference[oaicite:1]{index=1}
                target = visible[-1] if len(visible) > 1 else visible[0]

                try:
                    target.scroll_into_view_if_needed(timeout=1000)
                except Exception:
                    pass

                target.click(timeout=3000)
                return True

            except Exception as e:
                logger.debug(f"点击菜单项失败: item={item}, attempt={attempt}/{max_attempts}, err={e}")
                self.page.wait_for_timeout(400)

        return False

    # ---------------- UI Utils ----------------
    def _dialog_utils(self) -> DialogUtils:
        return DialogUtils(self.page, self.finder)

    def _table_utils(self) -> TableUtils:
        return TableUtils(self.page, self.finder)

    def _form_handler(self) -> FormHandler:
        return FormHandler(self.page, self.finder)

    # ---------------- 通用查找/提交 ----------------
    def _find_button(self, button_texts: List[str], in_dialog: bool = False) -> Optional[Locator]:
        """查找按钮（页面/弹窗）"""
        if in_dialog:
            dialog = self._dialog_utils().get_current_dialog()
            container: Any = dialog if dialog is not None else self.page
        else:
            container = self.page

        for text in button_texts:
            xpaths = [
                f"//button[.//span[normalize-space()='{text}']]",
                f"//button[normalize-space()='{text}']",
                f"//a[.//span[normalize-space()='{text}']]",
            ]
            for xpath in xpaths:
                try:
                    btn = container.locator(f"xpath={xpath}").first
                    if btn.count() > 0 and btn.is_visible() and btn.is_enabled():
                        return btn
                except Exception:
                    continue

            try:
                btn = container.get_by_text(text)
                if btn.count() > 0 and btn.first.is_visible():
                    return btn.first
            except Exception:
                continue

        return None

    def _check_success_notification(self) -> bool:
        """检查成功提示"""
        try:
            for selector in [".el-notification--success", ".el-message--success"]:
                if self.page.locator(selector).count() > 0:
                    return True
            return False
        except Exception:
            return False

    def _check_error_notification(self) -> Optional[str]:
        """检查错误提示"""
        try:
            error_selectors = [".el-notification--error", ".el-message--error", ".el-form-item__error"]
            for selector in error_selectors:
                for element in self.page.locator(selector).all():
                    if element.is_visible():
                        text = element.inner_text().strip()
                        if text:
                            return text
            return None
        except Exception:
            return None

    def _has_table_data(self) -> bool:
        """检查表格是否有数据"""
        if self._table_utils().get_table_data():
            return True

        row_selectors = [
            "//div[contains(@class,'vxe-table--body-wrapper')]//tr[contains(@class,'vxe-body--row')]",
            "//tbody//tr[td]",
            "//div[contains(@class,'el-table__body')]//tr",
        ]
        for selector in row_selectors:
            try:
                rows = self.page.locator(f"xpath={selector}").all()
                if any(r.is_visible() for r in rows):
                    return True
            except Exception:
                continue

        return False

    def _find_submit_button(self, dialog: Optional[Locator] = None) -> Optional[Locator]:
        """查找提交按钮"""
        submit_texts = ["确定", "确认", "保存", "提交", "创建", "添加", "更新", "OK", "Save", "Submit", "Update"]
        for text in submit_texts:
            btn = self._find_button([text], in_dialog=True)
            if btn:
                return btn

        try:
            dialog = dialog or self._dialog_utils().get_current_dialog()
            if dialog is not None:
                primary_btns = dialog.locator(".el-button--primary, .ant-btn-primary").all()
                for btn in primary_btns:
                    if btn.is_visible() and btn.is_enabled():
                        btn_text = btn.inner_text().strip()
                        if not any(cancel in btn_text for cancel in ["取消", "重置", "关闭"]):
                            return btn
        except Exception:
            pass

        return None

    def _submit_dialog(self) -> Tuple[bool, str]:
        """提交弹窗表单"""
        try:
            dialog = self._dialog_utils().get_current_dialog()
            submit_btn = self._find_submit_button(dialog=dialog)
            if not submit_btn:
                return False, "未找到提交按钮"

            submit_btn.click()
            self.page.wait_for_timeout(600)

            error_msg = self._check_error_notification()
            if error_msg:
                return False, f"提交失败: {error_msg}"

            dialogs = self.page.locator(".el-dialog:visible, .el-drawer:visible").all()
            if not dialogs or self._check_success_notification():
                return True, "提交成功"

            return True, "提交完成（无明确提示）"

        except Exception as e:
            return False, f"提交异常: {str(e)}"

    # ---------------- 结果与跳过 ----------------
    def _save_crud_result(self, result: Dict[str, Any], filename: str) -> None:
        """保存 CRUD 测试结果"""
        try:
            report_dir = Path(test_config.get_path("reports"))
            report_dir.mkdir(parents=True, exist_ok=True)

            file_path = report_dir / filename
            import json
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)

            logger.info(f"测试结果已保存: {file_path}")
        except Exception as e:
            logger.error(f"保存测试结果失败: {e}")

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
        """根据配置跳过 CRUD 操作"""
        if not test_config.CRUD_TEST.get(f"enable_{operation}", True):
            pytest.skip(f"CRUD 配置已禁用 {operation} 操作")
