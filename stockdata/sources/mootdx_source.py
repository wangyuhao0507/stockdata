"""mootdx（通达信 TCP）数据源。

TCP 二进制协议，连通达信服务器(7709)，无需注册，不封IP。
支持：实时行情（46字段）、K线（日/周/月/分钟线）、逐笔成交。
"""

from __future__ import annotations

import logging
from typing import Any

import pandas as pd

from stockdata.sources import register_source
from stockdata.sources.common import tdx_client
from stockdata.types import Quote, KLine

logger = logging.getLogger("stockdata.mootdx")


class MootdxSource:
    """通达信数据源。"""

    SOURCE_NAME = "mootdx"
    _name_cache: dict[str, str] | None = None

    @classmethod
    def _load_names(cls) -> dict[str, str]:
        """从通达信加载股票名称缓存（懒加载）。"""
        if cls._name_cache is not None:
            return cls._name_cache
        cache: dict[str, str] = {}
        try:
            from mootdx.quotes import Quotes
            client = Quotes.factory(market="std")
            for market in (0, 1):
                df = client.stocks(market=market)
                if df is not None and not df.empty and "code" in df.columns and "name" in df.columns:
                    for _, r in df.iterrows():
                        cache[str(r["code"]).zfill(6)] = str(r["name"])
            logger.info("已加载 %d 只股票名称缓存", len(cache))
        except Exception as e:
            logger.warning("股票名称缓存加载失败: %s", e)
        cls._name_cache = cache
        return cache

    def _get_name(self, code: str) -> str:
        """获取股票名称，优先从 mootdx 自身缓存查找。"""
        cache = self._load_names()
        return cache.get(code, code)

    def get_quote(self, code: str, **kwargs: Any) -> Quote | None:
        """获取实时报价（46字段）。"""
        try:
            client = tdx_client()
            df = client.quotes(symbol=[code])
            if df is None or df.empty:
                return None
            # df 是多行 DataFrame，只取第一行
            row = df.iloc[0]
            p = float(row.get("price", 0))
            lc = float(row.get("last_close", 0))
            return Quote(
                code=code,
                name=row.get("name", self._get_name(code)),
                price=p,
                last_close=lc,
                open=float(row.get("open", 0)),
                high=float(row.get("high", 0)),
                low=float(row.get("low", 0)),
                change_pct=round((p - lc) / lc * 100, 2) if lc != 0 else 0.0,
                change_amt=round(p - lc, 2),
                volume=int(row.get("vol", 0)),
                amount=float(row.get("amount", 0)),
                source=self.SOURCE_NAME,
            )
        except Exception as e:
            logger.warning("mootdx 行情请求失败 %s: %s", code, e)
            return None

    def get_kline(self, code: str, frequency: int = 4,
                  count: int = 120, **kwargs: Any) -> list[KLine] | None:
        """获取K线数据。

        Args:
            code: 股票代码（6位数字）
            frequency: 0=5分钟 1=15分钟 2=30分钟 3=60分钟(1小时)
                       4=日线 5=周线 6=月线 8=1分钟 9=日线(默认)
            count: 获取根数

        Returns:
            list[KLine] | None
        """
        try:
            from mootdx.consts import MARKET_SH, MARKET_SZ

            # 判断市场
            prefix = code[:1]
            if prefix in ("6", "9") or code.startswith("688"):
                market = MARKET_SH
            elif code.startswith("8"):
                market = 0  # 北交所
            else:
                market = MARKET_SZ

            client = tdx_client()
            # bars 返回 pandas DataFrame
            df = client.bars(symbol=code, frequency=frequency,
                             offset=count, market=market)
            if df is None or df.empty:
                return None

            bars = []
            for _, row in df.iterrows():
                bars.append(KLine(
                    code=code,
                    date=str(row.get("datetime", "")),
                    open=float(row.get("open", 0)),
                    close=float(row.get("close", 0)),
                    high=float(row.get("high", 0)),
                    low=float(row.get("low", 0)),
                    volume=int(row.get("vol", 0)),
                    amount=float(row.get("amount", 0)),
                    source=self.SOURCE_NAME,
                ))
            # mootdx 返回从旧到新，取最新的 count 条
            return bars[-count:] if bars else None

        except Exception as e:
            logger.warning("mootdx K线请求失败 %s (freq=%s): %s",
                          code, frequency, e)
            return None

    def get_fund_flow(self, code: str, **kwargs: Any) -> None:
        return None
    def get_research_report(self, code: str, **kwargs: Any) -> None:
        return None
    def get_news(self, code: str, **kwargs: Any) -> None:
        return None
    def get_board_betting(self, **kwargs: Any) -> None:
        return None
    def get_block_info(self, block_name: str, **kwargs: Any) -> None:
        return None
    def stock_screener(self, query: str, **kwargs: Any) -> None:
        return None


register_source("mootdx", MootdxSource)
