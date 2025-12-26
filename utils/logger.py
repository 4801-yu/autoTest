"""
日志配置模块
"""
import logging
import sys
from pathlib import Path
from logging.handlers import RotatingFileHandler
from config.settings import settings


class ColoredFormatter(logging.Formatter):
    """彩色日志格式化器"""

    COLORS = {
        'DEBUG': '\033[36m',  # 青色
        'INFO': '\033[32m',  # 绿色
        'WARNING': '\033[33m',  # 黄色
        'ERROR': '\033[31m',  # 红色
        'CRITICAL': '\033[35m',  # 紫色
        'RESET': '\033[0m'  # 重置
    }

    def format(self, record):
        log_message = super().format(record)
        if record.levelname in self.COLORS:
            return f"{self.COLORS[record.levelname]}{log_message}{self.COLORS['RESET']}"
        return log_message


def setup_logger(name: str = None, level: str = None) -> logging.Logger:
    """
    设置日志记录器

    Args:
        name: 日志记录器名称
        level: 日志级别

    Returns:
        配置好的日志记录器
    """
    # 获取配置
    config = settings.LOG_CONFIG
    log_level = level or config["level"]

    # 创建日志记录器
    logger_name = name or __name__
    logger = logging.getLogger(logger_name)
    logger.setLevel(getattr(logging, log_level.upper()))

    # 避免重复添加处理器
    if logger.handlers:
        return logger

    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, log_level.upper()))

    if sys.stdout.isatty():  # 如果是终端，使用彩色格式
        console_formatter = ColoredFormatter(
            fmt=config["format"],
            datefmt=config["date_format"]
        )
    else:
        console_formatter = logging.Formatter(
            fmt=config["format"],
            datefmt=config["date_format"]
        )
    console_handler.setFormatter(console_formatter)

    # 文件处理器（滚动日志）
    file_handler = RotatingFileHandler(
        filename=config["file_path"],
        maxBytes=config["max_size"],
        backupCount=config["backup_count"],
        encoding='utf-8'
    )
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter(
        fmt=config["format"],
        datefmt=config["date_format"]
    )
    file_handler.setFormatter(file_formatter)

    # 添加处理器
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

    return logger


def get_logger(name: str = None) -> logging.Logger:
    """
    获取日志记录器（快捷方法）

    Args:
        name: 日志记录器名称

    Returns:
        日志记录器
    """
    return setup_logger(name)


# 创建根日志记录器
root_logger = get_logger()

if __name__ == "__main__":
    # 测试日志功能
    logger = get_logger("test")
    logger.debug("这是一条调试信息")
    logger.info("这是一条普通信息")
    logger.warning("这是一条警告信息")
    logger.error("这是一条错误信息")
    logger.critical("这是一条严重错误信息")