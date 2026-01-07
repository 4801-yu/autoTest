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

        action_name:
          - "all"      → 使用同层级最后一个子节点
          - 其他字符串 → 使用 menuName 包含 action_name 的按钮（如“编辑”“新增”）
        """
        data = self._get_data()
        if not data:
            logger.error("No data found.")
            return []

        results: List[Tuple[str, str, str]] = []

        def is_leaf(n: Dict[str, Any]) -> bool:
            return not (n.get("children") or [])

        def dfs(node: Dict[str, Any], menu_stack: List[str]):
            name = node.get("menuName", "") or ""
            children = node.get("children") or []
            current_stack = menu_stack + ([name] if name else [])

            if children:
                # 按钮层：children 全是叶子
                if all(is_leaf(c) for c in children):
                    # 同层级“查询”
                    query_child = next(
                        (c for c in children if c.get("menuName") == "查询"),
                        None,
                    )
                    if not query_child or not query_child.get("path"):
                        return

                    # ⭐ 行为按钮选择规则
                    if action_name == "all":
                        action_child = children[-1]
                    else:
                        action_child = next(
                            (
                                c
                                for c in children
                                if action_name in (c.get("menuName") or "")
                            ),
                            None,
                        )

                    if action_child and action_child.get("path"):
                        full_menu = "-".join([s for s in current_stack if s])
                        results.append(
                            (full_menu, query_child["path"], action_child["path"])
                        )

                # 继续递归（菜单层）
                for c in children:
                    dfs(c, current_stack)

        for root in data:
            dfs(root, [])

        return results


if __name__ == '__main__':
    paths = GetTree("permission-tree.json").collect_menu_query_and_action()
    print(paths)
