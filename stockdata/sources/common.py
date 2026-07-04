"""共享工具函数（限流 HTTP 会话、代码前缀处理等）。"""

from __future__ import annotations

import logging
import random
import time
from typing import Any

import requests

logger = logging.getLogger("stockdata.sources.common")

# ── 东财统一请求入口 ──────────────────────────

EM_SESSION = requests.Session()
EM_SESSION.headers.update({
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/131.0.0.0 Safari/537.36"),
    "Referer": "https://data.eastmoney.com/",
})
EM_MIN_INTERVAL = 0.5  # 东财最小间隔（秒）
_em_last_call = [0.0]  # 用 list 避 pyright 闭包只读问题


def em_get(url: str, params: dict | None = None,
           headers: dict | None = None, timeout: int = 15,
           retries: int = 2, **kwargs: Any) -> requests.Response:
    """东财统一请求入口：自动节流 + 复用 session + 重试兜底。

    retries: HTTP 错误或连接断开时的重试次数（含首次）
    """
    for attempt in range(retries):
        wait = EM_MIN_INTERVAL - (time.time() - _em_last_call[0])
        if wait > 0:
            time.sleep(wait + random.uniform(0.1, 0.3))
        try:
            resp = EM_SESSION.get(
                url, params=params, headers=headers,
                timeout=timeout, **kwargs,
            )
            resp.raise_for_status()
            return resp
        except requests.RequestException:
            if attempt < retries - 1:
                delay = (attempt + 1) * 2
                logger.debug("em_get 重试 %d/%d %s (等待 %ds)",
                             attempt + 1, retries, url, delay)
                time.sleep(delay)
                continue
            raise
        finally:
            _em_last_call[0] = time.time()


# ── 腾讯行情前缀处理 ──────────────────────────

def tencent_prefix(code: str) -> str:
    """根据股票代码返回腾讯行情接口的交易所前缀 (sh/sz/bj)。

    >>> tencent_prefix("600036")  # 上证主板
    'sh'
    >>> tencent_prefix("000001")  # 深证主板
    'sz'
    >>> tencent_prefix("688017")  # 科创板
    'sh'
    >>> tencent_prefix("588000")  # 科创50 ETF
    'sh'
    >>> tencent_prefix("831726")  # 北交所
    'bj'
    """
    if code.startswith("588"):
        return "sh"                  # 科创50/科创100 ETF——虽以5开头但是上交所
    if code.startswith("688"):
        return "sh"                  # 科创板
    if code.startswith(("6", "9")):
        return "sh"                  # 上证主板 60xxxx, 上证B 90xxxx
    if code.startswith(("0", "2", "3")):
        return "sz"                  # 深证主板 00xxxx, 中小板 002xxx, 创业板 30xxxx
    if code.startswith("8"):
        return "bj"                  # 北交所
    if code.startswith(("50", "51", "56")):
        return "sh"                  # 上证ETF: 51xxxx, 上证可转债 50xxxx/56xxxx
    if code.startswith(("52", "53", "55", "57", "58")):
        return "sz"                  # 深证ETF: 52xxxx/53xxxx, 深证LOF 55xxxx
    return "sz"                      # 兜底


# ── mootdx 工具 ──────────────────────────────

# 延迟导入（mootdx 可能未安装，不要让它影响模块加载）
_tdx_client = None


def tdx_client():
    """获取通达信 TCP 连接客户端（规避 mootdx 0.11.x BESTIP bug）。"""
    from mootdx.quotes import Quotes  # noqa: E402

    global _tdx_client
    if _tdx_client is None:
        try:
            _tdx_client = Quotes.factory(market="std")
        except Exception as e:
            logger.error("mootdx 连接失败: %s", e)
            raise
    return _tdx_client
