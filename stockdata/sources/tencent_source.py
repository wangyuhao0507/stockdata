"""腾讯财经（qt.gtimg.cn）实时行情数据源。

HTTP GET，GBK 编码，~ 分隔 88 个字段，不封IP。
支持：股票 / 指数 / ETF 实时行情。

注意：不提供K线（改用 mootdx 或百度股市通）。
"""

from __future__ import annotations

import logging
import urllib.request
from typing import Any

from stockdata.sources import register_source
from stockdata.sources.common import tencent_prefix
from stockdata.types import Quote, KLine, IndexData

logger = logging.getLogger("stockdata.tencent")

# 腾讯 88 字段索引（实测 vt 字段版本）
IDX_NAME = 1
IDX_PRICE = 3
IDX_LAST_CLOSE = 4
IDX_OPEN = 5
IDX_CHANGE_AMT = 31
IDX_CHANGE_PCT = 32
IDX_HIGH = 33
IDX_LOW = 34
IDX_AMOUNT_WAN = 37
IDX_VOLUME = 6  # 成交量（手）


def _fetch_tencent(codes: list[str]) -> str:
    """批量请求腾讯行情，返回原始 GBK 字符串。"""
    prefixed = []
    for c in codes:
        prefixed.append(f"{tencent_prefix(c)}{c}")

    url = "https://qt.gtimg.cn/q=" + ",".join(prefixed)
    req = urllib.request.Request(url)
    req.add_header("User-Agent",
                   "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36")
    resp = urllib.request.urlopen(req, timeout=10)
    return resp.read().decode("gbk")


def _parse_tencent_line(line: str) -> dict[str, Any] | None:
    """解析单行腾讯行情响应（88字段个股）。"""
    if not line.strip() or "=" not in line or '"' not in line:
        return None
    key = line.split("=")[0].split("_")[-1]
    vals = line.split('"')[1].split("~")
    if len(vals) < 53:
        return None
    code = key[2:]  # 去掉前缀

    def f(idx: int) -> float:
        try:
            return float(vals[idx]) if vals[idx] else 0.0
        except (ValueError, IndexError):
            return 0.0

    return {
        "code": code,
        "name": vals[IDX_NAME] if len(vals) > IDX_NAME else code,
        "price": f(IDX_PRICE),
        "last_close": f(IDX_LAST_CLOSE),
        "open": f(IDX_OPEN),
        "high": f(IDX_HIGH),
        "low": f(IDX_LOW),
        "change_pct": f(IDX_CHANGE_PCT),
        "change_amt": f(IDX_CHANGE_AMT),
        "volume": int(f(IDX_VOLUME) * 100),  # 手 → 股
        "amount": f(IDX_AMOUNT_WAN) * 10000,  # 万 → 元
    }


class TencentSource:
    """腾讯财经数据源。"""

    SOURCE_NAME = "tencent"

    def get_quote(self, code: str, **kwargs: Any) -> Quote | None:
        """获取单只股票实时行情。"""
        try:
            raw = _fetch_tencent([code])
            for line in raw.strip().split(";"):
                d = _parse_tencent_line(line)
                if d is not None and d["code"] == code:
                    return Quote(
                        code=code,
                        name=d["name"],
                        price=d["price"],
                        last_close=d["last_close"],
                        open=d["open"],
                        high=d["high"],
                        low=d["low"],
                        change_pct=d["change_pct"],
                        change_amt=d["change_amt"],
                        volume=int(d["volume"]),
                        amount=d["amount"],
                        source=self.SOURCE_NAME,
                    )
            return None
        except Exception as e:
            logger.warning("腾讯行情请求失败 %s: %s", code, e)
            return None

    # ── 指数行情（腾讯原生支持） ──────────────

    INDEX_NAMES = {
        "000001": "上证指数", "399001": "深证成指",
        "399006": "创业板指", "000688": "科创50",
        "000300": "沪深300", "000016": "上证50",
        "000905": "中证500",
    }

    def get_index_quote(self, code: str, **kwargs: Any) -> IndexData | None:
        """获取指数实时行情（腾讯 qt.gtimg.cn）。

        指数代码前缀固定：000xxx→sh, 399xxx→sz, 688→sh
        """
        try:
            # 强行指定指数前缀（不受通用 tencent_prefix 影响）
            if code.startswith("000") or code.startswith("688"):
                prefixed = f"sh{code}"
            elif code.startswith("399"):
                prefixed = f"sz{code}"
            else:
                prefixed = f"{tencent_prefix(code)}{code}"

            url = "https://qt.gtimg.cn/q=" + prefixed
            req = urllib.request.Request(url)
            req.add_header("User-Agent",
                           "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                           "AppleWebKit/537.36")
            resp = urllib.request.urlopen(req, timeout=10)
            raw = resp.read().decode("gbk")

            for line in raw.strip().split(";"):
                if not line.strip() or "=" not in line or '"' not in line:
                    continue
                vals = line.split('"')[1].split("~")
                if len(vals) < 10:
                    continue
                # 指数字段少，手动解析
                name = vals[1] if len(vals) > 1 else code
                cur = float(vals[3]) if vals[3] else 0.0
                pre = float(vals[4]) if vals[4] else 0.0
                if cur == 0:
                    continue
                change_pct = round((cur - pre) / pre * 100, 2) if pre != 0 else 0.0
                return IndexData(
                    code=code,
                    name=name or self.INDEX_NAMES.get(code, code),
                    price=cur,
                    change_pct=change_pct,
                    open=float(vals[5]) if vals[5] else 0.0,
                    high=float(vals[33]) if len(vals) > 33 and vals[33] else 0.0,
                    low=float(vals[34]) if len(vals) > 34 and vals[34] else 0.0,
                    volume=int(float(vals[6]) * 100) if vals[6] else 0,
                    amount=float(vals[37]) * 10000 if len(vals) > 37 and vals[37] else 0.0,
                    source=self.SOURCE_NAME,
                )
            return None
        except Exception as e:
            logger.warning("腾讯指数行情请求失败 %s: %s", code, e)
            return None

    # ── 腾讯不提供以下数据 ──
    def get_kline(self, code: str, **kwargs: Any) -> None:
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


register_source("tencent", TencentSource)
