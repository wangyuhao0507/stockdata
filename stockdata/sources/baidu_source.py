"""百度股市通（gushitong.baidu.com）K线数据源。

HTTP GET，零鉴权，不限流。
优势：返回自带 MA5/MA10/MA20 均价，同时有今日数据（盘中可用）。
覆盖：股票日K线。

注意：不提供实时行情（用腾讯源），不提供分钟级K线。
"""

from __future__ import annotations

import logging
import time
from typing import Any

import requests

from stockdata.sources import register_source
from stockdata.types import KLine

logger = logging.getLogger("stockdata.baidu")

# 请求间隔（百度无硬性限制，但保守设置）
_REQUEST_INTERVAL = 0.3
_last_request = 0.0


def _throttle():
    """百度端限流。"""
    global _last_request
    now = time.time()
    if now - _last_request < _REQUEST_INTERVAL:
        time.sleep(_REQUEST_INTERVAL - (now - _last_request))
    _last_request = time.time()


def _baidu_kline_raw(code: str, ktype: str = "1") -> list[dict] | None:
    """获取百度股市通K线原始数据。

    Args:
        code: 6位股票代码
        ktype: 1=日K, 5=周K, 101=月K

    Returns:
        list[dict] | None: 每根K线的字典列表，或None
    """
    url = "https://finance.pae.baidu.com/selfselect/getstockquotation"
    params = {
        "all": "1", "isIndex": "false", "isBk": "false", "isBlock": "false",
        "isFutures": "false", "isStock": "true", "newFormat": "1",
        "group": "quotation_kline_ab", "finClientType": "pc",
        "code": code, "start_time": "", "ktype": ktype,
    }
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/vnd.finance-web.v1+json",
        "Origin": "https://gushitong.baidu.com",
        "Referer": "https://gushitong.baidu.com/",
    }

    _throttle()
    try:
        resp = requests.get(url, params=params, headers=headers, timeout=15)
        resp.raise_for_status()
        d = resp.json()
    except Exception as e:
        logger.warning("百度K线请求失败 %s: %s", code, e)
        return None

    md = d.get("Result", {}).get("newMarketData", {})
    keys = md.get("keys", [])
    raw_rows = md.get("marketData", "")

    if not keys or not raw_rows:
        return None

    rows = raw_rows.split(";")
    result = []
    for row_str in rows:
        if not row_str.strip():
            continue
        vals = row_str.split(",")
        if len(vals) < 10:
            continue

        try:
            row = {
                "timestamp": int(vals[0]) if vals[0] else 0,
                "date": vals[1] if len(vals) > 1 else "",
                "open": float(vals[2]) if len(vals) > 2 and vals[2] else 0.0,
                "close": float(vals[3]) if len(vals) > 3 and vals[3] else 0.0,
                "high": float(vals[4]) if len(vals) > 4 and vals[4] else 0.0,
                "low": float(vals[5]) if len(vals) > 5 and vals[5] else 0.0,
                "volume": float(vals[6]) if len(vals) > 6 and vals[6] else 0.0,
                "amount": float(vals[7]) if len(vals) > 7 and vals[7] else 0.0,
            }
            # 百度返回包含 MA5/MA10/MA20 均价在第9/11/13字段
            if len(vals) > 11:
                row["ma5"] = float(vals[9]) if vals[9] else 0.0
            if len(vals) > 13:
                row["ma10"] = float(vals[11]) if vals[11] else 0.0
            if len(vals) > 15:
                row["ma20"] = float(vals[13]) if vals[13] else 0.0
            result.append(row)
        except (ValueError, IndexError):
            continue

    return result if result else None


class BaiduSource:
    """百度股市通数据源。"""

    SOURCE_NAME = "baidu"

    def get_kline(self, code: str, count: int = 120, **kwargs: Any) -> list[KLine] | None:
        """获取日K线。

        Args:
            code: 6位股票代码
            count: 需要的K线根数（百度默认返回约120根）

        Returns:
            list[KLine] | None
        """
        rows = _baidu_kline_raw(code)
        if not rows:
            return None

        # 取最近 count 根
        rows = rows[-count:]

        klines = []
        for r in rows:
            klines.append(KLine(
                date=r["date"],
                open=r["open"],
                close=r["close"],
                high=r["high"],
                low=r["low"],
                volume=int(r["volume"]),
                amount=r["amount"],
                code=code,
                source=self.SOURCE_NAME,
            ))
        return klines if klines else None

    def get_quote(self, code: str, **kwargs: Any) -> None:
        """百度不提供实时行情，用腾讯源。"""
        return None

    def get_fund_flow(self, code: str, **kwargs: Any) -> None:
        return None

    def get_news(self, code: str, **kwargs: Any) -> None:
        return None

    def get_research_report(self, code: str, **kwargs: Any) -> None:
        return None

    def get_board_betting(self, **kwargs: Any) -> None:
        return None

    def get_block_info(self, block_name: str, **kwargs: Any) -> None:
        return None

    def stock_screener(self, query: str, **kwargs: Any) -> None:
        return None


register_source("baidu", BaiduSource)
