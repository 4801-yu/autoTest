"""
数据生成器 - 生成各种测试数据
"""
import random
import string
import uuid
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, Union, List
from enum import Enum
from utils.logger import get_logger
from config.data_config import data_config

logger = get_logger("DataGenerator")

class DataType(Enum):
    """数据类型枚举"""
    USER = "user"
    PRODUCT = "product"
    ORDER = "order"
    CUSTOMER = "customer"
    ADDRESS = "address"
    PAYMENT = "payment"

class DataGenerator:
    """数据生成器 - 生成各种测试数据"""

    def __init__(self):
        self.faker = self._init_faker()

    def _init_faker(self):
        """初始化Faker库（如果可用）"""
        try:
            from faker import Faker
            return Faker('zh_CN')
        except ImportError:
            logger.warning("Faker库未安装，使用内置数据生成器")
            return None

    def generate_user_data(self, **kwargs) -> Dict[str, Any]:
        """生成用户测试数据"""
        data = {
            "username": self._generate_username(),
            "password": self._generate_password(),
            "email": self._generate_email(),
            "phone": self._generate_phone(),
            "real_name": self._generate_chinese_name(),
            "nickname": self._generate_nickname(),
            "gender": random.choice(["男", "女"]),
            "birthday": self._generate_date(days_offset=random.randint(-365*50, -365*18)),
            "status": random.choice(["active", "inactive"]),
        }

        # 更新自定义参数
        data.update(kwargs)
        return data

    def generate_product_data(self, **kwargs) -> Dict[str, Any]:
        """生成产品测试数据"""
        categories = ["电子产品", "服装", "食品", "图书", "家居", "美妆", "运动户外"]

        data = {
            "product_code": self._generate_product_code(),
            "product_name": self._generate_product_name(),
            "category": random.choice(categories),
            "price": self._generate_price(),
            "cost": round(random.uniform(10, 500), 2),
            "stock": random.randint(0, 1000),
            "description": self._generate_description(),
            "specifications": self._generate_specifications(),
            "weight": round(random.uniform(0.1, 50), 2),
            "unit": random.choice(["个", "件", "套", "台", "千克"]),
            "status": random.choice(["上架", "下架", "预售"]),
        }

        data.update(kwargs)
        return data

    def generate_order_data(self, **kwargs) -> Dict[str, Any]:
        """生成订单测试数据"""
        order_no = f"ORD{datetime.now().strftime('%Y%m%d%H%M%S')}{random.randint(1000, 9999)}"

        data = {
            "order_no": order_no,
            "customer_name": self._generate_chinese_name(),
            "customer_phone": self._generate_phone(),
            "customer_email": self._generate_email(),
            "shipping_address": self._generate_address(),
            "billing_address": self._generate_address(),
            "total_amount": round(random.uniform(100, 10000), 2),
            "discount_amount": round(random.uniform(0, 100), 2),
            "shipping_fee": round(random.uniform(0, 50), 2),
            "payment_method": random.choice(["支付宝", "微信支付", "银行卡", "现金"]),
            "order_status": random.choice(["待付款", "待发货", "已发货", "已完成", "已取消"]),
            "remark": self._generate_remark(),
            "order_date": self._generate_date(),
        }

        data.update(kwargs)
        return data

    def generate_customer_data(self, **kwargs) -> Dict[str, Any]:
        """生成客户测试数据"""
        customer_types = ["个人客户", "企业客户", "VIP客户", "普通客户"]

        data = {
            "customer_code": f"CUST{self._generate_random_string(8).upper()}",
            "customer_name": self._generate_chinese_name(),
            "customer_type": random.choice(customer_types),
            "contact_person": self._generate_chinese_name(),
            "contact_phone": self._generate_phone(),
            "contact_email": self._generate_email(),
            "company_name": self._generate_company_name(),
            "tax_id": self._generate_tax_id(),
            "address": self._generate_address(),
            "credit_limit": round(random.uniform(1000, 100000), 2),
            "payment_terms": random.choice(["货到付款", "月结30天", "月结60天", "预付"]),
            "status": random.choice(["活跃", "休眠", "黑名单"]),
        }

        data.update(kwargs)
        return data

    def generate_address_data(self, **kwargs) -> Dict[str, Any]:
        """生成地址测试数据"""
        provinces = ["北京市", "上海市", "广东省", "江苏省", "浙江省", "四川省", "湖北省"]
        cities = {
            "北京市": ["北京市"],
            "上海市": ["上海市"],
            "广东省": ["广州市", "深圳市", "东莞市", "佛山市"],
            "江苏省": ["南京市", "苏州市", "无锡市", "常州市"],
            "浙江省": ["杭州市", "宁波市", "温州市", "嘉兴市"],
            "四川省": ["成都市", "绵阳市", "德阳市", "宜宾市"],
            "湖北省": ["武汉市", "宜昌市", "襄阳市", "黄石市"],
        }

        province = random.choice(provinces)
        city = random.choice(cities[province])

        data = {
            "recipient": self._generate_chinese_name(),
            "phone": self._generate_phone(),
            "province": province,
            "city": city,
            "district": f"{random.choice(['朝阳', '海淀', '浦东', '福田', '武侯'])}区",
            "street": f"{random.choice(['中山', '人民', '解放', '建设', '和平'])}路{random.randint(1, 999)}号",
            "postal_code": f"{random.randint(100000, 999999)}",
            "is_default": random.choice([True, False]),
            "address_type": random.choice(["家庭", "公司", "学校", "其他"]),
        }

        data.update(kwargs)
        return data

    def generate_payment_data(self, **kwargs) -> Dict[str, Any]:
        """生成支付测试数据"""
        payment_methods = ["支付宝", "微信支付", "银行卡", "现金", "信用卡", "PayPal"]

        data = {
            "payment_no": f"PAY{datetime.now().strftime('%Y%m%d%H%M%S')}{random.randint(1000, 9999)}",
            "order_no": f"ORD{datetime.now().strftime('%Y%m%d')}{random.randint(10000, 99999)}",
            "payment_method": random.choice(payment_methods),
            "payment_amount": round(random.uniform(10, 10000), 2),
            "payment_status": random.choice(["成功", "失败", "处理中", "已退款"]),
            "transaction_id": str(uuid.uuid4()).replace('-', '')[:32],
            "payment_time": self._generate_datetime(),
            "payer_account": self._generate_email() if random.choice([True, False]) else self._generate_phone(),
            "payee_account": "merchant@example.com",
            "remark": self._generate_remark(),
        }

        data.update(kwargs)
        return data

    def generate_random_data(self, data_type: Union[str, DataType], **kwargs) -> Dict[str, Any]:
        """根据类型生成随机数据"""
        if isinstance(data_type, str):
            try:
                data_type = DataType(data_type.lower())
            except ValueError:
                raise ValueError(f"不支持的数据类型: {data_type}")

        if data_type == DataType.USER:
            return self.generate_user_data(**kwargs)
        elif data_type == DataType.PRODUCT:
            return self.generate_product_data(**kwargs)
        elif data_type == DataType.ORDER:
            return self.generate_order_data(**kwargs)
        elif data_type == DataType.CUSTOMER:
            return self.generate_customer_data(**kwargs)
        elif data_type == DataType.ADDRESS:
            return self.generate_address_data(**kwargs)
        elif data_type == DataType.PAYMENT:
            return self.generate_payment_data(**kwargs)
        else:
            raise ValueError(f"未实现的数据类型: {data_type}")

    def generate_batch_data(self, data_type: Union[str, DataType], count: int = 10, **kwargs) -> List[Dict[str, Any]]:
        """批量生成测试数据"""
        data_list = []
        for i in range(count):
            data = self.generate_random_data(data_type, **kwargs)
            # 确保批量数据中的唯一性
            if "code" in data or "no" in data:
                suffix = f"_{i+1:03d}"
                for key in data:
                    if key in ["code", "no", "number", "id"]:
                        data[key] = f"{data[key]}{suffix}"
            data_list.append(data)
        return data_list

    def _generate_username(self) -> str:
        """生成用户名"""
        if self.faker:
            return self.faker.user_name()
        else:
            prefixes = ["user", "test", "demo", "admin", "guest"]
            return f"{random.choice(prefixes)}_{self._generate_random_string(6)}"

    def _generate_password(self) -> str:
        """生成密码"""
        # 生成符合安全要求的密码
        upper = random.choice(string.ascii_uppercase)
        lower = random.choice(string.ascii_lowercase)
        digit = random.choice(string.digits)
        special = random.choice("!@#$%^&*")
        others = ''.join(random.choice(string.ascii_letters + string.digits) for _ in range(4))

        password = upper + lower + digit + special + others
        # 打乱顺序
        password_list = list(password)
        random.shuffle(password_list)
        return ''.join(password_list)

    def _generate_email(self, domain: str = None) -> str:
        """生成邮箱"""
        if self.faker:
            return self.faker.email()
        else:
            if domain is None:
                domains = ["gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "163.com", "qq.com"]
                domain = random.choice(domains)
            username = self._generate_random_string(8, string.ascii_lowercase + string.digits)
            return f"{username}@{domain}"

    def _generate_phone(self) -> str:
        """生成手机号"""
        if self.faker:
            return self.faker.phone_number()
        else:
            prefixes = ["13", "15", "17", "18", "19"]
            prefix = random.choice(prefixes)
            suffix = ''.join(random.choice(string.digits) for _ in range(9))
            return f"{prefix}{suffix}"

    def _generate_chinese_name(self) -> str:
        """生成中文姓名"""
        if self.faker:
            return self.faker.name()
        else:
            surnames = ["李", "王", "张", "刘", "陈", "杨", "赵", "黄", "周", "吴"]
            given_names = ["伟", "芳", "娜", "秀英", "敏", "静", "丽", "强", "磊", "军",
                          "洋", "勇", "艳", "杰", "娟", "涛", "明", "超", "秀兰", "霞"]
            return f"{random.choice(surnames)}{random.choice(given_names)}"

    def _generate_nickname(self) -> str:
        """生成昵称"""
        if self.faker:
            return self.faker.user_name()
        else:
            adjectives = ["快乐的", "聪明的", "勇敢的", "善良的", "美丽的", "帅气的", "可爱的", "优雅的"]
            nouns = ["小猫", "小狗", "小熊", "小兔", "小鸟", "小鱼", "小马", "小鹿"]
            return f"{random.choice(adjectives)}{random.choice(nouns)}"

    def _generate_product_code(self) -> str:
        """生成产品编码"""
        prefixes = ["PD", "PR", "IT", "CL", "FD", "BK", "HM", "BT"]
        return f"{random.choice(prefixes)}{self._generate_random_string(8).upper()}"

    def _generate_product_name(self) -> str:
        """生成产品名称"""
        categories = ["智能", "时尚", "经典", "豪华", "经济", "环保", "创新", "传统"]
        products = ["手机", "电脑", "衣服", "鞋子", "食品", "书籍", "家具", "化妆品"]
        features = ["2023新款", "旗舰版", "专业版", "家庭装", "旅行版", "商务版"]

        return f"{random.choice(categories)}{random.choice(products)} {random.choice(features)}"

    def _generate_price(self) -> float:
        """生成价格"""
        return round(random.uniform(10, 10000), 2)

    def _generate_description(self, min_words: int = 10, max_words: int = 50) -> str:
        """生成描述"""
        if self.faker:
            return self.faker.text(max_nb_chars=random.randint(min_words*5, max_words*5))
        else:
            words = ["优质", "高性能", "耐用", "美观", "实用", "创新", "可靠", "安全",
                    "环保", "经济", "高效", "便捷", "舒适", "时尚", "经典"]
            sentences = []
            for _ in range(random.randint(min_words//5, max_words//5)):
                sentence = ' '.join(random.sample(words, random.randint(3, 6)))
                sentences.append(f"{sentence}。")
            return ''.join(sentences)

    def _generate_specifications(self) -> Dict[str, str]:
        """生成规格参数"""
        specs = {}
        spec_templates = {
            "颜色": ["黑色", "白色", "红色", "蓝色", "金色", "银色"],
            "尺寸": ["S", "M", "L", "XL", "XXL", "均码"],
            "重量": ["100g", "500g", "1kg", "2kg", "5kg"],
            "材质": ["棉", "涤纶", "尼龙", "皮革", "塑料", "金属"],
            "产地": ["中国", "美国", "日本", "德国", "韩国"],
            "保质期": ["12个月", "24个月", "36个月", "长期"],
        }

        for key, values in list(spec_templates.items())[:random.randint(2, 5)]:
            specs[key] = random.choice(values)

        return specs

    def _generate_company_name(self) -> str:
        """生成公司名称"""
        if self.faker:
            return self.faker.company()
        else:
            prefixes = ["科技", "信息", "网络", "电子", "智能", "创新", "发展", "实业"]
            suffixes = ["有限公司", "有限责任公司", "集团", "股份有限公司"]
            return f"{random.choice(prefixes)}{self._generate_random_string(2)}{random.choice(suffixes)}"

    def _generate_tax_id(self) -> str:
        """生成税号"""
        # 中国税号格式
        return f"91{random.randint(10000000000000, 99999999999999)}"

    def _generate_address(self) -> str:
        """生成地址"""
        if self.faker:
            return self.faker.address()
        else:
            provinces = ["北京", "上海", "广东", "江苏", "浙江"]
            cities = ["北京市", "上海市", "广州市", "深圳市", "南京市", "杭州市"]
            districts = ["朝阳区", "浦东新区", "天河区", "福田区", "鼓楼区", "西湖区"]
            streets = ["中山路", "人民路", "解放路", "建设路", "和平路"]

            return f"{random.choice(provinces)}{random.choice(cities)}{random.choice(districts)}{random.choice(streets)}{random.randint(1, 999)}号"

    def _generate_remark(self) -> str:
        """生成备注"""
        if self.faker:
            return self.faker.sentence()
        else:
            remarks = [
                "请尽快处理",
                "重要客户",
                "需特殊包装",
                "节假日送货",
                "联系前请预约",
                "发票抬头请写公司全称",
                "送货前请电话确认",
                "周末不送货",
            ]
            return random.choice(remarks)

    def _generate_date(self, days_offset: int = 0) -> str:
        """生成日期字符串"""
        date = datetime.now() + timedelta(days=days_offset)
        return date.strftime("%Y-%m-%d")

    def _generate_datetime(self, days_offset: int = 0) -> str:
        """生成日期时间字符串"""
        dt = datetime.now() + timedelta(days=days_offset)
        return dt.strftime("%Y-%m-%d %H:%M:%S")

    def _generate_random_string(self, length: int = 8, chars: str = None) -> str:
        """生成随机字符串"""
        if chars is None:
            chars = string.ascii_letters + string.digits
        return ''.join(random.choice(chars) for _ in range(length))

    def mask_sensitive_data(self, data: Dict[str, Any], sensitive_fields: List[str] = None) -> Dict[str, Any]:
        """
        脱敏敏感数据

        Args:
            data: 原始数据
            sensitive_fields: 敏感字段列表，None则使用默认

        Returns:
            脱敏后的数据
        """
        if sensitive_fields is None:
            sensitive_fields = ["password", "phone", "email", "id_card", "bank_card", "token"]

        masked_data = data.copy()

        for field in sensitive_fields:
            if field in masked_data:
                value = str(masked_data[field])
                if len(value) > 4:
                    # 保留前2位和后2位，中间用*代替
                    masked_data[field] = f"{value[:2]}****{value[-2:]}"
                else:
                    masked_data[field] = "****"

        return masked_data

# 创建全局数据生成器实例
data_generator = DataGenerator()

# 导出常用函数
generate_user_data = data_generator.generate_user_data
generate_product_data = data_generator.generate_product_data
generate_order_data = data_generator.generate_order_data
generate_random_data = data_generator.generate_random_data
generate_batch_data = data_generator.generate_batch_data
mask_sensitive_data = data_generator.mask_sensitive_data