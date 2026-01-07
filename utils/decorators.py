"""
装饰器模块
"""
import time
import functools
from typing import Callable, Any
from functools import wraps

from utils.logger import get_logger

logger = get_logger("decorators")


def retry(max_attempts: int = 3, delay: float = 1.0,
          exceptions: tuple = (Exception,), backoff: float = 1.5):
    """
    重试装饰器

    Args:
        max_attempts: 最大重试次数
        delay: 初始延迟时间（秒）
        exceptions: 需要重试的异常类型
        backoff: 延迟倍数

    Returns:
        装饰器函数
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_attempts:
                        wait_time = delay * (backoff ** (attempt - 1))
                        logger.warning(
                            f"函数 {func.__name__} 第 {attempt} 次执行失败，"
                            f"{wait_time:.1f} 秒后重试。错误: {e}"
                        )
                        time.sleep(wait_time)
                    else:
                        logger.error(
                            f"函数 {func.__name__} 重试 {max_attempts} 次后仍然失败"
                        )
                        raise last_exception
            raise last_exception

        return wrapper

    return decorator


def timeout(timeout_seconds: float):
    """
    超时装饰器

    Args:
        timeout_seconds: 超时时间（秒）

    Returns:
        装饰器函数
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            import signal

            def timeout_handler(signum, frame):
                raise TimeoutError(f"函数 {func.__name__} 执行超时 ({timeout_seconds} 秒)")

            # 设置信号处理器
            signal.signal(signal.SIGALRM, timeout_handler)
            signal.alarm(int(timeout_seconds))

            try:
                result = func(*args, **kwargs)
            finally:
                signal.alarm(0)  # 取消定时器

            return result

        return wrapper

    return decorator


def log_execution(level: str = "INFO"):
    """
    记录函数执行的装饰器

    Args:
        level: 日志级别

    Returns:
        装饰器函数
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            log_func = getattr(logger, level.lower(), logger.info)

            # 记录开始
            log_func(f"开始执行函数: {func.__name__}")

            try:
                result = func(*args, **kwargs)
                elapsed = time.time() - start_time

                # 记录成功
                log_func(
                    f"函数 {func.__name__} 执行成功，"
                    f"耗时: {elapsed:.3f} 秒"
                )
                return result
            except Exception as e:
                elapsed = time.time() - start_time

                # 记录失败
                logger.error(
                    f"函数 {func.__name__} 执行失败，"
                    f"耗时: {elapsed:.3f} 秒，错误: {e}"
                )
                raise

        return wrapper

    return decorator


def with_menu(func: Callable) -> Callable:
    """
    菜单导航装饰器

    支持 path/menu_path 作为参数传入。
    """

    @wraps(func)
    def wrapper(self, *args, **kwargs):
        menu_path = kwargs.get("menu_path") or kwargs.get("path")

        if menu_path is None and args:
            if hasattr(args[0], "goto") and len(args) >= 3:
                menu_path = args[2]
            elif isinstance(args[0], (list, tuple)):
                menu_path = args[0]

        if menu_path is not None:
            if hasattr(self, "navigate_to"):
                self.navigate_to(menu_path)
            elif hasattr(self, "_navigate_to_page"):
                self._navigate_to_page(menu_path)
            else:
                logger.warning("未找到 navigate_to 方法，跳过菜单导航")
        else:
            logger.warning("未提供菜单路径，跳过菜单导航")

        return func(self, *args, **kwargs)

    return wrapper


def screenshot_on_failure(func: Callable) -> Callable:
    """
    失败时截图的装饰器

    Args:
        func: 被装饰的函数

    Returns:
        装饰后的函数
    """

    @wraps(func)
    def wrapper(self, *args, **kwargs):
        from config.settings import settings
        from datetime import datetime

        try:
            return func(self, *args, **kwargs)
        except Exception as e:
            # 检查是否有 page 对象
            page = None
            for arg in args:
                if hasattr(arg, 'screenshot'):
                    page = arg
                    break

            if page and hasattr(self, 'page'):
                page = self.page

            if page:
                # 生成截图文件名
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                test_name = func.__name__
                filename = f"{test_name}_{timestamp}.png"
                screenshot_path = settings.SCREENSHOTS_DIR / filename

                # 截图
                try:
                    page.screenshot(path=str(screenshot_path), full_page=True)
                    logger.error(f"测试失败，截图已保存: {screenshot_path}")
                except Exception as screenshot_error:
                    logger.error(f"截图失败: {screenshot_error}")

            # 重新抛出异常
            raise e

    return wrapper


def validate_arguments(**validators):
    """
    参数验证装饰器

    Args:
        validators: 验证器字典，key 为参数名，value 为验证函数

    Returns:
        装饰器函数
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            # 获取函数签名
            import inspect
            sig = inspect.signature(func)
            bound_args = sig.bind(*args, **kwargs)
            bound_args.apply_defaults()

            # 验证参数
            for param_name, validator in validators.items():
                if param_name in bound_args.arguments:
                    value = bound_args.arguments[param_name]
                    if not validator(value):
                        raise ValueError(
                            f"参数 {param_name} 验证失败: {value}"
                        )

            return func(*args, **kwargs)

        return wrapper

    return decorator


class Singleton:
    """
    单例装饰器类
    """
    _instances = {}

    def __init__(self, cls):
        self._cls = cls

    def __call__(self, *args, **kwargs):
        if self._cls not in self._instances:
            self._instances[self._cls] = self._cls(*args, **kwargs)
        return self._instances[self._cls]


# 使用示例
if __name__ == "__main__":
    @retry(max_attempts=3, delay=1)
    @log_execution("DEBUG")
    def example_function(x, y):
        """示例函数"""
        return x + y


    result = example_function(10, 20)
    print(f"结果: {result}")
