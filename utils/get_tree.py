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

    def _normalize_path(self, segments: Iterable[str]) -> Tuple[str, ...]:
        return tuple(segment for segment in segments if segment)

    def get_tree(self) -> List[Tuple[str, ...]]:
        data = self._get_data()
        if not data:
            logger.error("No data found.")
            return []

        paths: List[Tuple[str, ...]] = []

        def dfs(node: Dict[str, Any], current_path: List[str]):
            label = node.get("label", "")
            node_id = node.get("id", "")
            new_path = current_path + [label]

            if not node.get("children"):
                if "导出" in label and "export" not in node_id.lower():
                    logger.error(f"❌❌❌ 权限错误,id,node:{(node_id, label)}")
                    return

                if "导出" in label and "export" in node_id:
                    new_path = new_path[:-1] + [node_id]

                paths.append(self._normalize_path(new_path))
                return

            for child in node.get("children", []):
                dfs(child, new_path)

        for item in data:
            dfs(item, [])

        logger.info(f"页面的所有查询的路由为：{paths}")
        return paths

    def collect_query_relations(self, button: str = "all") -> List[Tuple[str, ...]]:
        """收集 '查询' 与同层级子节点的映射"""
        data = self._get_data()
        if not data:
            logger.error("No data found.")
            return []

        def collect_leaf_nodes(node: Dict[str, Any]) -> List[Dict[str, Any]]:
            children = node.get("children") or []
            if not children:
                return [node]
            leaves = []
            for child in children:
                leaves.extend(collect_leaf_nodes(child))
            return leaves

        def traverse_and_collect(nodes: List[Dict[str, Any]], parent_ids: List[str], parent_labels: List[str]):
            results = set()

            for item in nodes:
                current_label = item.get("label", "")
                current_id = item.get("id", "")
                children = item.get("children") or []

                if children:
                    query_id = None
                    for sibling in children:
                        if sibling.get("label") == "查询":
                            query_id = sibling.get("id")
                            break

                    if query_id:
                        for sibling in children:
                            sibling_label = sibling.get("label", "")
                            if sibling_label == "查询":
                                continue

                            match = (
                                (button == "all" and "查询" not in sibling_label)
                                or (button != "all" and button in sibling_label)
                            )
                            if not match:
                                continue

                            for leaf in collect_leaf_nodes(sibling):
                                leaf_id = leaf.get("id", "")
                                leaf_label = leaf.get("label", "")
                                full_path = parent_labels + [current_label, leaf_label]
                                result = (
                                    tuple([*parent_ids, current_id, query_id, leaf_id]),
                                    tuple(full_path),
                                )
                                results.add(result)

                    results.update(
                        traverse_and_collect(
                            children,
                            parent_ids + [current_id],
                            parent_labels + [current_label],
                        )
                    )

            return results

        relations = sorted(traverse_and_collect(data, [], []))
        logger.info(f"查询与子节点的对应关系：{relations}")
        return relations


if __name__ == '__main__':
    paths = GetTree("permission-tree.json").collect_query_relations("新增")
    print(paths)
