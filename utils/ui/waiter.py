from __future__ import annotations

from typing import Optional

from playwright.sync_api import Page

from utils.logger import get_logger

logger = get_logger("Waiter")


class Waiter:
    """
    统一等待策略：
    - 页面加载（loading mask / network idle）
    - 表格加载
    - 弹窗出现
    """

    LOADING_SELECTORS = [
        ".el-loading-mask",
        ".vxe-loading",
        ".vxe-table--loading",
        ".ant-spin",
    ]
    TABLE_SELECTORS = [
        ".el-table",
        ".vxe-table",
        "table",
        ".ant-table",
    ]
    DIALOG_SELECTORS = [
        ".el-dialog:visible",
        ".el-drawer:visible",
        ".vxe-modal--box:visible",
        ".ant-modal:visible",
        "[role='dialog']:visible",
    ]

    def __init__(self, page: Page):
        self.page = page

    def wait_for_page_loading(self, timeout: int = 5000) -> None:
        try:
            self.page.wait_for_load_state("domcontentloaded", timeout=timeout)
        except Exception:
            pass
        for selector in self.LOADING_SELECTORS:
            try:
                self.page.wait_for_selector(selector, state="hidden", timeout=timeout)
            except Exception:
                continue
        self.page.wait_for_timeout(200)

    def wait_for_table_loading(self, timeout: int = 10000) -> bool:
        try:
            self.page.wait_for_selector(", ".join(self.TABLE_SELECTORS), timeout=timeout)
            for selector in self.LOADING_SELECTORS:
                try:
                    self.page.wait_for_selector(selector, state="hidden", timeout=timeout)
                except Exception:
                    continue
            self.page.wait_for_timeout(200)
            return True
        except Exception as exc:
            logger.debug(f"等待表格加载失败: {exc}")
            return False

    def wait_for_dialog(self, timeout: int = 5000) -> bool:
        try:
            self.page.wait_for_selector(", ".join(self.DIALOG_SELECTORS), timeout=timeout)
            self.page.wait_for_timeout(200)
            return True
        except Exception as exc:
            logger.debug(f"等待弹窗失败: {exc}")
            return False
