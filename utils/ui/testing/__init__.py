"""
UI 测试工具模块 - 提供 CRUD 测试能力
"""
from .base_tester import BaseCRUDTester, SmartCRUDTester, create_crud_tester
from .create_tester import CreateTester, create_create_tester
from .read_tester import ReadTester, create_read_tester
from .update_tester import UpdateTester, create_update_tester
from .delete_tester import DeleteTester, create_delete_tester

__all__ = [
    "BaseCRUDTester",
    "SmartCRUDTester",
    "CreateTester",
    "ReadTester",
    "UpdateTester",
    "DeleteTester",
    "create_crud_tester",
    "create_create_tester",
    "create_read_tester",
    "create_update_tester",
    "create_delete_tester",
]
