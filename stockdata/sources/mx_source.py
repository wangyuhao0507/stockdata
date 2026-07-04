"""妙想MX — 金融数据查询源。

基于东方财富妙想API (mkapi2.dfcfs.com)，接受自然语言查询，
返回结构化表格数据。适用于新闻搜索、财务数据查询、行业对比等。

API Key 从环境变量 MX_APIKEY / MX_APIKEY2 / MX_APIKEY3 读取。
"""
from __future__ import annotations

import logging
import os
from typing import Any

import requests

from stockdata.sources import register_source
from stockdata.types import NewsItem

logger = logging.getLogger("stockdata.mx")

MX_API_URL = "https://mkapi2.dfcfs.com/finskillshub/api/claw/query"

_SESSION = requests.Session()
_SESSION.headers.update({
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
})


def _get_api_keys() -> list[str]:
    """获取所有可用的 MX API Key。"""
    keys = []
    for var in ("MX_APIKEY", "MX_APIKEY2", "MX_APIKEY3"):
        k = os.environ.get(var, "")
        if k:
            keys.append(k)
    return keys


def _query_mx(tool_query: str) -> list[dict] | None:
    """查询 MX API，返回表格行列表。"""
    keys = _get_api_keys()
    if not keys:
        logger.warning("MX_APIKEY 未设置")
        return None

    for api_key in keys:
        try:
            resp = _SESSION.post(
                MX_API_URL,
                headers={"apikey": api_key},
                json={"toolQuery": tool_query},
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json()
            status = data.get("status", -1)
            if status != 0:
                continue

            inner = data.get("data", {}).get("data", {})
            dto_list = (inner.get("searchDataResultDTO", {})
                       .get("dataTableDTOList") or [])
            if not dto_list:
                continue

            all_rows = []
            for dto in dto_list:
                rows = dto.get("rows") or dto.get("data") or []
                for row in rows:
                    if isinstance(row, dict):
                        all_rows.append(row)
            return all_rows if all_rows else None

        except requests.RequestException as e:
            logger.debug("MX query failed: %s", e)
            continue

    return None


class MxSource:
    """妙想MX数据源。"""

    SOURCE_NAME = "mx"

    def search_news(self, query: str, count: int = 10,
                    **kwargs: Any) -> list[NewsItem] | None:
        """用自然语言搜索新闻/研报。

        Args:
            query: 搜索关键词，如 "招商银行最新公告"
            count: 最多返回条数
        """
        try:
            rows = _query_mx(f"{query} 新闻")
            if not rows:
                return None

            news = []
            for row in rows[:count]:
                if not isinstance(row, dict):
                    continue
                title = (row.get("title") or row.get("新闻标题")
                         or row.get("资讯标题") or "")
                content = (row.get("content") or row.get("正文")
                           or row.get("摘要") or row.get("intro") or "")
                pub_time = (row.get("time") or row.get("发布时间")
                            or row.get("date") or "")
                if not title:
                    continue
                news.append(NewsItem(
                    title=str(title)[:200],
                    content=str(content)[:1000],
                    pub_time=str(pub_time)[:20],
                    category="新闻",
                    source=self.SOURCE_NAME,
                ))
            return news if news else None
        except Exception as e:
            logger.warning("MX新闻搜索失败: %s", e)
            return None

    def query(self, tool_query: str, **kwargs: Any) -> list[dict] | None:
        """通用 MX 查询，返回原始行数据。
        
        适用于财务数据、行业对比等任意自然语言查询。
        """
        return _query_mx(tool_query)

    # ── 不提供以下数据 ──
    def get_quote(self, code: str, **kwargs: Any) -> None: return None
    def get_kline(self, code: str, **kwargs: Any) -> None: return None
    def get_fund_flow(self, code: str, **kwargs: Any) -> None: return None
    def get_research_report(self, code: str, **kwargs: Any) -> None: return None
    def get_news(self, code: str, count: int = 10,
                 **kwargs: Any) -> list[NewsItem] | None:
        """用股票代码搜索相关新闻（通过 MX 自然语言查询）。"""
        return self.search_news(f"{code} 股票新闻", count=count, **kwargs)
    def get_board_betting(self, **kwargs: Any) -> None: return None
    def get_block_info(self, block_name: str, **kwargs: Any) -> None: return None
    def stock_screener(self, query: str, **kwargs: Any) -> None: return None
    def get_dragon_tiger(self, **kwargs: Any) -> None: return None
    def get_north_flow(self, **kwargs: Any) -> None: return None
    def get_sector_spot(self, **kwargs: Any) -> None: return None
    def get_fund_flow_rank(self, **kwargs: Any) -> None: return None
    def get_index_quote(self, code: str, **kwargs: Any) -> None: return None
    def get_index_kline(self, code: str, **kwargs: Any) -> None: return None


register_source("mx", MxSource)
