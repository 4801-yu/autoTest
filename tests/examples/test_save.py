"""
新增功能测试（更新版）
"""
import time
import pytest
from tests.test_base import CRUDTest
from utils.crud.data_generator import generate_product_data
from utils.logger import get_logger

logger = get_logger("TestSave")


class TestSave(CRUDTest):
    """新增功能测试类"""

    # 测试配置
    LOGIN_REQUIRED = True

    def test_basic_create(self):
        """测试基本新增功能"""
        # 导航到产品管理页面
        self.navigate_to(("系统管理", "产品管理"))

        # 创建测试数据
        test_data = generate_product_data()

        # 执行创建测试
        result = self.test_create_operation(
            menu_path=("系统管理", "产品管理"),
            test_data=test_data
        )

        # 验证结果
        assert result[0] == "success"
        assert "成功" in result[1]

        logger.info(f"基本新增测试通过: {result[1]}")

    def test_create_with_validation(self):
        """测试带验证的新增功能"""
        # 导航到用户管理页面
        self.navigate_to(("系统管理", "用户管理"))

        # 创建无效数据（缺少必填字段）
        invalid_data = {
            "username": "test_user",
            # 缺少密码字段
        }

        # 点击新增按钮
        self.actions.click_button("新增")

        # 等待弹窗
        self.finder.wait_for_dialog()

        # 填充数据（不填必填字段）
        for field, value in invalid_data.items():
            self.actions.fill_field_by_label(field, value)

        # 尝试提交
        self.actions.click_button("确定")

        # 检查验证错误
        error_msg = self.finder.get_validation_error()
        assert error_msg, "应该显示验证错误"

        logger.info(f"验证错误测试通过: {error_msg}")

    def test_create_with_attachment(self):
        """测试带附件的新增功能"""
        # 导航到文档管理页面
        self.navigate_to(("文档管理", "文档列表"))

        # 点击新增按钮
        self.actions.click_button("新增")
        self.finder.wait_for_dialog()

        # 填充基本信息
        test_data = {
            "文档标题": f"测试文档_{int(time.time())}",
            "文档类型": "技术文档",
            "描述": "自动化测试创建的文档",
        }

        for field, value in test_data.items():
            self.actions.fill_field_by_label(field, value)

        # 上传附件
        from pathlib import Path
        test_file = Path(__file__).parent.parent / "data" / "test_files" / "test_document.txt"
        if test_file.exists():
            self.actions.upload_file("选择文件", str(test_file))

        # 提交
        self.actions.click_button("确定")

        # 检查结果
        success = self.finder.check_success_message()
        assert success, "带附件的文档创建应该成功"

        logger.info("带附件的新增测试通过")

    @pytest.mark.parametrize("data_type", ["user", "product", "order"])
    def test_create_multiple_types(self, data_type):
        """测试多种数据类型的创建"""
        # 根据数据类型导航到不同页面
        page_map = {
            "user": ("系统管理", "用户管理"),
            "product": ("系统管理", "产品管理"),
            "order": ("销售管理", "订单管理"),
        }

        menu_path = page_map.get(data_type)
        if not menu_path:
            pytest.skip(f"未知的数据类型: {data_type}")

        # 导航到页面
        self.navigate_to(menu_path)

        # 生成测试数据
        test_data = self.create_test_data(data_type)

        # 执行创建测试
        result = self.test_create_operation(menu_path, test_data)

        # 验证结果
        assert result[0] == "success"

        logger.info(f"{data_type}类型的新增测试通过")

    def test_create_duplicate_data(self):
        """测试重复数据创建"""
        # 导航到产品管理
        self.navigate_to(("系统管理", "产品管理"))

        # 创建第一个产品
        product_data = generate_product_data()
        result1 = self.test_create_operation(
            menu_path=("系统管理", "产品管理"),
            test_data=product_data
        )

        assert result1[0] == "success"

        # 尝试使用相同数据再次创建
        result2 = self.test_create_operation(
            menu_path=("系统管理", "产品管理"),
            test_data=product_data
        )

        # 检查是否返回错误（应该提示重复）
        if result2[0] == "success":
            logger.warning("重复数据创建未检测到，可能系统未做重复校验")
        else:
            logger.info("重复数据检测生效")

    def test_create_with_special_characters(self):
        """测试特殊字符输入"""
        # 导航到系统设置
        self.navigate_to(("系统管理", "系统设置"))

        # 点击新增配置
        self.actions.click_button("新增配置")
        self.finder.wait_for_dialog()

        # 测试各种特殊字符
        test_cases = [
            ("配置键", "test_key_特殊字符_测试"),
            ("配置值", "测试值!@#$%^&*()_+-=[]{}|;:,.<>?"),
            ("描述", "测试\n换行\r回车\t制表符\"引号'单引号"),
        ]

        for field, value in test_cases:
            self.actions.fill_field_by_label(field, value)

        # 提交
        self.actions.click_button("确定")

        # 检查结果
        success = self.finder.check_success_message()
        assert success, "特殊字符输入应该成功"

        logger.info("特殊字符输入测试通过")