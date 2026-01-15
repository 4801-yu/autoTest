"""
数据支撑层（UI 自动化专用）。

职责划分：
- registry：页面/权限/唯一键元数据
- factory：字段语义造数
- validator：造数前输入预校验

使用方式：
    from utils.data import data_factory, data_registry, validator

仅对外导出稳定 Facade 入口，避免散乱函数依赖。
"""

from .factory import DataFactory
from .registry import DataRegistry
from . import validator

data_registry = DataRegistry()
data_factory = DataFactory()

__all__ = ["data_registry", "data_factory", "validator"]
