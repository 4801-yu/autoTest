"""
UI工具模块 - 提供表单、表格、弹窗等UI操作工具
"""

from .form_utils import FormUtils, create_form_utils
from .form_handler import FormHandler, create_form_handler
from .table_utils import TableUtils, create_table_utils
from .dialog_utils import DialogUtils, create_dialog_utils
from .testing import (
    BaseCRUDTester,
    SmartCRUDTester,
    CreateTester,
    ReadTester,
    UpdateTester,
    DeleteTester,
    create_crud_tester,
    create_create_tester,
    create_read_tester,
    create_update_tester,
    create_delete_tester,
)

__all__ = [
    # 表单工具
    "FormUtils",
    "create_form_utils",
    "FormHandler",
    "create_form_handler",

    # 表格工具
    "TableUtils",
    "create_table_utils",

    # 弹窗工具
    "DialogUtils",
    "create_dialog_utils",

    # CRUD 测试工具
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
