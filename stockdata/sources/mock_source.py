"""假数据源 — 专用于骨架阶段自测验证。

始终返回预设的固定数据，在 config.yaml 优先级链里放第一条，
可以验证路由+兜底+配额逻辑是否正常。
"""

from __future__ import annotations

import logging
from datetime import datetime

from stockdata.sources import register_source
from stockdata.types import (
    Quote, KLine, FundFlow, ResearchReport, NewsItem,
    StockScreenerResult, BoardBettingData, BlockInfo,
)

logger = logging.getLogger("stockdata.mock")


class MockSource:
    """假数据源。所有方法返回固定预设数据。"""

    SOURCE_NAME = "mock"

    def get_quote(self, code: str, **kwargs) -> Quote | None:
        today = datetime.now().strftime("%Y-%m-%d")
        return Quote(
            code=code,
            name=f"Mock股票{code}",
            price=10.00,
            last_close=9.80,
            open=9.85,
            high=10.05,
            low=9.82,
            change_pct=2.04,
            change_amt=0.20,
            volume=1_000_000,
            amount=10_000_000.0,
            source=self.SOURCE_NAME,
        )

    def get_kline(self, code: str, frequency: int = 4,
                  count: int = 10, **kwargs) -> list[KLine] | None:
        bars = []
        for i in range(count):
            bars.append(KLine(
                code=code,
                date=f"2026-07-{max(1, 3-i):02d}",
                open=10.0 + i * 0.1,
                close=10.1 + i * 0.1,
                high=10.2 + i * 0.1,
                low=9.9 + i * 0.1,
                volume=int(1_000_000 + i * 1000),
                amount=float(10_000_000 + i * 10_000),
                source=self.SOURCE_NAME,
            ))
        return bars

    def get_fund_flow(self, code: str, **kwargs) -> FundFlow | None:
        return None  # Mock 源不提供资金流，触发 fallback

    def get_research_report(self, code: str, **kwargs) -> list[ResearchReport] | None:
        return None

    def get_news(self, code: str, **kwargs) -> list[NewsItem] | None:
        return None

    def get_board_betting(self, **kwargs) -> list[BoardBettingData] | None:
        return None

    def get_block_info(self, block_name: str, **kwargs) -> BlockInfo | None:
        return None

    def stock_screener(self, query: str, **kwargs) -> StockScreenerResult | None:
        return None


# 注册
register_source("mock", MockSource)
