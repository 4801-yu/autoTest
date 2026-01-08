import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Iterable

from utils.logger import get_logger

logger = get_logger("GET_TREE_DATA")
file_path = Path(__file__).parent.parent / "resources" / "trees"


class GetTree:
    def __init__(self, file_name: str, _file_path: Path = file_path):
        self.file_path = _file_path
        self.file_name = file_name

    def _get_data(self) -> Optional[List[Dict[str, Any]]]:
        file_name = self.file_path / self.file_name
        try:
            with open(file_name, "r", encoding="utf-8") as file:
                return json.load(file)
        except FileNotFoundError:
            logger.error(f"File {file_name} not found.")
            return None

    def collect_menu_query_and_action(
        self,
        action_name: str = "all",
    ) -> List[Tuple[str, str, str]]:
        """
        返回：
        (完整menuName路径, query_path, action_path)

        query_path：取“当前页面节点 menuName 在路径中第一次出现的节点 path”
        例如 full_menu = 基础数据-基础资料-客户列表-客户列表
        则 query_path 取第一个“客户列表”的 path（而不是按钮“查询”的 path）
        """
        data = self._get_data()
        if not data:
            logger.error("No data found.")
            return []

        results: List[Tuple[str, str, str]] = []

        def is_leaf(n: Dict[str, Any]) -> bool:
            return not (n.get("children") or [])

        def first_occurrence_path(
            stack: List[Tuple[str, str]],
            target_name: str,
            fallback_path: str,
        ) -> str:
            """
            在 stack 中找到 target_name 第一次出现的 path；否则用 fallback_path
            """
            for name, path in stack:
                if name == target_name and path:
                    return path
            return fallback_path or ""

        def dfs(node: Dict[str, Any], stack: List[Tuple[str, str]]):
            name = (node.get("menuName") or "").strip()
            node_path = (node.get("path") or "").strip()
            children = node.get("children") or []

            new_stack = stack + ([(name, node_path)] if name else [])

            if children:
                # 按钮层：children 全是叶子
                if all(is_leaf(c) for c in children):
                    # 你要的 query_path：取“第一个同名菜单节点”的 path（例如第一个 客户列表）
                    query_path = first_occurrence_path(
                        stack=new_stack,
                        target_name=name,
                        fallback_path=node_path,
                    )
                    if not query_path:
                        return

                    # 行为按钮选择
                    if action_name == "all":
                        action_child = children[-1]
                    else:
                        action_child = next(
                            (
                                c
                                for c in children
                                if action_name in ((c.get("menuName") or "").strip())
                            ),
                            None,
                        )

                    action_path = (action_child.get("path") or "").strip() if action_child else ""
                    if action_path:
                        full_menu = "-".join([n for n, _ in new_stack if n])
                        results.append((full_menu, query_path, action_path))

                # 继续递归
                for c in children:
                    dfs(c, new_stack)

        for root in data:
            dfs(root, [])

        return results


if __name__ == '__main__':
    paths = GetTree("permission-tree.json").collect_menu_query_and_action()
    print(paths)
