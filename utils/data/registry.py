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
    """权限元数据访问入口（只读）。"""

    def __init__(self, registry: "DataRegistry") -> None:
        self._registry = registry

    def pages(self) -> List[PageSpec]:
        """返回 permission-tree 中解析出的所有页面。"""
        return self._registry._load_pages()

    def get(self, page_key: str) -> Optional[PageSpec]:
        """按 query_path/full_menu 查找页面描述。"""
        if not page_key:
            return None
        for page in self._registry._load_pages():
            if page.query_path == page_key or page.full_menu == page_key:
                return page
        return None


class _UniqueFacade:
    """唯一键字段访问入口（只读）。"""

    def __init__(self, registry: "DataRegistry") -> None:
        self._registry = registry

    def fields(self, page_key: str) -> List[str]:
        """返回唯一键字段（优先 rules，退化 keys，最后默认字段）。"""
        return self._registry._get_unique_fields(page_key)

    def candidates(self, page_key: str) -> List[List[str]]:
        """返回所有唯一键候选字段组合。"""
        return self._registry._get_unique_candidates(page_key)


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

    def reload(self) -> None:
        """强制清理缓存并重新加载 permission-tree 与 YAML。"""
        self.reset_cache()
        self._load_pages()
        self._load_unique_keys()
        self._load_unique_rules()

    def _load_pages(self) -> List[PageSpec]:
        """延迟加载并缓存页面列表。"""
        if self._permission_pages is None:
            self._permission_pages = self.permission_loader.collect_page_specs()
        return self._permission_pages

    def _unique_keys_path(self) -> Path:
        """unique_keys.yaml 的默认路径。"""
        return settings.RESOURCES_DIR / "pages" / "mappings" / "unique_keys.yaml"

    def _unique_rules_path(self) -> Path:
        """unique_rules.yaml 的默认路径。"""
        return settings.RESOURCES_DIR / "pages" / "mappings" / "unique_rules.yaml"

    def _ensure_unique_keys(self) -> None:
        """确保 unique_keys.yaml 存在（必要时生成）。"""
        path = self._unique_keys_path()
        needs_generate = not path.exists()
        if path.exists():
            try:
                if path.read_text(encoding="utf-8").strip().startswith("# TODO"):
                    needs_generate = True
            except Exception as exc:
                logger.error(f"读取 unique_keys.yaml 失败: {path}, err={exc}")
        if needs_generate:
            UniqueScanner(self.permission_loader).generate_unique_keys(path)

    def _ensure_unique_rules(self) -> None:
        """确保 unique_rules.yaml 存在（不存在则写入示例）。"""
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
            logger.error(f"写入 unique_rules 失败: {path}, err={exc}")

    def _load_unique_keys(self) -> Dict[str, Any]:
        """延迟加载 unique_keys.yaml。"""
        if self._unique_keys is None:
            self._ensure_unique_keys()
            self._unique_keys = mappings.read_unique_keys(self._unique_keys_path())
        return self._unique_keys

    def _load_unique_rules(self) -> Dict[str, Any]:
        """延迟加载 unique_rules.yaml。"""
        if self._unique_rules is None:
            self._ensure_unique_rules()
            self._unique_rules = mappings.read_unique_rules(self._unique_rules_path())
        return self._unique_rules

    def _get_unique_fields(self, page_key: str) -> List[str]:
        """获取唯一键字段（优先 rules，退化 keys，最后默认字段）。"""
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

    def _get_unique_candidates(self, page_key: str) -> List[List[str]]:
        """获取唯一键候选字段组合列表。"""
        if not page_key:
            return [list(DEFAULT_UNIQUE_FIELDS)]

        rules = self._load_unique_rules()
        for entry in rules.get("pages", []):
            if entry.get("page") == page_key:
                uniques = entry.get("unique") or []
                candidates = [u.get("fields") or [] for u in uniques if isinstance(u, dict)]
                candidates = [c for c in candidates if c]
                if candidates:
                    return candidates

        keys = self._load_unique_keys()
        for entry in keys.get("pages", []):
            if entry.get("page") == page_key:
                inferred = entry.get("inferred_fields") or []
                return [inferred] if inferred else [list(DEFAULT_UNIQUE_FIELDS)]

        return [list(DEFAULT_UNIQUE_FIELDS)]
