"""问财(iwencai) 数据源 — 选股/基本面查询。

直接使用 openapi.iwencai.com HTTP API，不依赖 StockPaw 客户端。
API Key 从环境变量 IWENCAI_API_KEY 获取。
"""
from __future__ import annotations

import json
import logging
import os
import time
from typing import Any

import requests

from stockdata.sources import register_source
from stockdata.types import StockScreenerResult

logger = logging.getLogger("stockdata.iwencai")

IWENCAI_API_URL = "https://openapi.iwencai.com/v1/query2data"

_SESSION = requests.Session()
_SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
})


def _get_api_key() -> str:
    """获取 iwencai API Key（环境变量）。"""
    key = os.environ.get("IWENCAI_API_KEY", "")
    if not key:
        logger.warning("IWENCAI_API_KEY 未设置")
    return key


def _query_iwencai(query_text: str, limit: int = 100) -> list[dict] | None:
    """直接调用 iwencai OpenAPI。"""
    api_key = _get_api_key()
    if not api_key:
        return None

    try:
        resp = _SESSION.post(
            IWENCAI_API_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "source": "Ths_iwencai_Xuangu",
                "version": "2.0",
                "query": query_text,
                "perpage": str(limit),
                "page": 1,
                "conditions": {},
            },
            timeout=30,
        )
        data = resp.json()
        # 问财返回结构: { "data": [ { "股票代码": "...", ... }, ... ] }
        raw = data.get("data") or data.get("result") or []
        if isinstance(raw, dict):
            raw = raw.get("data") or raw.get("result") or []
        return raw if isinstance(raw, list) else None
    except Exception as e:
        logger.warning("iwencai 查询失败: %s", e)
        return None


class IwencaiSource:
    """问财数据源 — 仅提供选股/基本面查询。"""

    SOURCE_NAME = "iwencai"

    def stock_screener(self, query_text: str, **kwargs: Any) -> StockScreenerResult | None:
        """语义选股：传递自然语言查询，返回股票代码列表。"""
        try:
            limit = kwargs.get("count", 100)
            rows = _query_iwencai(query_text, limit=min(limit, 200))
            if not rows:
                return None

            # 找股票代码列：优先 '股票代码'，否则取第一列
            first = rows[0] if rows else {}
            code_col = "股票代码" if isinstance(first, dict) and "股票代码" in first else None
            if code_col is None and rows and isinstance(rows[0], dict):
                code_col = list(rows[0].keys())[0]

            stocks = []
            for row in rows:
                if isinstance(row, dict) and code_col and code_col in row:
                    code = str(row[code_col]).zfill(6)
                    stocks.append(code)

            return StockScreenerResult(
                query=query_text,
                stocks=stocks,
                raw_count=len(rows),
                extra={"columns": list(rows[0].keys()) if rows else []},
                source=self.SOURCE_NAME,
            )
        except Exception as e:
            logger.warning("iwencai 选股失败: %s", e)
            return None

    # ── 不提供以下数据 ──
    def get_quote(self, code: str, **kwargs: Any) -> None: return None
    def get_kline(self, code: str, **kwargs: Any) -> None: return None
    def get_fund_flow(self, code: str, **kwargs: Any) -> None: return None
    def get_research_report(self, code: str, **kwargs: Any) -> None: return None
    def get_news(self, code: str, **kwargs: Any) -> None: return None
    def get_board_betting(self, **kwargs: Any) -> None: return None
    def get_block_info(self, block_name: str, **kwargs: Any) -> None: return None


register_source("iwencai", IwencaiSource)
