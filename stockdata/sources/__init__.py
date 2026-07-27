"""数据源注册表。

所有数据源实现都在此注册，router.py 通过 get_source() 按需加载。
注册方式：调用 register_source()，或在此 import 后自动注册。
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger("stockdata.sources")

# 源类注册表
_source_classes: dict[str, type] = {}

# 源实例缓存（延迟加载）
_source_instances: dict[str, Any] = {}


def register_source(name: str, cls: type) -> None:
    """注册一个数据源类。"""
    _source_classes[name] = cls
    logger.debug("注册数据源: %s → %s", name, cls.__name__)


def get_source(name: str) -> Any | None:
    """获取数据源实例（延迟加载，只实例化一次）。"""
    if name in _source_instances:
        return _source_instances[name]

    cls = _source_classes.get(name)
    if cls is None:
        return None

    try:
        instance = cls()
        _source_instances[name] = instance
        return instance
    except Exception as e:
        logger.error("初始化数据源 %s 失败: %s", name, e)
        return None


def list_sources() -> list[str]:
    """列出所有已注册的数据源名称。"""
    return list(_source_classes.keys())


def list_active_sources() -> list[str]:
    """列出已实例化的数据源名称。"""
    return list(_source_instances.keys())


# ── 在此导入数据源模块以触发注册 ──
# 各模块在顶层通过 register_source() 注册自身
# 延迟导入，避免循环依赖

from stockdata.sources import (  # noqa: E402  # isort:skip
    tencent_source,
    mootdx_source,
    eastmoney_source,
    iwencai_source,
    mx_source,
    cls_source,
    wallstreetcn_source,
    iwencai_search_source,
    baidu_source,
)

# 后续数据源在实现后取消注释对应行
# from stockdata.sources import sina_source
# from stockdata.sources import mx_source
# from stockdata.sources import baidu_source
