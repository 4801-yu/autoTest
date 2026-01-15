"""
数据支撑层（UI 自动化专用）。

职责划分：
- registry：页面/权限/唯一键元数据
- factory：字段语义造数
- generator：模板渲染（不替代 factory）
- validator：造数前输入预校验

使用方式（稳定入口）：
    from utils.data import data_factory, data_registry, validator
    # 如需模板渲染：
    from utils.data import template_generator
"""

from .factory import DataFactory
from .registry import DataRegistry
from .generator import TemplateGenerator
from . import validator

data_registry = DataRegistry()
data_factory = DataFactory()
template_generator = TemplateGenerator()

__all__ = ["data_registry", "data_factory", "template_generator", "validator"]
