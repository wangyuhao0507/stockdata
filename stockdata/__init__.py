"""stockdata — 统一数据源聚合层。

将散落的数据源（腾讯、新浪、东财、通达信、百度、问财、妙想）
统一抽象为同一个接口，自动路由 + 自动兜底 + 配额管理。

用法:
    from stockdata import get_quote, get_kline

    # 自动路由+缓存
    quote = get_quote("002335")

    # 强制刷新
    quote = get_quote("002335", force=True)

    # K线
    klines = get_kline("002335")
"""

from __future__ import annotations

import logging

from stockdata.router import (
    get_quote,
    get_kline,
    get_fund_flow,
    get_research_report,
    get_news,
    get_global_news,
    get_telegraph,
    get_board_betting,
    get_block_info,
    stock_screener,
    get_dragon_tiger,
    get_north_flow,
    get_sector_spot,
    get_fund_flow_rank,
    get_index_quote,
    get_index_kline,
    AllSourcesExhausted,
)
from stockdata.types import (
    Quote,
    KLine,
    FundFlow,
    ResearchReport,
    NewsItem,
    StockScreenerResult,
    BoardBettingData,
    BlockInfo,
    DragonTiger,
    NorthFlow,
    SectorSpot,
    FundFlowRankItem,
    IndexData,
)
from stockdata.cache import clear_all, invalidate
from stockdata.quota import quota_manager
from stockdata.diag import run_health_check, print_health_report

# 设置默认 Logger
logger = logging.getLogger("stockdata")

__all__ = [
    # 统一入口
    "get_quote",
    "get_kline",
    "get_fund_flow",
    "get_research_report",
    "get_news",
    "get_global_news",
    "get_telegraph",
    "get_board_betting",
    "get_block_info",
    "stock_screener",
    "get_dragon_tiger",
    "get_north_flow",
    "get_sector_spot",
    "get_fund_flow_rank",
    "get_index_quote",
    "get_index_kline",
    # 诊断
    "run_health_check",
    "print_health_report",
    # 异常
    "AllSourcesExhausted",
    # 数据类型
    "Quote",
    "KLine",
    "FundFlow",
    "ResearchReport",
    "NewsItem",
    "StockScreenerResult",
    "BoardBettingData",
    "BlockInfo",
    "DragonTiger",
    "NorthFlow",
    "SectorSpot",
    "FundFlowRankItem",
    "IndexData",
    # 缓存管理
    "clear_all",
    "invalidate",
    # 配额管理
    "quota_manager",
]
