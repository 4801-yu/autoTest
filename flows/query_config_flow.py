"""查询配置业务流程。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from utils.logger import get_logger
from config.settings import settings

logger = get_logger("QueryConfigFlow")


class QueryConfigFlow:
    """查询配置业务流程。"""

    def __init__(self, page, finder, actions, base_test):
        self.page = page
        self.finder = finder
        self.actions = actions
        self.base_test = base_test

    def _find_button(self, labels: list[str]) -> Optional[Any]:
        return self.base_test._find_button(labels)

    def _export_backup(self, case_data: Dict[str, Any]) -> Optional[Path]:
        export_texts = case_data.get("export_button_texts") or ["导出", "导出配置", "备份"]
        btn = self._find_button(export_texts)
        assert btn is not None, f"未找到导出按钮: {export_texts}"

        export_path = settings.EXPORTS_DIR / "query_config_backup.json"
        export_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            with self.page.expect_download(timeout=10000) as dl_info:
                btn.click()
            download = dl_info.value
            download.save_as(str(export_path))
            return export_path
        except Exception as exc:
            logger.warning(f"导出下载未捕获，尝试直接点击: {exc}")
            btn.click()
            return None

    def _restore_backup(self, case_data: Dict[str, Any], backup: Optional[Path]) -> None:
        restore_texts = case_data.get("restore_button_texts") or ["恢复", "恢复默认", "导入"]
        btn = self._find_button(restore_texts)
        assert btn is not None, f"未找到恢复按钮: {restore_texts}"

        upload_selector = case_data.get("upload_selector")
        if upload_selector and backup and backup.exists():
            with self.page.expect_file_chooser(timeout=5000) as chooser_info:
                btn.click()
            chooser = chooser_info.value
            chooser.set_files(str(backup))
            return

        btn.click()

    def run(self, case_data: Dict[str, Any]) -> Dict[str, Any]:
        result = self.base_test._crud_result("query_config", "fail", "init", {"case": case_data})
        error: Optional[Exception] = None
        backup_path: Optional[Path] = None

        try:
            open_texts = case_data.get("open_button_texts") or ["查询配置", "配置", "字段配置"]
            btn = self._find_button(open_texts)
            assert btn is not None, f"未找到配置入口: {open_texts}"
            btn.click()

            self.base_test.wait_for_loading(timeout=8000)

            backup_path = self._export_backup(case_data)

            change_texts = case_data.get("change_button_texts") or ["启用", "禁用", "重置"]
            change_btn = self._find_button(change_texts)
            assert change_btn is not None, f"未找到配置变更按钮: {change_texts}"
            change_btn.click()

            save_texts = case_data.get("save_button_texts") or ["保存", "确定"]
            save_btn = self._find_button(save_texts)
            assert save_btn is not None, f"未找到保存按钮: {save_texts}"
            save_btn.click()

            self.base_test.wait_for_loading(timeout=12000)

            result = self.base_test._crud_result("query_config", "success", "配置变更成功", {
                "backup": str(backup_path) if backup_path else None,
            })
            return result

        except Exception as exc:
            error = exc
            result = self.base_test._crud_result("query_config", "fail", str(exc), {"backup": str(backup_path)})
            raise

        finally:
            try:
                if backup_path or case_data.get("upload_selector"):
                    self._restore_backup(case_data, backup_path)
                    self.base_test.wait_for_loading(timeout=12000)
            except Exception as cleanup_exc:
                logger.error(f"查询配置恢复失败: {cleanup_exc}")
                if error is None:
                    raise
