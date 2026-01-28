from __future__ import annotations

from typing import Any, Dict

from tests.test_base import BaseTest


class TestExport(BaseTest):
    """导出测试类"""

    def test_export_data(self):
        """测试导出数据（支持三种模式：直接下载/响应体/异步任务）。"""
        export_btn = self._find_button(["导出", "Export"])
        if not export_btn:
            return

        result = self._export_via_button(export_btn)
        self.report_ctx.add_step("export.result", result)

    def _export_via_button(self, btn) -> Dict[str, Any]:
        # 1) 直接下载
        try:
            with self.page.expect_download(timeout=8000) as download_info:
                btn.click()
            download = download_info.value
            path = self.report_ctx.artifact_filename("export_download", ext="xlsx")
            download.save_as(str(path))
            self.report_ctx.add_artifact(path, kind="download", label="export_download")
            return {"mode": "direct_download", "path": str(path)}
        except Exception:
            pass

        # 2) response body 文件
        try:
            btn.click()
            response = self.page.wait_for_response(
                lambda resp: resp.ok and "content-disposition" in resp.headers,
                timeout=8000,
            )
            content = response.body()
            path = self.report_ctx.artifact_filename("export_response", ext="bin")
            path.write_bytes(content)
            self.report_ctx.add_artifact(path, kind="response_body", label="export_response")
            return {"mode": "response_body", "path": str(path)}
        except Exception:
            pass

        # 3) 异步任务：taskId -> 轮询 -> 下载
        btn.click()
        response = self.page.wait_for_response(
            lambda resp: resp.ok and resp.request.method in {"POST", "GET"},
            timeout=8000,
        )
        payload = {}
        try:
            payload = response.json()
        except Exception:
            pass
        task_id = payload.get("taskId") or payload.get("data", {}).get("taskId")
        if not task_id:
            return {"mode": "unknown", "detail": "no taskId"}

        # 轮询任务状态
        status_url = f"{response.url.rstrip('/')}/{task_id}"
        for _ in range(10):
            resp = self.page.request.get(status_url)
            if not resp.ok:
                continue
            data = {}
            try:
                data = resp.json()
            except Exception:
                continue
            if data.get("status") in {"DONE", "SUCCESS"} or data.get("ready") is True:
                download_url = data.get("downloadUrl") or data.get("url")
                if download_url:
                    file_resp = self.page.request.get(download_url)
                    if file_resp.ok:
                        path = self.report_ctx.artifact_filename("export_async", ext="bin")
                        path.write_bytes(file_resp.body())
                        self.report_ctx.add_artifact(path, kind="async_download", label="export_async")
                        return {"mode": "async_task", "path": str(path), "task_id": task_id}
        return {"mode": "async_task", "task_id": task_id, "detail": "timeout"}
