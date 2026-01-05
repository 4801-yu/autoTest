"""
数据验证器 - 验证各种数据格式和规则
"""
import re
import json
from typing import Dict, Any, List, Tuple, Optional, Union, Callable
from datetime import datetime
from utils.logger import get_logger
from config.data_config import data_config

logger = get_logger("Validator")

class Validator:
    """数据验证器 - 验证各种数据格式和规则"""

    def __init__(self):
        self.validation_rules = self._load_validation_rules()

    def _load_validation_rules(self) -> Dict[str, Dict]:
        """加载验证规则"""
        rules = {
            # 必填字段验证
            "required": {
                "validate": lambda value: value is not None and str(value).strip() != "",
                "message": "该字段为必填项",
            },

            # 邮箱验证
            "email": {
                "validate": self._validate_email,
                "message": "邮箱格式不正确",
            },

            # 手机号验证
            "phone": {
                "validate": self._validate_phone,
                "message": "手机号格式不正确",
            },

            # URL验证
            "url": {
                "validate": self._validate_url,
                "message": "URL格式不正确",
            },

            # 数字验证
            "number": {
                "validate": self._validate_number,
                "message": "必须为数字",
            },

            # 整数验证
            "integer": {
                "validate": self._validate_integer,
                "message": "必须为整数",
            },

            # 浮点数验证
            "float": {
                "validate": self._validate_float,
                "message": "必须为浮点数",
            },

            # 日期验证
            "date": {
                "validate": self._validate_date,
                "message": "日期格式不正确，应为 YYYY-MM-DD",
            },

            # 日期时间验证
            "datetime": {
                "validate": self._validate_datetime,
                "message": "日期时间格式不正确，应为 YYYY-MM-DD HH:MM:SS",
            },

            # JSON验证
            "json": {
                "validate": self._validate_json,
                "message": "JSON格式不正确",
            },

            # 最小长度验证
            "min_length": {
                "validate": lambda value, min_len: len(str(value)) >= min_len,
                "message": "长度不能小于 {min_length}",
                "params": ["min_length"],
            },

            # 最大长度验证
            "max_length": {
                "validate": lambda value, max_len: len(str(value)) <= max_len,
                "message": "长度不能大于 {max_length}",
                "params": ["max_length"],
            },

            # 长度范围验证
            "length_range": {
                "validate": lambda value, min_len, max_len: min_len <= len(str(value)) <= max_len,
                "message": "长度应在 {min_length} 到 {max_length} 之间",
                "params": ["min_length", "max_length"],
            },

            # 最小值验证
            "min_value": {
                "validate": lambda value, min_val: self._to_number(value) >= min_val,
                "message": "值不能小于 {min_value}",
                "params": ["min_value"],
            },

            # 最大值验证
            "max_value": {
                "validate": lambda value, max_val: self._to_number(value) <= max_val,
                "message": "值不能大于 {max_value}",
                "params": ["max_value"],
            },

            # 数值范围验证
            "value_range": {
                "validate": lambda value, min_val, max_val: min_val <= self._to_number(value) <= max_val,
                "message": "值应在 {min_value} 到 {max_value} 之间",
                "params": ["min_value", "max_value"],
            },

            # 正则表达式验证
            "regex": {
                "validate": lambda value, pattern: bool(re.match(pattern, str(value))),
                "message": "格式不符合要求",
                "params": ["pattern"],
            },

            # 列表验证
            "list": {
                "validate": lambda value: isinstance(value, list),
                "message": "必须为列表",
            },

            # 字典验证
            "dict": {
                "validate": lambda value: isinstance(value, dict),
                "message": "必须为字典",
            },

            # 布尔值验证
            "boolean": {
                "validate": lambda value: isinstance(value, bool) or str(value).lower() in ["true", "false", "1", "0", "yes", "no"],
                "message": "必须为布尔值",
            },

            # 身份证验证（中国）
            "id_card": {
                "validate": self._validate_id_card,
                "message": "身份证号码格式不正确",
            },

            # 银行卡验证
            "bank_card": {
                "validate": self._validate_bank_card,
                "message": "银行卡号格式不正确",
            },

            # IP地址验证
            "ip_address": {
                "validate": self._validate_ip_address,
                "message": "IP地址格式不正确",
            },

            # 中文验证
            "chinese": {
                "validate": lambda value: all('\u4e00' <= char <= '\u9fff' for char in str(value)),
                "message": "必须为中文",
            },

            # 英文验证
            "english": {
                "validate": lambda value: str(value).replace(" ", "").isalpha(),
                "message": "必须为英文字母",
            },

            # 字母数字验证
            "alphanumeric": {
                "validate": lambda value: str(value).replace(" ", "").isalnum(),
                "message": "必须为字母或数字",
            },
        }

        # 添加数据配置中的验证规则
        rules.update(data_config.VALIDATION_RULES)

        return rules

    def validate(self, value: Any, rules: Union[str, List[str], Dict[str, Any]],
                 field_name: str = None) -> Tuple[bool, Optional[str]]:
        """
        验证单个值

        Args:
            value: 要验证的值
            rules: 验证规则
            field_name: 字段名（用于错误消息）

        Returns:
            (是否有效, 错误消息)
        """
        if rules is None:
            return True, None

        # 转换规则格式
        if isinstance(rules, str):
            rules = [rules]

        if isinstance(rules, list):
            rule_dict = {}
            for rule in rules:
                if isinstance(rule, str):
                    rule_dict[rule] = None
                elif isinstance(rule, dict):
                    rule_dict.update(rule)
            rules = rule_dict

        # 逐个验证规则
        for rule_name, rule_params in rules.items():
            if rule_name not in self.validation_rules:
                logger.warning(f"未知的验证规则: {rule_name}")
                continue

            rule_config = self.validation_rules[rule_name]
            validate_func = rule_config["validate"]

            # 准备参数
            params = []
            if "params" in rule_config and rule_params is not None:
                if isinstance(rule_params, (list, tuple)):
                    params = rule_params
                elif isinstance(rule_params, dict):
                    param_names = rule_config.get("params", [])
                    params = [rule_params.get(name) for name in param_names]
                else:
                    params = [rule_params]

            # 执行验证
            try:
                if not validate_func(value, *params):
                    # 生成错误消息
                    error_message = rule_config["message"]
                    if rule_params is not None:
                        if isinstance(rule_params, dict):
                            error_message = error_message.format(**rule_params)
                        elif isinstance(rule_params, (list, tuple)):
                            # 用位置参数格式化
                            placeholders = re.findall(r'\{(\w+)\}', error_message)
                            for i, placeholder in enumerate(placeholders):
                                if i < len(params):
                                    error_message = error_message.replace(f'{{{placeholder}}}', str(params[i]))

                    if field_name:
                        error_message = f"{field_name}: {error_message}"

                    return False, error_message
            except Exception as e:
                logger.error(f"验证规则 {rule_name} 执行异常: {e}")
                return False, f"验证异常: {str(e)}"

        return True, None

    def validate_dict(self, data: Dict[str, Any],
                      validation_schema: Dict[str, Any]) -> Tuple[bool, Dict[str, List[str]]]:
        """
        验证字典数据

        Args:
            data: 要验证的数据字典
            validation_schema: 验证模式

        Returns:
            (是否全部有效, 错误字典 {字段名: [错误消息]})
        """
        errors = {}
        all_valid = True

        for field_name, rules in validation_schema.items():
            value = data.get(field_name)

            # 验证字段
            is_valid, error_msg = self.validate(value, rules, field_name)

            if not is_valid:
                all_valid = False
                if field_name not in errors:
                    errors[field_name] = []
                errors[field_name].append(error_msg)

        return all_valid, errors

    def validate_form_data(self, form_data: Dict[str, Any],
                           form_config: Dict[str, Any]) -> Tuple[bool, Dict[str, List[str]]]:
        """
        验证表单数据

        Args:
            form_data: 表单数据
            form_config: 表单配置

        Returns:
            (是否全部有效, 错误字典)
        """
        validation_schema = {}

        # 从表单配置构建验证模式
        for field_name, field_config in form_config.items():
            if "validation" in field_config:
                validation_schema[field_name] = field_config["validation"]
            elif "rules" in field_config:
                validation_schema[field_name] = field_config["rules"]

        return self.validate_dict(form_data, validation_schema)

    def add_custom_rule(self, rule_name: str, validate_func: Callable,
                        message: str, params: List[str] = None):
        """
        添加自定义验证规则

        Args:
            rule_name: 规则名称
            validate_func: 验证函数
            message: 错误消息
            params: 参数名列表
        """
        rule_config = {
            "validate": validate_func,
            "message": message,
        }

        if params:
            rule_config["params"] = params

        self.validation_rules[rule_name] = rule_config
        logger.info(f"已添加自定义验证规则: {rule_name}")

    def _validate_email(self, value: str) -> bool:
        """验证邮箱格式"""
        if not value:
            return False

        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return bool(re.match(pattern, str(value)))

    def _validate_phone(self, value: str) -> bool:
        """验证手机号格式（中国）"""
        if not value:
            return False

        pattern = r'^1[3-9]\d{9}$'
        return bool(re.match(pattern, str(value)))

    def _validate_url(self, value: str) -> bool:
        """验证URL格式"""
        if not value:
            return False

        pattern = r'^(https?|ftp)://[^\s/$.?#].[^\s]*$'
        return bool(re.match(pattern, str(value), re.IGNORECASE))

    def _validate_number(self, value: Any) -> bool:
        """验证是否为数字"""
        try:
            float(value)
            return True
        except (ValueError, TypeError):
            return False

    def _validate_integer(self, value: Any) -> bool:
        """验证是否为整数"""
        try:
            int(value)
            return True
        except (ValueError, TypeError):
            return False

    def _validate_float(self, value: Any) -> bool:
        """验证是否为浮点数"""
        try:
            float(value)
            return True
        except (ValueError, TypeError):
            return False

    def _validate_date(self, value: str, format: str = "%Y-%m-%d") -> bool:
        """验证日期格式"""
        if not value:
            return False

        try:
            datetime.strptime(str(value), format)
            return True
        except ValueError:
            return False

    def _validate_datetime(self, value: str, format: str = "%Y-%m-%d %H:%M:%S") -> bool:
        """验证日期时间格式"""
        if not value:
            return False

        try:
            datetime.strptime(str(value), format)
            return True
        except ValueError:
            return False

    def _validate_json(self, value: Any) -> bool:
        """验证JSON格式"""
        if not value:
            return False

        if isinstance(value, (dict, list)):
            return True

        try:
            json.loads(str(value))
            return True
        except json.JSONDecodeError:
            return False

    def _validate_id_card(self, value: str) -> bool:
        """验证中国身份证号码"""
        if not value or len(value) != 18:
            return False

        # 前17位加权因子
        weights = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
        # 校验码对应值
        check_codes = ['1', '0', 'X', '9', '8', '7', '6', '5', '4', '3', '2']

        try:
            # 计算校验码
            total = sum(int(value[i]) * weights[i] for i in range(17))
            check_code = check_codes[total % 11]

            return value[17].upper() == check_code
        except (ValueError, IndexError):
            return False

    def _validate_bank_card(self, value: str) -> bool:
        """验证银行卡号（Luhn算法）"""
        if not value or len(value) < 12 or len(value) > 19:
            return False

        # 移除空格和连字符
        card_number = ''.join(filter(str.isdigit, str(value)))

        if not card_number.isdigit():
            return False

        # Luhn算法
        total = 0
        reverse_digits = card_number[::-1]

        for i, digit in enumerate(reverse_digits):
            n = int(digit)
            if i % 2 == 1:
                n *= 2
                if n > 9:
                    n -= 9
            total += n

        return total % 10 == 0

    def _validate_ip_address(self, value: str) -> bool:
        """验证IP地址"""
        if not value:
            return False

        pattern = r'^(\d{1,3}\.){3}\d{1,3}$'
        if not re.match(pattern, str(value)):
            return False

        # 验证每个部分在0-255之间
        parts = value.split('.')
        for part in parts:
            if not part.isdigit() or not 0 <= int(part) <= 255:
                return False

        return True

    def _to_number(self, value: Any) -> Union[int, float]:
        """转换为数字"""
        if isinstance(value, (int, float)):
            return value

        try:
            # 尝试转换为整数
            return int(value)
        except (ValueError, TypeError):
            try:
                # 尝试转换为浮点数
                return float(value)
            except (ValueError, TypeError):
                return 0

    def get_validation_summary(self, errors: Dict[str, List[str]]) -> str:
        """获取验证错误摘要"""
        if not errors:
            return "验证通过"

        summary_parts = []
        for field_name, field_errors in errors.items():
            for error in field_errors:
                summary_parts.append(error)

        return "; ".join(summary_parts)

    def validate_file_extension(self, filename: str, allowed_extensions: List[str]) -> bool:
        """验证文件扩展名"""
        if not filename:
            return False

        # 获取文件扩展名
        extension = filename.split('.')[-1].lower() if '.' in filename else ''

        return extension in [ext.lower() for ext in allowed_extensions]

    def validate_file_size(self, file_size: int, max_size_mb: float) -> bool:
        """验证文件大小"""
        max_size_bytes = max_size_mb * 1024 * 1024
        return file_size <= max_size_bytes

# 创建全局验证器实例
validator = Validator()

# 导出常用函数
validate = validator.validate
validate_dict = validator.validate_dict
validate_form_data = validator.validate_form_data
add_custom_rule = validator.add_custom_rule
get_validation_summary = validator.get_validation_summary