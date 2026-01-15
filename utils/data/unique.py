from __future__ import annotations

"""
unique_keys.yaml 生成器。

职责边界：
- 仅负责扫描 permission pages 并生成 unique_keys.yaml
- 不负责读取/缓存 YAML
"""

from pathlib import Path
from typing import Any, Dict, List

import yaml

from utils.data.permission import PermissionLoader
from utils.logger import get_logger

logger = get_logger("UniqueScanner")


class UniqueScanner:
    """根据 permission-tree 页面清单生成 unique_keys.yaml。"""

    def __init__(self, loader: PermissionLoader | None = None) -> None:
        """允许注入 PermissionLoader，便于测试。"""
        self.loader = loader or PermissionLoader()

    def _build_entries(self) -> List[Dict[str, Any]]:
        """构建 unique_keys.yaml 的 pages 条目。"""
        specs = self.loader.collect_page_specs()
        entries: List[Dict[str, Any]] = []
        default_fields = ["编码*", "单号*", "名称*"]

        for spec in specs:
            page_key = spec.query_path or spec.full_menu
            if not page_key:
                continue
            entries.append(
                {
                    "page": page_key,
                    "default": True,
                    "inferred_fields": default_fields,
                    "comment": "默认规则（编码/单号/名称），如需特殊请人工修改",
                }
            )
        return entries

    def generate_unique_keys(self, output_path: Path) -> Dict[str, Any]:
        """生成并写入 unique_keys.yaml。"""
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {"pages": self._build_entries()}
            output_path.write_text(
                yaml.safe_dump(payload, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )
            logger.info(f"已生成 unique_keys.yaml: {output_path}")
            return payload
        except Exception as exc:
            logger.error(f"生成 unique_keys.yaml 失败: {exc}")
            return {}
