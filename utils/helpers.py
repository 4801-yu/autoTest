"""
模块职责:
    通用助手函数与统一异常模型。

典型使用方式:
    raise ElementNotFoundError("未找到元素", context={"selector": "#id"})

常见失败原因与排查:
    - context 字段未补全导致诊断信息不足
    - screenshot_path 未写入导致排查困难
"""
import os
import random
import string
import json
import csv
import yaml
import hashlib
import time
import inspect
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Union, Callable
from urllib.parse import urlparse, urljoin

from utils.logger import get_logger

logger = get_logger("helpers")


class UIAutomationError(Exception):
    """
    UI 自动化统一异常基类。

    Attributes:
        message: 错误描述
        code: 错误码（可用于分组）
        context: 诊断上下文字段（selector/label 等）
        url: 发生错误时的页面 URL
        screenshot_path: 可选的截图路径
    """

    def __init__(
        self,
        message: str,
        *,
        code: str = "UI_AUTOMATION_ERROR",
        context: Optional[Dict[str, Any]] = None,
        url: str = "",
        screenshot_path: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.context = context or {}
        self.url = url
        self.screenshot_path = screenshot_path

    def __str__(self) -> str:
        details = {"code": self.code, "url": self.url, **self.context}
        return f"{self.message} | {details}"


class ElementNotFoundError(UIAutomationError):
    """元素未找到异常。"""


class WaitTimeoutError(UIAutomationError):
    """等待超时异常。"""


class ActionFailedError(UIAutomationError):
    """动作执行失败异常。"""


class AssertionFailedError(UIAutomationError):
    """断言失败异常。"""


def write_json(path: Union[str, Path], data: Any) -> None:
    """写入 JSON 文件（UTF-8，非 ASCII 转义）。"""
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with file_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def decode_escaped_unicode(text: str) -> str:
    """仅用于展示层：解码包含 \\uXXXX 的字符串。"""
    if "\\u" not in text:
        return text
    try:
        return text.encode("utf-8").decode("unicode_escape")
    except Exception:
        return text


class Helpers:
    """通用助手类"""

    @staticmethod
    def generate_random_string(length: int = 8, chars: str = None) -> str:
        """
        生成随机字符串

        Args:
            length: 字符串长度
            chars: 字符集，None 表示使用字母和数字

        Returns:
            随机字符串
        """
        if chars is None:
            chars = string.ascii_letters + string.digits
        return ''.join(random.choice(chars) for _ in range(length))

    @staticmethod
    def generate_random_number(min_val: int = 1, max_val: int = 1000) -> int:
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
    def generate_random_float(min_val: float = 0.0, max_val: float = 1000.0,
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
    def generate_random_date(start_date: str = None, end_date: str = None,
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
    def generate_random_email(domain: str = "test.com") -> str:
        """
        生成随机邮箱

        Args:
            domain: 域名

        Returns:
            随机邮箱
        """
        username = Helpers.generate_random_string(8, string.ascii_lowercase + string.digits)
        return f"{username}@{domain}"

    @staticmethod
    def generate_random_phone(prefix: str = "1") -> str:
        """
        生成随机手机号

        Args:
            prefix: 前缀

        Returns:
            随机手机号
        """
        middle = str(random.randint(300, 999))
        suffix = ''.join([str(random.randint(0, 9)) for _ in range(8)])
        return f"{prefix}{middle}{suffix}"

    @staticmethod
    def read_json_file(file_path: Union[str, Path]) -> Any:
        """
        读取 JSON 文件

        Args:
            file_path: 文件路径

        Returns:
            JSON 数据
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")

        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    @staticmethod
    def write_json_file(data: Any, file_path: Union[str, Path],
                        indent: int = 2, ensure_ascii: bool = False) -> None:
        """
        写入 JSON 文件

        Args:
            data: 要写入的数据
            file_path: 文件路径
            indent: 缩进
            ensure_ascii: 是否确保 ASCII
        """
        _ = indent, ensure_ascii
        write_json(file_path, data)

    @staticmethod
    def read_yaml_file(file_path: Union[str, Path]) -> Any:
        """
        读取 YAML 文件

        Args:
            file_path: 文件路径

        Returns:
            YAML 数据
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")

        with open(file_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)

    @staticmethod
    def write_yaml_file(data: Any, file_path: Union[str, Path]) -> None:
        """
        写入 YAML 文件

        Args:
            data: 要写入的数据
            file_path: 文件路径
        """
        file_path = Path(file_path)
        file_path.parent.mkdir(parents=True, exist_ok=True)

        with open(file_path, 'w', encoding='utf-8') as f:
            yaml.dump(data, f, default_flow_style=False, allow_unicode=True)

    @staticmethod
    def read_csv_file(file_path: Union[str, Path],
                      delimiter: str = ',', encoding: str = 'utf-8') -> List[Dict]:
        """
        读取 CSV 文件

        Args:
            file_path: 文件路径
            delimiter: 分隔符
            encoding: 编码

        Returns:
            CSV 数据列表
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")

        data = []
        with open(file_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f, delimiter=delimiter)
            for row in reader:
                data.append(row)

        return data

    @staticmethod
    def write_csv_file(data: List[Dict], file_path: Union[str, Path],
                       fieldnames: List[str] = None, delimiter: str = ',',
                       encoding: str = 'utf-8') -> None:
        """
        写入 CSV 文件

        Args:
            data: 要写入的数据
            file_path: 文件路径
            fieldnames: 字段名列表
            delimiter: 分隔符
            encoding: 编码
        """
        file_path = Path(file_path)
        file_path.parent.mkdir(parents=True, exist_ok=True)

        if not fieldnames and data:
            fieldnames = list(data[0].keys())

        with open(file_path, 'w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=delimiter)
            writer.writeheader()
            writer.writerows(data)

    @staticmethod
    def calculate_md5(file_path: Union[str, Path]) -> str:
        """
        计算文件的 MD5 值

        Args:
            file_path: 文件路径

        Returns:
            MD5 值
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")

        hash_md5 = hashlib.md5()
        with open(file_path, "rb", encoding="utf-8") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)

        return hash_md5.hexdigest()

    @staticmethod
    def wait_until(condition: Callable[[], bool], timeout: float = 10.0,
                   interval: float = 0.5, message: str = None) -> bool:
        """
        等待条件成立

        Args:
            condition: 条件函数
            timeout: 超时时间（秒）
            interval: 检查间隔（秒）
            message: 超时消息

        Returns:
            是否成功
        """
        end_time = time.time() + timeout
        while time.time() < end_time:
            if condition():
                return True
            time.sleep(interval)

        if message:
            logger.warning(f"等待超时: {message}")
        return False

    @staticmethod
    def retry_operation(operation: Callable, max_attempts: int = 3,
                        delay: float = 1.0, exceptions: tuple = (Exception,),
                        backoff: float = 1.5) -> Any:
        """
        重试操作

        Args:
            operation: 操作函数
            max_attempts: 最大尝试次数
            delay: 初始延迟
            exceptions: 需要重试的异常
            backoff: 延迟倍数

        Returns:
            操作结果
        """
        last_exception = None
        for attempt in range(1, max_attempts + 1):
            try:
                return operation()
            except exceptions as e:
                last_exception = e
                if attempt < max_attempts:
                    wait_time = delay * (backoff ** (attempt - 1))
                    logger.warning(
                        f"操作第 {attempt} 次失败，"
                        f"{wait_time:.1f} 秒后重试。错误: {e}"
                    )
                    time.sleep(wait_time)
                else:
                    logger.error(f"操作重试 {max_attempts} 次后仍然失败")
                    raise last_exception

        raise last_exception

    @staticmethod
    def get_caller_info(level: int = 2) -> Dict[str, str]:
        """
        获取调用者信息

        Args:
            level: 调用层级（1 表示直接调用者，2 表示调用者的调用者）

        Returns:
            调用者信息
        """
        frame = inspect.currentframe()
        for _ in range(level):
            if frame:
                frame = frame.f_back

        if frame:
            info = inspect.getframeinfo(frame)
            return {
                "filename": info.filename,
                "function": info.function,
                "lineno": info.lineno,
                "code": info.code_context[0].strip() if info.code_context else "",
            }

        return {}

    @staticmethod
    def validate_url(url: str) -> bool:
        """
        验证 URL 格式

        Args:
            url: URL 字符串

        Returns:
            是否有效
        """
        try:
            result = urlparse(url)
            return all([result.scheme, result.netloc])
        except:
            return False

    @staticmethod
    def normalize_url(base_url: str, url: str) -> str:
        """
        规范化 URL

        Args:
            base_url: 基础 URL
            url: 相对或绝对 URL

        Returns:
            规范化后的 URL
        """
        if Helpers.validate_url(url):
            return url
        return urljoin(base_url, url)

    @staticmethod
    def extract_numbers(text: str) -> List[Union[int, float]]:
        """
        从文本中提取数字

        Args:
            text: 文本

        Returns:
            数字列表
        """
        numbers = []
        # 匹配整数和小数
        pattern = r"-?\d+\.?\d*"
        for match in re.finditer(pattern, text):
            num_str = match.group()
            if '.' in num_str:
                numbers.append(float(num_str))
            else:
                numbers.append(int(num_str))
        return numbers

    @staticmethod
    def extract_emails(text: str) -> List[str]:
        """
        从文本中提取邮箱

        Args:
            text: 文本

        Returns:
            邮箱列表
        """
        pattern = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"
        return re.findall(pattern, text)

    @staticmethod
    def extract_phones(text: str) -> List[str]:
        """
        从文本中提取手机号

        Args:
            text: 文本

        Returns:
            手机号列表
        """
        pattern = r"1[3-9]\d{9}"
        return re.findall(pattern, text)

    @staticmethod
    def format_timestamp(timestamp: float = None,
                         format_str: str = "%Y-%m-%d %H:%M:%S") -> str:
        """
        格式化时间戳

        Args:
            timestamp: 时间戳，None 表示当前时间
            format_str: 格式字符串

        Returns:
            格式化后的时间字符串
        """
        if timestamp is None:
            timestamp = time.time()
        return datetime.fromtimestamp(timestamp).strftime(format_str)

    @staticmethod
    def parse_datetime(datetime_str: str,
                       format_str: str = "%Y-%m-%d %H:%M:%S") -> datetime:
        """
        解析时间字符串

        Args:
            datetime_str: 时间字符串
            format_str: 格式字符串

        Returns:
            datetime 对象
        """
        return datetime.strptime(datetime_str, format_str)

    @staticmethod
    def humanize_size(size_bytes: int) -> str:
        """
        人性化显示文件大小

        Args:
            size_bytes: 字节数

        Returns:
            人性化的大小字符串
        """
        if size_bytes == 0:
            return "0B"

        units = ["B", "KB", "MB", "GB", "TB", "PB"]
        size = float(size_bytes)
        unit_index = 0

        while size >= 1024 and unit_index < len(units) - 1:
            size /= 1024
            unit_index += 1

        return f"{size:.2f} {units[unit_index]}"

    @staticmethod
    def chunk_list(lst: List, chunk_size: int) -> List[List]:
        """
        将列表分块

        Args:
            lst: 原列表
            chunk_size: 每块大小

        Returns:
            分块后的列表
        """
        return [lst[i:i + chunk_size] for i in range(0, len(lst), chunk_size)]

    @staticmethod
    def flatten_list(nested_list: List) -> List:
        """
        扁平化嵌套列表

        Args:
            nested_list: 嵌套列表

        Returns:
            扁平化后的列表
        """
        result = []
        for item in nested_list:
            if isinstance(item, list):
                result.extend(Helpers.flatten_list(item))
            else:
                result.append(item)
        return result


# 创建全局实例
helpers = Helpers()

# 导出常用函数
generate_random_string = helpers.generate_random_string
generate_random_number = helpers.generate_random_number
generate_random_float = helpers.generate_random_float
generate_random_date = helpers.generate_random_date
generate_random_email = helpers.generate_random_email
generate_random_phone = helpers.generate_random_phone
read_json_file = helpers.read_json_file
write_json_file = helpers.write_json_file
read_yaml_file = helpers.read_yaml_file
write_yaml_file = helpers.write_yaml_file
read_csv_file = helpers.read_csv_file
write_csv_file = helpers.write_csv_file
wait_until = helpers.wait_until
retry_operation = helpers.retry_operation

if __name__ == "__main__":
    # 测试助手函数
    print("随机字符串:", generate_random_string(10))
    print("随机整数:", generate_random_number(1, 100))
    print("随机浮点数:", generate_random_float(0, 100, 2))
    print("随机日期:", generate_random_date())
    print("随机邮箱:", generate_random_email())
    print("随机手机号:", generate_random_phone())

    # 测试等待函数
    condition_met = False
    start_time = time.time()


    def test_condition():
        return time.time() - start_time > 2


    print("等待条件成立...")
    result = wait_until(test_condition, timeout=5, message="测试等待")
    print(f"等待结果: {result}")
