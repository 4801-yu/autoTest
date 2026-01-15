from __future__ import annotations

"""
页面/权限元数据加载模块。

职责边界：
- 仅负责 permission-tree.json 的解析与 PageSpec 结构定义
- 不处理 unique keys/rules
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import json

from utils.logger import get_logger
from config.settings import settings

logger = get_logger("PermissionLoader")


@dataclass
class PageSpec:
    """页面元数据结构体（仅描述菜单与动作，不含 UI 操作）。"""
    menu_path: Tuple[str, ...]
    full_menu: str
    query_path: str
    actions: List[str] = field(default_factory=list)
    api_map: Dict[str, str] = field(default_factory=dict)

    def has_action(self, *names: str) -> bool:
        """判断是否包含任意动作名称。"""
        s = set(self.actions)
        return any(n in s for n in names)

    def pick_action_path(self, action_contains: str) -> str:
        """按动作名称包含匹配获取接口路径。"""
        for k, v in self.api_map.items():
            if action_contains in k:
                return v
        return ""


class PermissionLoader:
    """
    permission-tree.json 解析器。

    query_path 规则：取“当前页面节点 menuName 在路径中第一次出现的节点 path”。
    """

    def __init__(self, file_name: str = "permission-tree.json", base_dir: Optional[Path] = None):
        """初始化权限树加载器。"""
        base_dir = base_dir or (settings.RESOURCES_DIR / "trees")
        self.file_path = (base_dir / file_name).resolve()

    def _get_data(self) -> Optional[List[Dict[str, Any]]]:
        """读取 permission-tree.json 原始数据。"""
        if not self.file_path.exists():
            logger.error(f"permission-tree 不存在: {self.file_path}")
            return None
        try:
            with self.file_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, list):
                logger.error("permission-tree.json 顶层必须是 list")
                return None
            return data
        except Exception as e:
            logger.error(f"读取 permission-tree 失败: {self.file_path}, err={e}")
            return None

    @staticmethod
    def _is_leaf(n: Dict[str, Any]) -> bool:
        """判定是否为叶子节点。"""
        return not (n.get("children") or [])

    @staticmethod
    def _first_occurrence_path(
        stack: List[Tuple[str, str]],
        target_name: str,
        fallback_path: str,
    ) -> str:
        """获取某名称在路径中第一次出现的 path。"""
        for name, path in stack:
            if name == target_name and path:
                return path
        return fallback_path or ""

    def collect_page_specs(self) -> List[PageSpec]:
        """解析 permission-tree，返回页面元数据列表。"""
        data = self._get_data()
        if not data:
            return []

        pages: List[PageSpec] = []

        def dfs(node: Dict[str, Any], stack: List[Tuple[str, str]]):
            name = (node.get("menuName") or "").strip()
            node_path = (node.get("path") or "").strip()
            children = node.get("children") or []

            new_stack = stack + ([(name, node_path)] if name else [])

            if children:
                if all(self._is_leaf(c) for c in children):
                    query_path = self._first_occurrence_path(
                        stack=new_stack,
                        target_name=name,
                        fallback_path=node_path,
                    )
                    if not query_path:
                        query_path = ""

                    actions: List[str] = []
                    api_map: Dict[str, str] = {}
                    for c in children:
                        an = (c.get("menuName") or "").strip()
                        ap = (c.get("path") or "").strip()
                        if an:
                            actions.append(an)
                            if ap:
                                api_map[an] = ap

                    if actions:
                        menu_names = tuple([n for n, _ in new_stack if n])
                        full_menu = "-".join(menu_names)
                        pages.append(
                            PageSpec(
                                menu_path=menu_names,
                                full_menu=full_menu,
                                query_path=query_path,
                                actions=list(dict.fromkeys(actions)),
                                api_map=api_map,
                            )
                        )

                for c in children:
                    if isinstance(c, dict):
                        dfs(c, new_stack)

        for root in data:
            if isinstance(root, dict):
                dfs(root, [])

        logger.info(f"解析得到页面数: {len(pages)}")
        return pages

    def collect_menu_query_and_action(self, action_name: str = "all") -> List[Tuple[str, str, str]]:
        """兼容旧接口：返回 (full_menu, query_path, action_path)。"""
        results: List[Tuple[str, str, str]] = []
        pages = self.collect_page_specs()

        for p in pages:
            action_path = ""
            if action_name == "all":
                if p.actions:
                    last_action = p.actions[-1]
                    action_path = p.api_map.get(last_action, "")
            else:
                action_path = p.pick_action_path(action_name) or p.api_map.get(action_name, "")

            if action_path:
                results.append((p.full_menu, p.query_path, action_path))

        return results
