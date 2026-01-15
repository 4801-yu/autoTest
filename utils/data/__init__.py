"""
数据支撑层（UI 自动化专用）\n
职责划分：\n
- registry：页面/权限/唯一键元数据\n
- factory：字段语义造数\n
- validator：造数前输入预校验\n
使用方式：\n
    from utils.data import data_factory, data_registry, validator\n
仅对外导出稳定 Facade 入口，避免散乱函数依赖。\n
"""

from .factory import DataFactory
from .registry import DataRegistry
from . import validator

data_registry = DataRegistry()
data_factory = DataFactory()

__all__ = ["data_registry", "data_factory", "validator"]
