"""
CRUD工具模块 - 提供增删改查操作的通用工具
"""
from .base_tester import BaseCRUDTester, SmartCRUDTester, create_crud_tester
from .create_tester import CreateTester, create_create_tester
from .read_tester import ReadTester, create_read_tester
from .update_tester import UpdateTester, create_update_tester
from .delete_tester import DeleteTester, create_delete_tester
from .form_handler import FormHandler, create_form_handler
from utils.data.data_generator import (
    DataGenerator,
    data_generator,
    generate_user_data,
    generate_product_data,
    generate_order_data,
    generate_random_data,
    generate_batch_data,
    mask_sensitive_data,
)
from utils.data.data_validator import (
    Validator,
    validator,
    validate,
    validate_dict,
    validate_form_data,
    add_custom_rule,
    get_validation_summary,
)

__all__ = [
    # 基础类
    'BaseCRUDTester',
    'SmartCRUDTester',
    # 测试器类
    'CreateTester',
    'ReadTester',
    'UpdateTester',
    'DeleteTester',
    # 工具类
    'FormHandler',
    'DataGenerator',
    'Validator',
    # 快捷函数
    'create_crud_tester',
    'create_create_tester',
    'create_read_tester',
    'create_update_tester',
    'create_delete_tester',
    'create_form_handler',
    # 数据生成器实例和函数
    'data_generator',
    'generate_user_data',
    'generate_product_data',
    'generate_order_data',
    'generate_random_data',
    'generate_batch_data',
    'mask_sensitive_data',
    # 验证器实例和函数
    'validator',
    'validate',
    'validate_dict',
    'validate_form_data',
    'add_custom_rule',
    'get_validation_summary',
]
