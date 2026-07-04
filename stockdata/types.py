"""统一数据类型定义。

所有数据源返回统一格式，调用方不关心背后是哪个源。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Quote:
    """统一行情"""
    code: str            # 6位代码
    name: str            # 名称
    price: float         # 当前价
    last_close: float    # 昨收
    open: float          # 今开
    high: float          # 最高
    low: float           # 最低
    change_pct: float    # 涨跌幅 %
    change_amt: float    # 涨跌额
    volume: int          # 成交量（股/份）
    amount: float        # 成交额（元）
    source: str          # 数据源标记："mootdx"/"tencent"/"sina"/"eastmoney"


@dataclass
class KLine:
    """统一K线"""
    code: str
    date: str            # "2026-07-03"
    open: float
    close: float
    high: float
    low: float
    volume: int
    amount: float
    ma5: float | None = None   # 5日均线（百度源有，其他可能None）
    ma10: float | None = None
    ma20: float | None = None
    source: str = ""


@dataclass
class FundFlow:
    """统一资金流"""
    code: str
    name: str
    main_net: float      # 主力净流入（元）
    retail_net: float    # 散户净流入（元）
    main_pct: float      # 主力净占比 %
    date: str
    source: str


@dataclass
class ResearchReport:
    """统一研报"""
    title: str               # 研报标题
    org: str                 # 机构名称
    rating: str              # 评级："买入"/"增持"/"中性"/"减持"/"卖出"
    rating_change: str | None = None  # 评级变动，None=维持
    date: str = ""           # "2026-07-03"
    target_price: float | None = None  # 目标价，None=未给出
    summary: str = ""        # 核心摘要（≤500字）
    url: str | None = None   # 原文链接
    source: str = ""


@dataclass
class NewsItem:
    """统一新闻/快讯"""
    title: str
    content: str             # 正文/摘要
    pub_time: str            # "2026-07-03 14:30:00"
    category: str = ""       # "公告"/"研报"/"快讯"/"行业新闻"
    tags: list[str] = field(default_factory=list)
    url: str | None = None
    source: str = ""


@dataclass
class StockScreenerResult:
    """统一选股结果"""
    query: str               # 原始查询语句
    stocks: list[str]        # 结果股票代码列表
    raw_count: int = 0       # 原始命中数
    extra: dict[str, Any] = field(default_factory=dict)  # 附加字段
    source: str = ""


@dataclass
class BoardBettingData:
    """统一打板数据（涨停/炸板/跌停/昨涨停）"""
    board_type: str          # "zt"涨停 / "zb"炸板 / "dt"跌停 / "zt_yesterday"昨涨停
    stocks: list[str]        # 股票列表
    update_time: str = ""
    source: str = ""


@dataclass
class BlockInfo:
    """统一概念板块"""
    block_name: str          # 板块名："人工智能"
    block_code: str          # 板块代码（东财内部）
    stocks: list[str]        # 成分股列表
    change_pct: float | None = None  # 板块涨跌幅
    source: str = ""


@dataclass
class DragonTiger:
    """统一龙虎榜数据"""
    trade_date: str          # 交易日期 "2026-07-03"
    code: str                # 股票代码
    name: str                # 股票名称
    buy_amount: float        # 买入额（元）
    sell_amount: float       # 卖出额（元）
    net_amount: float        # 净额（元）
    reason: str              # 上榜原因
    source: str = ""


@dataclass
class NorthFlow:
    """统一北向资金数据"""
    date: str                # 日期
    net_amount: float        # 当日净流入（元）
    sh_net: float = 0.0      # 沪股通净流入
    sz_net: float = 0.0      # 深股通净流入
    cumulative: float = 0.0  # 累计净流入
    source: str = ""


@dataclass
class SectorSpot:
    """统一板块行情排行"""
    sector_name: str         # 板块名
    sector_type: str         # "行业板块"/"概念板块"/"地域板块"
    change_pct: float        # 涨跌幅 %
    up_count: int            # 上涨家数
    down_count: int          # 下跌家数
    leader_code: str = ""    # 领涨股代码
    leader_name: str = ""    # 领涨股名称
    leader_change: float = 0.0  # 领涨股涨跌幅
    source: str = ""


@dataclass
class FundFlowRankItem:
    """统一资金流排行条目"""
    code: str                # 股票代码
    name: str                # 股票名称
    main_net: float          # 主力净流入（元）
    change_pct: float        # 涨跌幅 %
    price: float = 0.0       # 最新价
    source: str = ""


@dataclass
class IndexData:
    """统一指数行情"""
    code: str                # 指数代码 "000001"
    name: str                # 指数名称 "上证指数"
    price: float             # 当前点数
    change_pct: float        # 涨跌幅 %
    open: float = 0.0        # 今开
    high: float = 0.0        # 最高
    low: float = 0.0         # 最低
    volume: int = 0          # 成交量
    amount: float = 0.0      # 成交额
    source: str = ""
