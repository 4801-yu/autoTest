from __future__ import annotations

"""
DataRegistry：UI 自动化数据支撑层的统一入口。

职责边界：
- 缓存并提供页面权限元数据（permission-tree）
- 缓存并提供唯一键映射（unique_keys / unique_rules）
- 不包含任何 UI/Page/Locator 行为
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from config.settings import settings
from utils.data.permission import PageSpec, PermissionLoader
from utils.data.unique import UniqueScanner
from . import mappings
from utils.logger import get_logger

logger = get_logger("DataRegistry")

DEFAULT_UNIQUE_FIELDS = ["编码*", "单号*", "名称*"]


class _PermissionFacade:
    def __init__(self, registry: "DataRegistry") -> None:
        self._registry = registry

    def pages(self) -> List[PageSpec]:
        return self._registry._load_pages()

    def get(self, page_key: str) -> Optional[PageSpec]:
        if not page_key:
            return None
        for page in self._registry._load_pages():
            if page.query_path == page_key or page.full_menu == page_key:
                return page
        return None


class _UniqueFacade:
    def __init__(self, registry: "DataRegistry") -> None:
        self._registry = registry

    def fields(self, page_key: str) -> List[str]:
        return self._registry._get_unique_fields(page_key)


@dataclass
class DataRegistry:
    """
    UI 自动化数据支撑层唯一入口。

    - permission: pages/get
    - unique: fields
    """

    permission_loader: PermissionLoader = PermissionLoader()

    def __post_init__(self) -> None:
        self.permission = _PermissionFacade(self)
        self.unique = _UniqueFacade(self)
        self._permission_pages: Optional[List[PageSpec]] = None
        self._unique_keys: Optional[Dict[str, Any]] = None
        self._unique_rules: Optional[Dict[str, Any]] = None

    def reset_cache(self) -> None:
        """重置所有缓存（便于测试/调试）。"""
        self._permission_pages = None
        self._unique_keys = None
        self._unique_rules = None

    def _load_pages(self) -> List[PageSpec]:
        if self._permission_pages is None:
            self._permission_pages = self.permission_loader.collect_page_specs()
        return self._permission_pages

    def _unique_keys_path(self) -> Path:
        return settings.RESOURCES_DIR / "pages" / "mappings" / "unique_keys.yaml"

    def _unique_rules_path(self) -> Path:
        return settings.RESOURCES_DIR / "pages" / "mappings" / "unique_rules.yaml"

    def _ensure_unique_keys(self) -> None:
        path = self._unique_keys_path()
        needs_generate = not path.exists()
        if path.exists():
            try:
                if path.read_text(encoding="utf-8").strip().startswith("# TODO"):
                    needs_generate = True
            except Exception as exc:
                logger.error(f"读取 unique_keys.yaml 失败: {exc}")
        if needs_generate:
            UniqueScanner(self.permission_loader).generate_unique_keys(path)

    def _ensure_unique_rules(self) -> None:
        path = self._unique_rules_path()
        if path.exists():
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        sample = {
            "pages": [
                {
                    "page": "/customer/list",
                    "unique": [
                        {"fields": ["客户名称", "所属组织"], "mode": "normalize"},
                    ],
                }
            ]
        }
        try:
            path.write_text(yaml.safe_dump(sample, allow_unicode=True, sort_keys=False), encoding="utf-8")
        except Exception as exc:
            logger.error(f"写入 unique_rules 失败: {exc}")

    def _load_unique_keys(self) -> Dict[str, Any]:
        if self._unique_keys is None:
            self._ensure_unique_keys()
            self._unique_keys = mappings.read_unique_keys(self._unique_keys_path())
        return self._unique_keys

    def _load_unique_rules(self) -> Dict[str, Any]:
        if self._unique_rules is None:
            self._ensure_unique_rules()
            self._unique_rules = mappings.read_unique_rules(self._unique_rules_path())
        return self._unique_rules

    def _get_unique_fields(self, page_key: str) -> List[str]:
        if not page_key:
            return list(DEFAULT_UNIQUE_FIELDS)

        rules = self._load_unique_rules()
        for entry in rules.get("pages", []):
            if entry.get("page") == page_key:
                uniques = entry.get("unique") or []
                if uniques:
                    return uniques[0].get("fields") or []

        keys = self._load_unique_keys()
        for entry in keys.get("pages", []):
            if entry.get("page") == page_key:
                return entry.get("inferred_fields") or []

        return list(DEFAULT_UNIQUE_FIELDS)
