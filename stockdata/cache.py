"""内存 TTL 缓存层。

使用 cachetools.TTLCache，按数据类型配置不同的过期时间。
V1 不做线程安全（假设单线程调用）。
"""

from __future__ import annotations

import logging
from functools import wraps
from typing import Any, Callable, TypeVar

from cachetools import TTLCache

from stockdata.config import get_cache_ttl

logger = logging.getLogger("stockdata.cache")

# 全局缓存池
_caches: dict[str, TTLCache] = {}

# 数据类型 → 默认 TTL（秒）
DATA_TTL: dict[str, int] = {
    "quote": 5,        # 行情5秒
    "kline": 300,      # K线5分钟
    "fund_flow": 60,   # 资金流1分钟
    "research_report": 3600,  # 研报1小时
    "news": 1800,      # 新闻30分钟
    "block_info": 300, # 概念板块5分钟
    "board_betting": 60,  # 打板数据1分钟
}


def _get_cache(data_type: str) -> TTLCache:
    """获取或创建指定数据类型的缓存实例。"""
    if data_type not in _caches:
        ttl = get_cache_ttl(data_type) or DATA_TTL.get(data_type, 300)
        # maxsize=0 表示不限制大小
        _caches[data_type] = TTLCache(maxsize=1024, ttl=ttl)
    return _caches[data_type]


def get(data_type: str, key: str) -> Any:
    """从缓存读取。"""
    cache = _get_cache(data_type)
    return cache.get(key)


def set(data_type: str, key: str, value: Any) -> None:
    """写入缓存。"""
    cache = _get_cache(data_type)
    cache[key] = value


def invalidate(data_type: str, key: str) -> None:
    """清除指定缓存键。"""
    cache = _get_cache(data_type)
    cache.pop(key, None)


def clear_all(data_type: str | None = None) -> None:
    """清除所有缓存 / 指定类型的缓存。"""
    if data_type:
        cache = _get_cache(data_type)
        cache.clear()
    else:
        for c in _caches.values():
            c.clear()


def cached(data_type: str):
    """装饰器：自动缓存函数返回值。

    用法:
        @cached("quote")
        def get_quote(code: str) -> Quote:
            ...

    缓存键默认为 data_type + ":" + 参数的字符串拼接。
    如果函数是 force=True 调用则跳过缓存。
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            # force=True 跳过缓存
            if kwargs.pop("force", False):
                return func(*args, **kwargs)

            # 构造缓存键
            key_parts = [str(a) for a in args]
            key_parts.extend(f"{k}={v}" for k, v in sorted(kwargs.items()))
            cache_key = f"{data_type}:{'.'.join(key_parts)}"

            cached_val = get(data_type, cache_key)
            if cached_val is not None:
                return cached_val

            result = func(*args, **kwargs)
            set(data_type, cache_key, result)
            return result
        return wrapper
    return decorator
