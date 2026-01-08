from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
import json

from utils.logger import get_logger
from config.settings import settings

logger = get_logger("PermissionLoader")


@dataclass
class PageSpec:
    # 你现有 smoke/baseTest 需要的核心字段
    menu_path: Tuple[str, ...]                 # ("基础数据", "基础资料", "客户列表", "客户列表")
    full_menu: str                              # "基础数据-基础资料-客户列表-客户列表"
    query_path: str                             # 取第一个“客户列表”的 path
    actions: List[str] = field(default_factory=list)         # ["查询", "新增", "编辑", ...]（按钮叶子名）
    api_map: Dict[str, str] = field(default_factory=dict)    # action_name -> action_path(接口)

    def has_action(self, *names: str) -> bool:
        s = set(self.actions)
        return any(n in s for n in names)

    def pick_action_path(self, action_contains: str) -> str:
        # 模糊包含匹配，便于 "批量删除" / "删除"
        for k, v in self.api_map.items():
            if action_contains in k:
                return v
        return ""


class PermissionLoader:
    """

    query_path 规则：取“当前页面节点 menuName 在路径中第一次出现的节点 path”
    （例如 full_menu=...-客户列表-客户列表，则取第一个客户列表的 path）
    """

    def __init__(self, file_name: str = "permission-tree.json", base_dir: Optional[Path] = None):
        base_dir = base_dir or (settings.RESOURCES_DIR / "trees")
        self.file_path = (base_dir / file_name).resolve()

    def _get_data(self) -> Optional[List[Dict[str, Any]]]:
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
        return not (n.get("children") or [])

    @staticmethod
    def _first_occurrence_path(
        stack: List[Tuple[str, str]],
        target_name: str,
        fallback_path: str,
    ) -> str:
        for name, path in stack:
            if name == target_name and path:
                return path
        return fallback_path or ""

    def collect_page_specs(self) -> List[PageSpec]:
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
                # 页面节点判定：children 全是叶子 => 按钮层
                if all(self._is_leaf(c) for c in children):
                    query_path = self._first_occurrence_path(
                        stack=new_stack,
                        target_name=name,
                        fallback_path=node_path,
                    )
                    if not query_path:
                        # 没有可用于直达的 path，也可保留页面（靠菜单点击），但你的 BaseTest 支持 query_path 可选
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
                                actions=list(dict.fromkeys(actions)),  # 去重保持顺序
                                api_map=api_map,
                            )
                        )

                # 继续递归
                for c in children:
                    if isinstance(c, dict):
                        dfs(c, new_stack)

        for root in data:
            if isinstance(root, dict):
                dfs(root, [])

        logger.info(f"解析得到页面数: {len(pages)}")
        return pages

    # 兼容你 GetTree 的旧接口：返回 (full_menu, query_path, action_path)
    def collect_menu_query_and_action(self, action_name: str = "all") -> List[Tuple[str, str, str]]:
        results: List[Tuple[str, str, str]] = []
        pages = self.collect_page_specs()

        for p in pages:
            action_path = ""
            if action_name == "all":
                # 给 smoke 用：优先“查询”，然后“新增”，再任意
                preferred = ["查询", "字典查询", "字典项查询", "新增", "编辑", "删除", "批量删除"]
                for key in preferred:
                    action_path = p.pick_action_path(key)
                    if action_path:
                        break
                if not action_path:
                    action_path = next(iter(p.api_map.values()), "")
            else:
                action_path = p.pick_action_path(action_name) or p.api_map.get(action_name, "")

            if action_path:
                results.append((p.full_menu, p.query_path, action_path))

        return results

