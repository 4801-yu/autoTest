"""
测试数据配置
"""
from datetime import datetime, timedelta
import random


class DataConfig:
    """测试数据配置类"""

    # 基础数据配置
    BASE = {
        "default_string_length": 8,
        "default_number_min": 1,
        "default_number_max": 1000,
        "default_float_decimals": 2,
        "date_format": "%Y-%m-%d",
        "datetime_format": "%Y-%m-%d %H:%M:%S",
    }

    # 字段类型数据生成规则
    FIELD_RULES = {
        "email": {
            "domains": ["test.com", "example.com", "demo.com"],
            "prefix_length": 6,
        },
        "phone": {
            "prefix": "1",
            "middle_range": [300, 999],
            "suffix_length": 8,
        },
        "name": {
            "prefixes": ["测试", "Demo", "Example"],
            "suffix_length": 4,
        },
        "code": {
            "prefix_length": 2,
            "separator": "_",
            "suffix_length": 6,
        },
        "amount": {
            "min": 0.01,
            "max": 10000.00,
            "decimals": 2,
        },
        "date": {
            "days_offset_min": -365,
            "days_offset_max": 365,
        },
        "address": {
            "prefixes": ["测试地址", "示例地址"],
            "suffix_length": 4,
        },
    }

    # 测试数据模板
    TEMPLATES = {
        "user": {
            "username": "test_user_{random_string(6)}",
            "password": "Test@123456",
            "email": "{random_string(6)}@test.com",
            "phone": "1{random_number(300,999)}{random_number(10000000,99999999)}",
            "real_name": "测试用户_{random_string(4)}",
        },
        "product": {
            "code": "PD_{random_string(8)}",
            "name": "测试产品_{random_string(6)}",
            "price": "{random_float(1,1000,2)}",
            "quantity": "{random_int(1,100)}",
            "description": "自动化测试产品描述_{random_string(10)}",
        },
        "order": {
            "order_no": "ORD_{datetime:%Y%m%d%H%M%S}_{random_int(1000,9999)}",
            "customer_name": "测试客户_{random_string(4)}",
            "amount": "{random_float(100,10000,2)}",
            "order_date": "{date:%Y-%m-%d}",
            "remark": "自动化测试订单_{random_string(8)}",
        },
    }

    # 验证规则
    VALIDATION_RULES = {
        "email": {
            "pattern": r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$",
            "message": "邮箱格式不正确",
        },
        "phone": {
            "pattern": r"^1[3-9]\d{9}$",
            "message": "手机号格式不正确",
        },
        "required": {
            "message": "该字段为必填项",
        },
        "number": {
            "min": 0,
            "max": 999999,
            "message": "数值必须在 {min} 和 {max} 之间",
        },
        "string_length": {
            "min": 1,
            "max": 255,
            "message": "长度必须在 {min} 和 {max} 之间",
        },
    }

    # 数据生成函数
    @staticmethod
    def generate_random_string(length: int = None) -> str:
        """生成随机字符串"""
        import string
        length = length or DataConfig.BASE["default_string_length"]
        chars = string.ascii_letters + string.digits
        return ''.join(random.choice(chars) for _ in range(length))

    @staticmethod
    def generate_random_number(min_val: int = None, max_val: int = None) -> int:
        """生成随机整数"""
        min_val = min_val or DataConfig.BASE["default_number_min"]
        max_val = max_val or DataConfig.BASE["default_number_max"]
        return random.randint(min_val, max_val)

    @staticmethod
    def generate_random_float(min_val: float = 0.01, max_val: float = 1000.0,
                              decimals: int = None) -> float:
        """生成随机浮点数"""
        decimals = decimals or DataConfig.BASE["default_float_decimals"]
        value = random.uniform(min_val, max_val)
        return round(value, decimals)

    @staticmethod
    def generate_date(days_offset: int = 0) -> str:
        """生成日期"""
        date_format = DataConfig.BASE["date_format"]
        target_date = datetime.now() + timedelta(days=days_offset)
        return target_date.strftime(date_format)

    @staticmethod
    def generate_datetime(days_offset: int = 0) -> str:
        """生成日期时间"""
        datetime_format = DataConfig.BASE["datetime_format"]
        target_datetime = datetime.now() + timedelta(days=days_offset)
        return target_datetime.strftime(datetime_format)

    @staticmethod
    def generate_random_email() -> str:
        """生成随机邮箱"""
        import string
        rules = DataConfig.FIELD_RULES.get("email", {})
        domains = rules.get("domains", ["test.com", "example.com"])
        prefix_length = rules.get("prefix_length", 6)
        prefix = ''.join(random.choice(string.ascii_lowercase + string.digits) for _ in range(prefix_length))
        domain = random.choice(domains)
        return f"{prefix}@{domain}"

    @staticmethod
    def generate_random_phone() -> str:
        """生成随机手机号"""
        rules = DataConfig.FIELD_RULES.get("phone", {})
        prefix = rules.get("prefix", "1")
        middle_range = rules.get("middle_range", [300, 999])
        suffix_length = rules.get("suffix_length", 8)
        middle = str(random.randint(middle_range[0], middle_range[1]))
        suffix = ''.join(str(random.randint(0, 9)) for _ in range(suffix_length))
        return f"{prefix}{middle}{suffix}"


data_config = DataConfig()