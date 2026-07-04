"""核心路由 + 自动兜底。

按 config.yaml 定义的优先级链依次尝试各数据源，
失败自动 fallback 到下一源，全部失败则抛 AllSourcesExhausted。
"""

from __future__ import annotations

import logging
from typing import Any, Callable

from stockdata.cache import cached, get as cache_get, set as cache_set
from stockdata.quota import can_call, record_call, force_cooldown, is_alive
from stockdata.sources import get_source
from stockdata.config import get_priority

logger = logging.getLogger("stockdata.router")


class AllSourcesExhausted(Exception):
    """所有数据源均无法获取指定数据。"""


def _call_source(source_name: str, data_type: str,
                 source_method: str, *args: Any,
                 **kwargs: Any) -> Any:
    """调用一个数据源的具体方法，处理配额和异常兜底。

    返回值：
        - 成功：数据对象
        - 失败：None（外部 fallback 用）
    """
    source = get_source(source_name)
    if source is None:
        logger.warning("数据源 %s 未注册", source_name)
        return None

    # 配额检查
    if not can_call(source_name, data_type):
        logger.debug("跳过 %s/%s（配额不足）", source_name, data_type)
        return None

    method = getattr(source, source_method, None)
    if method is None:
        logger.debug("数据源 %s 未实现 %s()", source_name, source_method)
        return None

    try:
        result = method(*args, **kwargs)
        if result is not None:
            record_call(source_name, data_type, ok=True)
            return result
        else:
            # 返回 None 视为"该源不支持此数据"，不记失败
            return None
    except Exception as e:
        err_msg = str(e)
        is_rate_limit = any(token in err_msg.lower()
                           for token in ("429", "too many requests",
                                         "rate limit", "限流", "被拒"))
        record_call(source_name, data_type, ok=False,
                   rate_limited=is_rate_limit)
        logger.warning("%s/%s 失败: %s", source_name, data_type, err_msg)
        return None


def _route(data_type: str, source_method: str, *args: Any,
           force: bool = False, **kwargs: Any) -> Any:
    """通用路由方法。

    Args:
        data_type: 数据类型名（quote/kline/...），用于查优先级链和配额
        source_method: 数据源上的方法名
        args/kwargs: 传给数据源方法的参数
        force: True 则跳过缓存

    Returns:
        成功返回数据对象，失败抛 AllSourcesExhausted
    """
    priority = get_priority(data_type)
    if not priority:
        raise AllSourcesExhausted(
            f"未配置 {data_type}_priority，无法路由"
        )

    # 如果 force=True 且命中缓存，跳过优先链直接强刷新
    # force 传递到底层数据源方法

    last_error: Exception | None = None

    for source_name in priority:
        result = _call_source(
            source_name, data_type, source_method,
            *args, force=force, **kwargs,
        )
        if result is not None:
            return result

    raise AllSourcesExhausted(
        f"所有数据源均无法获取 {data_type}({args}, {kwargs})"
    )


# ── 统一接口（对外暴露）────────────────────────────────

def _try_route(data_type: str, source_method: str, *args: Any,
               **kwargs: Any) -> Any:
    """调用 _route 但优雅处理全源耗尽，返回 None。"""
    try:
        return _route(data_type, source_method, *args, **kwargs)
    except AllSourcesExhausted:
        return None


def get_quote(code: str, force: bool = False) -> Any:
    """获取实时行情，自动路由+兜底。"""
    if not force:
        cached = cache_get("quote", code)
        if cached is not None:
            return cached
    result = _try_route("quote", "get_quote", code, force=force)
    if result is not None:
        cache_set("quote", code, result)
    return result


def get_kline(code: str, frequency: int = 4, count: int = 120,
              force: bool = False) -> Any:
    """获取K线，自动路由+兜底。
    
    frequency:
        0=5分钟  1=15分钟  2=30分钟  3=60分钟  4=日线
    count: 获取K线根数
    """
    cache_key = f"kline:{code}:{frequency}:{count}"
    if not force:
        cached = cache_get("kline", cache_key)
        if cached is not None:
            return cached
    result = _try_route("kline", "get_kline", code,
                        frequency=frequency, count=count, force=force)
    if result is not None:
        cache_set("kline", cache_key, result)
    return result


def get_fund_flow(code: str, force: bool = False) -> Any:
    cache_key = f"fund_flow:{code}"
    if not force:
        cached = cache_get("fund_flow", cache_key)
        if cached is not None:
            return cached
    result = _try_route("fund_flow", "get_fund_flow", code, force=force)
    if result is not None:
        cache_set("fund_flow", cache_key, result)
    return result


def get_research_report(code: str, count: int = 10,
                        force: bool = False) -> Any:
    cache_key = f"research_report:{code}:{count}"
    if not force:
        cached = cache_get("research_report", cache_key)
        if cached is not None:
            return cached
    result = _try_route("research_report", "get_research_report",
                        code, count=count, force=force)
    if result is not None:
        cache_set("research_report", cache_key, result)
    return result


def get_news(code: str, count: int = 10,
             force: bool = False) -> Any:
    cache_key = f"news:{code}:{count}"
    if not force:
        cached = cache_get("news", cache_key)
        if cached is not None:
            return cached
    result = _try_route("news", "get_news", code, count=count, force=force)
    if result is not None:
        cache_set("news", cache_key, result)
    return result


def get_board_betting(force: bool = False) -> Any:
    """获取打板池（涨停/炸板/跌停等）。"""
    if not force:
        cached = cache_get("board_betting", "all")
        if cached is not None:
            return cached
    result = _try_route("board_betting", "get_board_betting", force=force)
    if result is not None:
        cache_set("board_betting", "all", result)
    return result


def get_block_info(block_name: str, force: bool = False) -> Any:
    """获取概念板块成分股。"""
    if not force:
        cached = cache_get("block_info", block_name)
        if cached is not None:
            return cached
    result = _try_route("block_info", "get_block_info",
                        block_name, force=force)
    if result is not None:
        cache_set("block_info", block_name, result)
    return result


def stock_screener(query: str, force: bool = False) -> Any:
    """语义选股。"""
    cache_key = f"stock_screener:{query}"
    if not force:
        cached = cache_get("stock_screener", cache_key)
        if cached is not None:
            return cached
    result = _try_route("stock_screener", "stock_screener",
                        query, force=force)
    if result is not None:
        cache_set("stock_screener", cache_key, result)
    return result


# ── 新增统一接口 ─────────────────────────────


def get_dragon_tiger(trade_date: str | None = None,
                     force: bool = False) -> Any:
    """获取龙虎榜数据。"""
    cache_key = f"dragon_tiger:{trade_date or 'today'}"
    if not force:
        cached = cache_get("dragon_tiger", cache_key)
        if cached is not None:
            return cached
    result = _try_route("dragon_tiger", "get_dragon_tiger",
                        trade_date=trade_date, force=force)
    if result is not None:
        cache_set("dragon_tiger", cache_key, result)
    return result


def get_north_flow(force: bool = False) -> Any:
    """获取北向资金日频数据。"""
    if not force:
        cached = cache_get("north_flow", "all")
        if cached is not None:
            return cached
    result = _try_route("north_flow", "get_north_flow", force=force)
    if result is not None:
        cache_set("north_flow", "all", result)
    return result


def get_sector_spot(sector_type: str = "行业板块",
                    force: bool = False) -> Any:
    """获取板块涨跌幅排行。"""
    cache_key = f"sector_spot:{sector_type}"
    if not force:
        cached = cache_get("sector_spot", cache_key)
        if cached is not None:
            return cached
    result = _try_route("sector_spot", "get_sector_spot",
                        sector_type=sector_type, force=force)
    if result is not None:
        cache_set("sector_spot", cache_key, result)
    return result


def get_fund_flow_rank(limit: int = 100, force: bool = False) -> Any:
    """获取主力资金流入排行。"""
    cache_key = f"fund_flow_rank:{limit}"
    if not force:
        cached = cache_get("fund_flow_rank", cache_key)
        if cached is not None:
            return cached
    result = _try_route("fund_flow_rank", "get_fund_flow_rank",
                        limit=limit, force=force)
    if result is not None:
        cache_set("fund_flow_rank", cache_key, result)
    return result


def get_index_quote(code: str, force: bool = False) -> Any:
    """获取指数实时行情。"""
    cache_key = f"index_quote:{code}"
    if not force:
        cached = cache_get("index_quote", cache_key)
        if cached is not None:
            return cached
    result = _try_route("index_quote", "get_index_quote",
                        code=code, force=force)
    if result is not None:
        cache_set("index_quote", cache_key, result)
    return result


def get_index_kline(code: str, frequency: int = 101,
                    count: int = 5, force: bool = False) -> Any:
    """获取指数K线。"""
    cache_key = f"index_kline:{code}:{frequency}:{count}"
    if not force:
        cached = cache_get("index_kline", cache_key)
        if cached is not None:
            return cached
    result = _try_route("index_kline", "get_index_kline",
                        code=code, frequency=frequency,
                        count=count, force=force)
    if result is not None:
        cache_set("index_kline", cache_key, result)
    return result
