"""东方财富（eastmoney.com）数据源。

提供东财独有数据：资金流、研报、个股新闻、打板池、概念板块。
所有请求走 em_get() 限流会话。
"""

from __future__ import annotations

import logging
from datetime import datetime, date
from typing import Any

from stockdata.sources import register_source
from stockdata.sources.common import em_get
from stockdata.types import (
    FundFlow, ResearchReport, NewsItem,
    BoardBettingData, BlockInfo,
    DragonTiger, NorthFlow, SectorSpot,
    FundFlowRankItem, IndexData, KLine,
)

logger = logging.getLogger("stockdata.eastmoney")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
      "AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0.0.0 Safari/537.36")

ZTB_UT = "7eea3edcaed734bea9cbfc24409ed989"
REPORT_API = "https://reportapi.eastmoney.com/report/list"


def _secid(code: str) -> str:
    """股票代码 → 东财 secid 格式。"""
    # 6=上证主板, 9=上证B股, 5=上证ETF/可转债（含688科创板ETF）
    return f"1.{code}" if code.startswith(("6", "9", "5")) else f"0.{code}"


class EastmoneySource:
    """东方财富数据源。"""

    SOURCE_NAME = "eastmoney"

    # ── 资金流 ────────────────────────────────

    def get_fund_flow(self, code: str, **kwargs: Any) -> FundFlow | None:
        """获取个股资金流（当日盘中分钟级）。"""
        try:
            url = "https://push2.eastmoney.com/api/qt/stock/fflow/kline/get"
            params = {
                "secid": _secid(code),
                "klt": 1,
                "fields1": "f1,f2,f3,f7",
                "fields2": "f51,f52,f53,f54,f55,f56,f57",
            }
            headers = {
                "User-Agent": UA,
                "Referer": "https://quote.eastmoney.com/",
                "Origin": "https://quote.eastmoney.com",
            }
            r = em_get(url, params=params, headers=headers, timeout=10)
            d = r.json()
            klines = d.get("data", {}).get("klines", [])
            if not klines:
                return None

            # 统计全天累计主力净流入
            total_main = 0.0
            total_retail = 0.0  # small + mid
            last_row = None
            for line in klines:
                parts = line.split(",")
                if len(parts) >= 6:
                    main_net = float(parts[1])
                    small_net = float(parts[2])
                    mid_net = float(parts[3])
                    total_main += main_net
                    total_retail += small_net + mid_net
                    last_row = parts

            today_str = datetime.now().strftime("%Y-%m-%d")
            if last_row:
                return FundFlow(
                    code=code,
                    name="",
                    main_net=total_main,
                    retail_net=total_retail,
                    main_pct=0.0,  # 需总成交额计算
                    date=today_str,
                    source=self.SOURCE_NAME,
                )
            return None
        except Exception as e:
            logger.warning("东财资金流请求失败 %s: %s", code, e)
            return None

    # ── 研报 ──────────────────────────────────

    def get_research_report(self, code: str, count: int = 10,
                            **kwargs: Any) -> list[ResearchReport] | None:
        """获取个股研报列表。"""
        try:
            records = []
            pages_needed = max(1, count // 100 + 1)
            for page in range(1, pages_needed + 1):
                params = {
                    "industryCode": "*", "pageSize": "100", "industry": "*",
                    "rating": "*", "ratingChange": "*",
                    "beginTime": "2000-01-01", "endTime": "2030-01-01",
                    "pageNo": str(page), "fields": "", "qType": "0",
                    "orgCode": "", "code": code, "rcode": "",
                    "p": str(page), "pageNum": str(page),
                }
                r = em_get(REPORT_API, params=params,
                           headers={"Referer": "https://data.eastmoney.com/"},
                           timeout=30)
                d = r.json()
                rows = d.get("data") or []
                if not rows:
                    break
                records.extend(rows)
                if len(records) >= count:
                    break

            if not records:
                return None

            reports = []
            for r in records[:count]:
                reports.append(ResearchReport(
                    title=r.get("title", ""),
                    org=r.get("orgSName", ""),
                    rating=r.get("emRatingName", ""),
                    rating_change=None,
                    date=(r.get("publishDate") or "")[:10],
                    target_price=None,
                    summary="",
                    url=None,
                    source=self.SOURCE_NAME,
                ))
            return reports
        except Exception as e:
            logger.warning("东财研报请求失败 %s: %s", code, e)
            return None

    # ── 个股新闻 ──────────────────────────────

    def get_news(self, code: str, count: int = 10,
                 **kwargs: Any) -> list[NewsItem] | None:
        """获取个股相关新闻。"""
        try:
            headers = {
                "User-Agent": UA,
                "Referer": "https://quote.eastmoney.com/",
            }
            params = {
                "code": code,
                "pageSize": str(count),
            }
            r = em_get(
                "https://np-anotice-stock.eastmoney.com/api/security/annotes/main",
                params=params, headers=headers, timeout=10,
            )
            d = r.json()
            items = d.get("data", [])
            if not items:
                return None

            news = []
            for item in items:
                news.append(NewsItem(
                    title=item.get("noticeTitle", ""),
                    content=item.get("noticeContent", ""),
                    pub_time=item.get("publicDate", ""),
                    category="公告" if item.get("noticeType") == "notice" else "新闻",
                    tags=[],
                    url=None,
                    source=self.SOURCE_NAME,
                ))
            return news
        except Exception as e:
            logger.warning("东财新闻请求失败 %s: %s", code, e)
            return None

    # ── 打板池 ────────────────────────────────

    def get_board_betting(self, **kwargs: Any) -> list[BoardBettingData] | None:
        """获取今日打板数据（涨停/炸板/跌停/昨涨停）。"""
        today_str = datetime.now().strftime("%Y%m%d")
        try:
            results = []
            for endpoint, sort, btype in [
                ("getTopicZTPool", "fbt:asc", "zt"),
                ("getTopicZBPool", "fbt:asc", "zb"),
                ("getTopicDTPool", "fund:asc", "dt"),
                ("getYesterdayZTPool", "zs:desc", "zt_yesterday"),
            ]:
                pool = self._em_zt_api(endpoint, sort, today_str)
                stocks = [p.get("c", "") for p in pool if p.get("c")]
                results.append(BoardBettingData(
                    board_type=btype,
                    stocks=stocks,
                    update_time=datetime.now().strftime("%Y-%m-%d %H:%M"),
                    source=self.SOURCE_NAME,
                ))
            return results
        except Exception as e:
            logger.warning("东财打板数据请求失败: %s", e)
            return None

    def _em_zt_api(self, endpoint: str, sort: str, date_str: str) -> list[dict]:
        """东财涨停板行情中心通用请求。"""
        url = f"https://push2ex.eastmoney.com/{endpoint}"
        params = {
            "ut": ZTB_UT, "dpt": "wz.ztzt", "Pageindex": 0,
            "pagesize": 10000, "sort": sort, "date": date_str,
        }
        headers = {"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"}
        try:
            r = em_get(url, params=params, headers=headers, timeout=10)
            return (r.json().get("data") or {}).get("pool") or []
        except Exception as e:
            logger.warning("东财打板API %s 请求失败: %s", endpoint, e)
            return []

    # ── 概念板块 ──────────────────────────────

    def get_block_info(self, block_name: str,
                       **kwargs: Any) -> BlockInfo | None:
        """获取概念板块成分股。"""
        try:
            url = "https://push2.eastmoney.com/api/qt/clist/get"
            params = {
                "pn": "1", "pz": "500", "po": "1", "np": "1",
                "fs": f"b:{block_name}",
                "fields": "f12,f14",
                "fid": "f3",
            }
            headers = {
                "User-Agent": UA,
                "Referer": "https://quote.eastmoney.com/",
            }
            r = em_get(url, params=params, headers=headers, timeout=10)
            d = r.json()
            items = d.get("data", {}).get("diff", [])
            if not items:
                return None
            stocks = [item.get("f12", "") for item in items if item.get("f12")]
            return BlockInfo(
                block_name=block_name,
                block_code=block_name,
                stocks=stocks,
                change_pct=None,
                source=self.SOURCE_NAME,
            )
        except Exception as e:
            logger.warning("东财概念板块请求失败 %s: %s", block_name, e)
            return None

    # ── 龙虎榜 ────────────────────────────────

    def get_dragon_tiger(self, trade_date: str | None = None,
                         **kwargs: Any) -> list[DragonTiger] | None:
        """获取龙虎榜数据。"""
        dt = trade_date or datetime.now().strftime("%Y-%m-%d")
        try:
            url = "https://push2.eastmoney.com/api/qt/clist/get"
            params = {
                "pn": "1", "pz": "500", "po": "1", "np": "1",
                "ut": ZTB_UT,
                "fltt": "2", "invt": "2",
                "fid": "f62", "fs": "m:0+t:13",
                "fields": "f12,f14,f2,f3,f62,f63,f64,f65,f71,f72,f73,f74,f75,f76,f77,f78,f79,f80,f81,f82,f83,f84,f85,f86,f87,f88,f89,f90,f91,f92,f93,f94,f95,f96,f97,f98,f99,f100,f101,f102,f103,f104,f105,f106,f107,f108,f109,f110,f111,f112,f113,f114,f115,f116,f117,f118,f119,f120,f121,f122,f123,f124,f125,f126",
                "_": str(int(datetime.now().timestamp() * 1000)),
            }
            headers = {"User-Agent": UA, "Referer": "https://data.eastmoney.com/"}
            r = em_get(url, params=params, headers=headers, timeout=10)
            items = (r.json().get("data") or {}).get("diff") or []
            if not items:
                return None

            results = []
            for item in items:
                results.append(DragonTiger(
                    trade_date=dt,
                    code=item.get("f12", ""),
                    name=item.get("f14", ""),
                    buy_amount=float(item.get("f62", 0) or 0),
                    sell_amount=float(item.get("f63", 0) or 0),
                    net_amount=float(item.get("f64", 0) or 0),
                    reason=item.get("f71", "") or "",
                    source=self.SOURCE_NAME,
                ))
            return results
        except Exception as e:
            logger.warning("东财龙虎榜请求失败: %s", e)
            return None

    # ── 北向资金 ──────────────────────────────

    def get_north_flow(self, **kwargs: Any) -> list[NorthFlow] | None:
        """获取北向资金日频数据（近30天）。"""
        try:
            url = "https://push2.eastmoney.com/api/qt/kamt.kline/get"
            params = {
                "fields1": "f1,f2,f3,f4,f5,f6",
                "fields2": "f51,f52,f53,f54,f55",
                "klt": "101", "lmt": "30",
            }
            headers = {"User-Agent": UA, "Referer": "https://data.eastmoney.com/"}
            r = em_get(url, params=params, headers=headers, timeout=10)
            klines = (r.json().get("data") or {}).get("klines") or []
            if not klines:
                return None

            results = []
            for line in klines:
                parts = line.split(",")
                if len(parts) >= 5:
                    results.append(NorthFlow(
                        date=parts[0][:10],
                        net_amount=float(parts[1]),
                        sh_net=float(parts[2]),
                        sz_net=float(parts[3]),
                        cumulative=float(parts[4]),
                        source=self.SOURCE_NAME,
                    ))
            return results
        except Exception as e:
            logger.warning("东财北向资金请求失败: %s", e)
            return None

    # ── 板块行情排行 ──────────────────────────

    def get_sector_spot(self, sector_type: str = "行业板块",
                        **kwargs: Any) -> list[SectorSpot] | None:
        """获取板块涨跌幅排行。

        Args:
            sector_type: "行业板块"/"概念板块"/"地域板块"
        """
        fs_map = {
            "行业板块": "m:90+t:2",
            "概念板块": "m:90+t:3",
            "地域板块": "m:90+t:1",
        }
        fs = fs_map.get(sector_type, "m:90+t:2")
        try:
            url = "https://push2.eastmoney.com/api/qt/clist/get"
            params = {
                "pn": "1", "pz": "200", "po": "1", "np": "1",
                "ut": ZTB_UT, "fltt": "2", "invt": "2",
                "fid": "f3", "fs": fs,
                "fields": "f12,f14,f2,f3,f4,f8,f104,f105,f128,f127,f140,f136",
            }
            headers = {"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"}
            r = em_get(url, params=params, headers=headers, timeout=10)
            items = (r.json().get("data") or {}).get("diff") or []
            if not items:
                return None

            results = []
            for item in items:
                results.append(SectorSpot(
                    sector_name=item.get("f14", ""),
                    sector_type=sector_type,
                    change_pct=float(item.get("f3", 0) or 0),
                    up_count=int(item.get("f104", 0) or 0),
                    down_count=int(item.get("f105", 0) or 0),
                    source=self.SOURCE_NAME,
                ))
            return results
        except Exception as e:
            logger.warning("东财板块排行请求失败: %s", e)
            return None

    # ── 资金流排行 ────────────────────────────

    def get_fund_flow_rank(self, limit: int = 100,
                           **kwargs: Any) -> list[FundFlowRankItem] | None:
        """获取主力资金流入排行。"""
        try:
            url = "https://push2.eastmoney.com/api/qt/clist/get"
            params = {
                "pn": "1", "pz": str(limit), "po": "1", "np": "1",
                "ut": ZTB_UT, "fltt": "2", "invt": "2",
                "fid": "f62", "fs": "m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23",
                "fields": "f12,f14,f2,f3,f62,f184",
            }
            headers = {"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"}
            r = em_get(url, params=params, headers=headers, timeout=10)
            items = (r.json().get("data") or {}).get("diff") or []
            if not items:
                return None

            results = []
            for item in items:
                results.append(FundFlowRankItem(
                    code=item.get("f12", ""),
                    name=item.get("f14", ""),
                    main_net=float(item.get("f62", 0) or 0),
                    change_pct=float(item.get("f3", 0) or 0),
                    price=float(item.get("f2", 0) or 0),
                    source=self.SOURCE_NAME,
                ))
            return results
        except Exception as e:
            logger.warning("东财资金流排行请求失败: %s", e)
            return None

    # ── 指数行情 ──────────────────────────────

    def get_index_quote(self, code: str, **kwargs: Any) -> IndexData | None:
        """获取指数实时行情。"""
        try:
            url = "https://push2.eastmoney.com/api/qt/stock/get"
            secid = f"1.{code}" if code.startswith(("0", "1")) else f"0.{code}"
            params = {
                "secid": secid, "ut": ZTB_UT,
                "fields": "f43,f44,f45,f46,f47,f48,f50,f57,f58,f169,f170,f171",
            }
            headers = {"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"}
            r = em_get(url, params=params, headers=headers, timeout=10)
            d = r.json().get("data") or {}
            price = float(d.get("f43", 0) or 0)
            if price == 0:
                return None
            return IndexData(
                code=code,
                name=d.get("f58", "") or "",
                price=price,
                change_pct=float(d.get("f170", 0) or 0),
                open=float(d.get("f46", 0) or 0),
                high=float(d.get("f44", 0) or 0),
                low=float(d.get("f45", 0) or 0),
                volume=int(d.get("f47", 0) or 0),
                amount=float(d.get("f48", 0) or 0),
                source=self.SOURCE_NAME,
            )
        except Exception as e:
            logger.warning("东财指数行情请求失败 %s: %s", code, e)
            return None

    def get_index_kline(self, code: str, frequency: int = 101,
                        count: int = 5, **kwargs: Any) -> list[IndexData] | None:
        """获取指数K线。

        Args:
            code: 指数代码
            frequency: 101=日K, 102=周K, 103=月K
            count: 根数
        """
        try:
            url = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
            secid = f"1.{code}" if code.startswith(("0", "1")) else f"0.{code}"
            params = {
                "secid": secid, "ut": ZTB_UT,
                "klt": str(frequency), "fqt": "0",
                "lmt": str(count), "fields1": "f1,f2,f3,f4,f5,f6",
                "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
            }
            headers = {"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"}
            r = em_get(url, params=params, headers=headers, timeout=10)
            klines = (r.json().get("data") or {}).get("klines") or []
            if not klines:
                return None

            results = []
            for line in klines:
                parts = line.split(",")
                if len(parts) >= 7:
                    results.append(IndexData(
                        code=code,
                        name="",
                        price=float(parts[2]),
                        change_pct=0.0,
                        open=float(parts[1]),
                        high=float(parts[3]),
                        low=float(parts[4]),
                        volume=int(float(parts[6])),
                        amount=float(parts[7]) if len(parts) > 7 else 0.0,
                        source=self.SOURCE_NAME,
                    ))
            return results
        except Exception as e:
            logger.warning("东财指数K线请求失败 %s: %s", code, e)
            return None

    # ── 个股K线（东财 push2his，支持复权） ──

    def get_kline(self, code: str, frequency: int = 4,
                  count: int = 120, **kwargs: Any) -> list[KLine] | None:
        """获取个股K线（东财复权）。

        Args:
            code: 6位代码
            frequency: 101=日K, 102=周K, 103=月K
            count: 根数
        """
        try:
            # 东财频率编码
            klt_map = {4: 101, 5: 102, 6: 103}
            klt = klt_map.get(frequency, 101)

            url = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
            params = {
                "secid": _secid(code), "ut": ZTB_UT,
                "klt": str(klt), "fqt": "1",  # 前复权
                "lmt": str(count), "fields1": "f1,f2,f3,f4,f5,f6",
                "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
            }
            headers = {"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"}
            r = em_get(url, params=params, headers=headers, timeout=15)
            klines = (r.json().get("data") or {}).get("klines") or []
            if not klines:
                return None

            results = []
            for line in klines:
                parts = line.split(",")
                if len(parts) < 7:
                    continue
                results.append(KLine(
                    code=code,
                    date=parts[0][:10],
                    open=float(parts[1]),
                    close=float(parts[2]),
                    high=float(parts[3]),
                    low=float(parts[4]),
                    volume=int(float(parts[5])),
                    amount=float(parts[6]) if len(parts) > 6 and parts[6] else 0.0,
                    source=self.SOURCE_NAME,
                ))
            return results if results else None
        except Exception as e:
            logger.warning("东财K线请求失败 %s: %s", code, e)
            return None

    # ── 不支持 ────────────────────────────────

    def get_quote(self, code: str, **kwargs: Any) -> None:
        return None

    def get_kline(self, code: str, **kwargs: Any) -> None:
        return None

    def stock_screener(self, query: str, **kwargs: Any) -> None:
        return None


register_source("eastmoney", EastmoneySource)
