"""
数据验证器 - 验证数据的正确性和完整性
"""
import re
import json
from typing import Dict, List, Optional, Any, Tuple, Union
from datetime import datetime
from utils.logger import get_logger

logger = get_logger("Validator")


class Validator:
    """数据验证器 - 验证数据的正确性和完整性"""

    @staticmethod
    def validate_required(data: Dict[str, Any], required_fields: List[str]) -> Tuple[bool, str]:
        """
        验证必填字段

        Args:
            data: 数据字典
            required_fields: 必填字段列表

        Returns:
            (是否通过, 错误消息)
        """
        missing_fields = []

        for field in required_fields:
            if field not in data or data[field] is None or data[field] == "":
                missing_fields.append(field)

        if missing_fields:
            return False, f"缺少必填字段: {', '.join(missing_fields)}"

        return True, "必填字段验证通过"

    @staticmethod
    def validate_email(email: str) -> Tuple[bool, str]:
        """
        验证邮箱格式

        Args:
            email: 邮箱地址

        Returns:
            (是否有效, 错误消息)
        """
        if not email:
            return False, "邮箱不能为空"

        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'

        if re.match(pattern, email):
            return True, "邮箱格式正确"
        else:
            return False, "邮箱格式不正确"

    @staticmethod
    def validate_phone(phone: str) -> Tuple[bool, str]:
        """
        验证手机号格式

        Args:
            phone: 手机号

        Returns:
            (是否有效, 错误消息)
        """
        if not phone:
            return False, "手机号不能为空"

        pattern = r'^1[3-9]\d{9}$'

        if re.match(pattern, phone):
            return True, "手机号格式正确"
        else:
            return False, "手机号格式不正确"

    @staticmethod
    def validate_id_card(id_card: str) -> Tuple[bool, str]:
        """
        验证身份证号格式（简单验证）

        Args:
            id_card: 身份证号

        Returns:
            (是否有效, 错误消息)
        """
        if not id_card:
            return False, "身份证号不能为空"

        # 长度验证
        if len(id_card) not in [15, 18]:
            return False, "身份证号长度不正确"

        # 格式验证
        if len(id_card) == 15:
            pattern = r'^\d{15}$'
        else:
            pattern = r'^\d{17}[\dXx]$'

        if re.match(pattern, id_card):
            return True, "身份证号格式正确"
        else:
            return False, "身份证号格式不正确"

    @staticmethod
    def validate_date(date_str: str, date_format: str = "%Y-%m-%d") -> Tuple[bool, str]:
        """
        验证日期格式

        Args:
            date_str: 日期字符串
            date_format: 日期格式

        Returns:
            (是否有效, 错误消息)
        """
        if not date_str:
            return False, "日期不能为空"

        try:
            datetime.strptime(date_str, date_format)
            return True, "日期格式正确"
        except ValueError:
            return False, f"日期格式不正确，应为 {date_format}"

    @staticmethod
    def validate_number(value: Any, min_val: float = None, max_val: float = None) -> Tuple[bool, str]:
        """
        验证数字

        Args:
            value: 值
            min_val: 最小值
            max_val: 最大值

        Returns:
            (是否有效, 错误消息)
        """
        try:
            num = float(value)
        except (ValueError, TypeError):
            return False, "值不是有效的数字"

        if min_val is not None and num < min_val:
            return False, f"值不能小于 {min_val}"

        if max_val is not None and num > max_val:
            return False, f"值不能大于 {max_val}"

        return True, "数字验证通过"

    @staticmethod
    def validate_integer(value: Any, min_val: int = None, max_val: int = None) -> Tuple[bool, str]:
        """
        验证整数

        Args:
            value: 值
            min_val: 最小值
            max_val: 最大值

        Returns:
            (是否有效, 错误消息)
        """
        try:
            num = int(value)
        except (ValueError, TypeError):
            return False, "值不是有效的整数"

        if min_val is not None and num < min_val:
            return False, f"值不能小于 {min_val}"

        if max_val is not None and num > max_val:
            return False, f"值不能大于 {max_val}"

        return True, "整数验证通过"

    @staticmethod
    def validate_string(value: Any, min_len: int = None, max_len: int = None) -> Tuple[bool, str]:
        """
        验证字符串

        Args:
            value: 值
            min_len: 最小长度
            max_len: 最大长度

        Returns:
            (是否有效, 错误消息)
        """
        if value is None:
            return False, "字符串不能为空"

        str_value = str(value)

        if min_len is not None and len(str_value) < min_len:
            return False, f"字符串长度不能小于 {min_len}"

        if max_len is not None and len(str_value) > max_len:
            return False, f"字符串长度不能大于 {max_len}"

        return True, "字符串验证通过"

    @staticmethod
    def validate_regex(value: str, pattern: str) -> Tuple[bool, str]:
        """
        验证正则表达式

        Args:
            value: 值
            pattern: 正则表达式模式

        Returns:
            (是否有效, 错误消息)
        """
        if not value:
            return False, "值不能为空"

        if re.match(pattern, value):
            return True, "正则验证通过"
        else:
            return False, "值不符合指定格式"

    @staticmethod
    def validate_choices(value: Any, choices: List[Any]) -> Tuple[bool, str]:
        """
        验证值是否在可选范围内

        Args:
            value: 值
            choices: 可选值列表

        Returns:
            (是否有效, 错误消息)
        """
        if value not in choices:
            return False, f"值必须在 {choices} 中"

        return True, "选择验证通过"

    @staticmethod
    def validate_json(json_str: str) -> Tuple[bool, str]:
        """
        验证JSON格式

        Args:
            json_str: JSON字符串

        Returns:
            (是否有效, 错误消息)
        """
        if not json_str:
            return False, "JSON字符串不能为空"

        try:
            json.loads(json_str)
            return True, "JSON格式正确"
        except json.JSONDecodeError as e:
            return False, f"JSON格式不正确: {str(e)}"

    @staticmethod
    def validate_url(url: str) -> Tuple[bool, str]:
        """
        验证URL格式

        Args:
            url: URL字符串

        Returns:
            (是否有效, 错误消息)
        """
        if not url:
            return False, "URL不能为空"

        pattern = r'^(https?|ftp)://[^\s/$.?#].[^\s]*$'

        if re.match(pattern, url):
            return True, "URL格式正确"
        else:
            return False, "URL格式不正确"

    @staticmethod
    def validate_data(data: Dict[str, Any], rules: Dict[str, List[Tuple]]) -> Tuple[bool, List[str]]:
        """
        根据规则验证数据

        Args:
            data: 数据字典
            rules: 验证规则字典 {字段名: [(验证函数, 参数), ...]}

        Returns:
            (是否通过, 错误消息列表)
        """
        errors = []

        for field, field_rules in rules.items():
            value = data.get(field)

            for rule in field_rules:
                if isinstance(rule, tuple):
                    validator_func, validator_args = rule[0], rule[1:]

                    # 调用验证函数
                    if validator_args:
                        success, message = validator_func(value, *validator_args)
                    else:
                        success, message = validator_func(value)

                    if not success:
                        errors.append(f"{field}: {message}")
                        break
                else:
                    # 如果是单个验证函数
                    success, message = rule(value)
                    if not success:
                        errors.append(f"{field}: {message}")
                        break

        if errors:
            return False, errors
        else:
            return True, []

    @staticmethod
    def compare_data(actual: Dict[str, Any], expected: Dict[str, Any],
                     ignore_fields: List[str] = None) -> Tuple[bool, List[str]]:
        """
        比较实际数据与期望数据

        Args:
            actual: 实际数据
            expected: 期望数据
            ignore_fields: 忽略的字段列表

        Returns:
            (是否匹配, 差异列表)
        """
        differences = []

        if ignore_fields is None:
            ignore_fields = []

        # 检查期望的字段
        for field, expected_value in expected.items():
            if field in ignore_fields:
                continue

            if field not in actual:
                differences.append(f"字段 '{field}' 在实际数据中不存在")
                continue

            actual_value = actual[field]

            if actual_value != expected_value:
                differences.append(f"字段 '{field}' 不匹配: 实际值='{actual_value}', 期望值='{expected_value}'")

        # 检查是否有额外的字段
        for field in actual:
            if field not in expected and field not in ignore_fields:
                differences.append(f"字段 '{field}' 在期望数据中不存在，实际值='{actual[field]}'")

        if differences:
            return False, differences
        else:
            return True, []


# 创建全局实例
validator = Validator()

# 导出常用函数
validate_required = validator.validate_required
validate_email = validator.validate_email
validate_phone = validator.validate_phone
validate_id_card = validator.validate_id_card
validate_date = validator.validate_date
validate_number = validator.validate_number
validate_integer = validator.validate_integer
validate_string = validator.validate_string
validate_regex = validator.validate_regex
validate_choices = validator.validate_choices
validate_json = validator.validate_json
validate_url = validator.validate_url
validate_data = validator.validate_data
compare_data = validator.compare_data

if __name__ == "__main__":
    # 测试数据验证器
    print("测试数据验证器...")

    # 测试必填字段
    data = {"name": "测试", "age": 25}
    success, message = validate_required(data, ["name", "age", "email"])
    print(f"必填字段验证: {success}, {message}")

    # 测试邮箱
    success, message = validate_email("test@example.com")
    print(f"邮箱验证: {success}, {message}")

    success, message = validate_email("invalid-email")
    print(f"邮箱验证（无效）: {success}, {message}")

    # 测试手机号
    success, message = validate_phone("13800138000")
    print(f"手机号验证: {success}, {message}")

    # 测试身份证号
    success, message = validate_id_card("110101199001011234")
    print(f"身份证号验证: {success}, {message}")

    # 测试日期
    success, message = validate_date("2023-01-01")
    print(f"日期验证: {success}, {message}")

    # 测试数字
    success, message = validate_number(50, 0, 100)
    print(f"数字验证: {success}, {message}")

    # 测试整数
    success, message = validate_integer(25, 0, 100)
    print(f"整数验证: {success}, {message}")

    # 测试字符串
    success, message = validate_string("测试字符串", 1, 10)
    print(f"字符串验证: {success}, {message}")

    # 测试正则表达式
    success, message = validate_regex("ABC123", r'^[A-Z]{3}\d{3}$')
    print(f"正则验证: {success}, {message}")

    # 测试选择
    success, message = validate_choices("apple", ["apple", "banana", "orange"])
    print(f"选择验证: {success}, {message}")

    # 测试JSON
    success, message = validate_json('{"name": "test", "age": 25}')
    print(f"JSON验证: {success}, {message}")

    # 测试URL
    success, message = validate_url("https://www.example.com")
    print(f"URL验证: {success}, {message}")

    # 测试规则验证
    test_data = {
        "name": "测试用户",
        "email": "test@example.com",
        "age": 25,
        "phone": "13800138000",
    }

    test_rules = {
        "name": [(validate_string, 1, 50)],
        "email": [validate_email],
        "age": [(validate_integer, 0, 150)],
        "phone": [validate_phone],
    }

    success, errors = validate_data(test_data, test_rules)
    print(f"规则验证: {success}, {errors}")

    # 测试数据比较
    actual_data = {"name": "测试", "age": 25, "city": "北京"}
    expected_data = {"name": "测试", "age": 26, "country": "中国"}

    success, differences = compare_data(actual_data, expected_data, ["city"])
    print(f"数据比较: {success}, {differences}")

    print("测试完成")