"""
数据生成器 - 生成各种测试数据
"""
import random
import string
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
from utils.logger import get_logger

logger = get_logger("DataGenerator")


class DataGenerator:
    """数据生成器 - 生成各种测试数据"""

    @staticmethod
    def generate_string(length: int = 8, charset: str = None) -> str:
        """
        生成随机字符串

        Args:
            length: 字符串长度
            charset: 字符集，None表示使用字母和数字

        Returns:
            随机字符串
        """
        if charset is None:
            charset = string.ascii_letters + string.digits

        return ''.join(random.choice(charset) for _ in range(length))

    @staticmethod
    def generate_number(min_val: int = 1, max_val: int = 1000) -> int:
        """
        生成随机整数

        Args:
            min_val: 最小值
            max_val: 最大值

        Returns:
            随机整数
        """
        return random.randint(min_val, max_val)

    @staticmethod
    def generate_float(min_val: float = 0.0, max_val: float = 1000.0,
                       decimals: int = 2) -> float:
        """
        生成随机浮点数

        Args:
            min_val: 最小值
            max_val: 最大值
            decimals: 小数位数

        Returns:
            随机浮点数
        """
        value = random.uniform(min_val, max_val)
        return round(value, decimals)

    @staticmethod
    def generate_boolean() -> bool:
        """
        生成随机布尔值

        Returns:
            随机布尔值
        """
        return random.choice([True, False])

    @staticmethod
    def generate_date(start_date: str = None, end_date: str = None,
                      date_format: str = "%Y-%m-%d") -> str:
        """
        生成随机日期

        Args:
            start_date: 开始日期字符串
            end_date: 结束日期字符串
            date_format: 日期格式

        Returns:
            随机日期字符串
        """
        if start_date:
            start = datetime.strptime(start_date, date_format)
        else:
            start = datetime.now() - timedelta(days=365)

        if end_date:
            end = datetime.strptime(end_date, date_format)
        else:
            end = datetime.now() + timedelta(days=365)

        delta = end - start
        random_days = random.randint(0, delta.days)
        random_date = start + timedelta(days=random_days)

        return random_date.strftime(date_format)

    @staticmethod
    def generate_datetime(start_date: str = None, end_date: str = None,
                          datetime_format: str = "%Y-%m-%d %H:%M:%S") -> str:
        """
        生成随机日期时间

        Args:
            start_date: 开始日期字符串
            end_date: 结束日期字符串
            datetime_format: 日期时间格式

        Returns:
            随机日期时间字符串
        """
        date_str = DataGenerator.generate_date(start_date, end_date, "%Y-%m-%d")
        date = datetime.strptime(date_str, "%Y-%m-%d")

        # 添加随机时间
        hour = random.randint(0, 23)
        minute = random.randint(0, 59)
        second = random.randint(0, 59)

        random_datetime = date.replace(hour=hour, minute=minute, second=second)
        return random_datetime.strftime(datetime_format)

    @staticmethod
    def generate_email(domain: str = "test.com") -> str:
        """
        生成随机邮箱

        Args:
            domain: 域名

        Returns:
            随机邮箱
        """
        username = DataGenerator.generate_string(8, string.ascii_lowercase + string.digits)
        return f"{username}@{domain}"

    @staticmethod
    def generate_phone(prefix: str = "1") -> str:
        """
        生成随机手机号

        Args:
            prefix: 前缀

        Returns:
            随机手机号
        """
        middle = random.randint(300, 999)
        suffix = ''.join([str(random.randint(0, 9)) for _ in range(8)])
        return f"{prefix}{middle}{suffix}"

    @staticmethod
    def generate_name(name_type: str = "chinese") -> str:
        """
        生成随机姓名

        Args:
            name_type: 姓名类型 ('chinese', 'english')

        Returns:
            随机姓名
        """
        if name_type == "chinese":
            surnames = ["张", "王", "李", "赵", "刘", "陈", "杨", "黄", "周", "吴"]
            given_names = ["伟", "芳", "娜", "秀英", "敏", "静", "丽", "强", "磊", "洋"]
            return random.choice(surnames) + random.choice(given_names)
        else:
            first_names = ["James", "John", "Robert", "Michael", "William",
                           "Mary", "Patricia", "Jennifer", "Linda", "Elizabeth"]
            last_names = ["Smith", "Johnson", "Williams", "Brown", "Jones",
                          "Garcia", "Miller", "Davis", "Rodriguez", "Martinez"]
            return f"{random.choice(first_names)} {random.choice(last_names)}"

    @staticmethod
    def generate_address() -> str:
        """
        生成随机地址

        Returns:
            随机地址
        """
        provinces = ["北京市", "上海市", "天津市", "重庆市", "广东省", "江苏省", "浙江省", "山东省", "河南省"]
        cities = ["市辖区", "广州市", "深圳市", "杭州市", "南京市", "武汉市", "成都市", "西安市", "沈阳市"]
        streets = ["中山路", "人民路", "解放路", "建设路", "公园路", "延安路", "胜利路", "和平路", "新华路"]

        province = random.choice(provinces)
        city = random.choice(cities)
        street = random.choice(streets)
        number = random.randint(1, 999)

        return f"{province}{city}{street}{number}号"

    @staticmethod
    def generate_uuid() -> str:
        """
        生成UUID

        Returns:
            UUID字符串
        """
        return str(uuid.uuid4())

    @staticmethod
    def generate_id_card() -> str:
        """
        生成身份证号（模拟，仅用于测试）

        Returns:
            身份证号字符串
        """
        # 生成一个模拟的身份证号（不保证有效性）
        area_code = random.choice(["1101", "3101", "4401", "3301"])  # 地区码
        birth_date = DataGenerator.generate_date("1970-01-01", "2000-12-31", "%Y%m%d")
        sequence = str(random.randint(100, 999))

        # 计算校验码（简化版）
        base = area_code + birth_date + sequence
        check_codes = ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "X"]
        check_code = random.choice(check_codes)

        return base + check_code

    @staticmethod
    def generate_company() -> str:
        """
        生成公司名称

        Returns:
            公司名称
        """
        prefixes = ["北京", "上海", "广州", "深圳", "杭州", "成都", "武汉", "南京", "西安", "重庆"]
        industries = ["科技", "信息", "网络", "软件", "数据", "智能", "数字", "电子", "通信", "互联"]
        suffixes = ["有限公司", "股份有限公司", "有限责任公司", "集团有限公司", "技术有限公司"]

        prefix = random.choice(prefixes)
        industry = random.choice(industries)
        suffix = random.choice(suffixes)
        name = DataGenerator.generate_string(4, string.ascii_uppercase)

        return f"{prefix}{industry}{name}{suffix}"

    @staticmethod
    def generate_product_name() -> str:
        """
        生成产品名称

        Returns:
            产品名称
        """
        types = ["智能", "无线", "便携", "家用", "专业", "高清", "多功能", "迷你", "超薄", "节能"]
        products = ["手机", "电脑", "平板", "电视", "空调", "冰箱", "洗衣机", "相机", "耳机", "音箱"]

        product_type = random.choice(types)
        product = random.choice(products)
        model = DataGenerator.generate_string(2, string.ascii_uppercase) + str(random.randint(100, 999))

        return f"{product_type}{product} {model}"

    @staticmethod
    def generate_text(min_words: int = 5, max_words: int = 20) -> str:
        """
        生成随机文本

        Args:
            min_words: 最小单词数
            max_words: 最大单词数

        Returns:
            随机文本
        """
        words = ["自动化", "测试", "数据", "生成", "示例", "文本", "用于", "验证", "功能",
                 "性能", "质量", "保证", "系统", "稳定", "可靠", "高效", "安全", "便捷",
                 "智能", "创新", "发展", "进步", "技术", "应用", "实践", "理论", "方法"]

        num_words = random.randint(min_words, max_words)
        selected_words = random.sample(words, min(num_words, len(words)))

        return "".join(selected_words)

    @staticmethod
    def generate_list(item_generator, count: int = 5, **kwargs) -> List[Any]:
        """
        生成列表

        Args:
            item_generator: 项生成函数
            count: 项数量
            **kwargs: 传递给项生成函数的参数

        Returns:
            生成的列表
        """
        return [item_generator(**kwargs) for _ in range(count)]

    @staticmethod
    def generate_dict(field_specs: Dict[str, Any]) -> Dict[str, Any]:
        """
        根据字段规范生成字典

        Args:
            field_specs: 字段规范字典 {字段名: (生成器函数, 参数)}

        Returns:
            生成的字典
        """
        result = {}

        for field_name, spec in field_specs.items():
            if isinstance(spec, tuple):
                generator_func, generator_kwargs = spec
                result[field_name] = generator_func(**generator_kwargs)
            else:
                result[field_name] = spec

        return result

    @staticmethod
    def generate_user_data() -> Dict[str, Any]:
        """
        生成用户数据

        Returns:
            用户数据字典
        """
        return {
            "username": DataGenerator.generate_string(8),
            "password": "Test@123456",
            "email": DataGenerator.generate_email(),
            "phone": DataGenerator.generate_phone(),
            "real_name": DataGenerator.generate_name(),
            "gender": random.choice(["男", "女"]),
            "birth_date": DataGenerator.generate_date("1970-01-01", "2000-12-31"),
            "address": DataGenerator.generate_address(),
        }

    @staticmethod
    def generate_product_data() -> Dict[str, Any]:
        """
        生成产品数据

        Returns:
            产品数据字典
        """
        return {
            "product_code": f"PD{DataGenerator.generate_string(6, string.ascii_uppercase)}",
            "product_name": DataGenerator.generate_product_name(),
            "category": random.choice(["电子产品", "家用电器", "服装鞋帽", "食品饮料", "图书音像"]),
            "price": DataGenerator.generate_float(10, 1000, 2),
            "stock": DataGenerator.generate_number(0, 1000),
            "description": DataGenerator.generate_text(10, 30),
            "manufacturer": DataGenerator.generate_company(),
        }

    @staticmethod
    def generate_order_data() -> Dict[str, Any]:
        """
        生成订单数据

        Returns:
            订单数据字典
        """
        return {
            "order_no": f"ORD{datetime.now().strftime('%Y%m%d%H%M%S')}{DataGenerator.generate_number(1000, 9999)}",
            "customer_name": DataGenerator.generate_name(),
            "customer_phone": DataGenerator.generate_phone(),
            "customer_address": DataGenerator.generate_address(),
            "order_date": DataGenerator.generate_date(),
            "total_amount": DataGenerator.generate_float(100, 10000, 2),
            "status": random.choice(["待付款", "已付款", "已发货", "已完成", "已取消"]),
            "remark": DataGenerator.generate_text(5, 15),
        }


# 创建全局实例
data_generator = DataGenerator()

# 导出常用函数
generate_string = data_generator.generate_string
generate_number = data_generator.generate_number
generate_float = data_generator.generate_float
generate_boolean = data_generator.generate_boolean
generate_date = data_generator.generate_date
generate_datetime = data_generator.generate_datetime
generate_email = data_generator.generate_email
generate_phone = data_generator.generate_phone
generate_name = data_generator.generate_name
generate_address = data_generator.generate_address
generate_uuid = data_generator.generate_uuid
generate_id_card = data_generator.generate_id_card
generate_company = data_generator.generate_company
generate_product_name = data_generator.generate_product_name
generate_text = data_generator.generate_text
generate_user_data = data_generator.generate_user_data
generate_product_data = data_generator.generate_product_data
generate_order_data = data_generator.generate_order_data

if __name__ == "__main__":
    # 测试数据生成器
    print("测试数据生成器...")

    print(f"随机字符串: {generate_string(10)}")
    print(f"随机整数: {generate_number(1, 100)}")
    print(f"随机浮点数: {generate_float(0, 100, 2)}")
    print(f"随机布尔值: {generate_boolean()}")
    print(f"随机日期: {generate_date()}")
    print(f"随机日期时间: {generate_datetime()}")
    print(f"随机邮箱: {generate_email()}")
    print(f"随机手机号: {generate_phone()}")
    print(f"随机姓名: {generate_name()}")
    print(f"随机地址: {generate_address()}")
    print(f"UUID: {generate_uuid()}")
    print(f"身份证号: {generate_id_card()}")
    print(f"公司名称: {generate_company()}")
    print(f"产品名称: {generate_product_name()}")
    print(f"随机文本: {generate_text()}")

    user_data = generate_user_data()
    print(f"用户数据: {user_data}")

    product_data = generate_product_data()
    print(f"产品数据: {product_data}")

    order_data = generate_order_data()
    print(f"订单数据: {order_data}")

    print("测试完成")