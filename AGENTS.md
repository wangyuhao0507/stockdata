# AGENTS.md — for AI coding assistants

This file is for AI agents. If you are a human, read README.md instead.

## What is this?

A Python package that provides a unified interface to Chinese A-stock market data. It wraps 5+ data sources behind a single `get_quote()`, `get_kline()`, etc. API with automatic fallback, rate limiting, and TTL caching.

**Key design principle**: This is a **standalone data layer**, not tied to any particular application. Any project can `pip install` it and get stock data.

## Quick Facts

| Attribute | Value |
|-----------|-------|
| Python | ≥ 3.10 |
| Install | `pip install git+https://github.com/wangyuhao0507/stockdata.git` |
| Import | `from stockdata import get_quote` |
| Config | `config.yaml` (ships with package, or set `STOCKDATA_CONFIG` env var) |
| Auth | Environment variables only (no hardcoded keys) |

## Installation

```bash
pip install git+https://github.com/wangyuhao0507/stockdata.git
```

Or for development:
```bash
git clone https://github.com/wangyuhao0507/stockdata.git
cd stockdata
pip install -e .
```

## API Quick Reference

All functions return typed dataclasses (defined in `stockdata/types.py`).

```python
from stockdata import (
    get_quote,           # 实时行情
    get_kline,           # K线数据
    get_fund_flow,       # 个股资金流
    get_fund_flow_rank,  # 全市场主力净流入排行
    get_research_report, # 个股研报
    get_board_betting,   # 涨停/炸板/跌停池
    get_block_info,      # 概念板块成分股
    stock_screener,      # 自然语言选股
    get_dragon_tiger,    # 龙虎榜
    get_north_flow,      # 北向资金
    get_sector_spot,     # 板块涨跌幅排行
    get_index_quote,     # 指数行情
    get_index_kline,     # 指数K线
    clear_all,           # 清空缓存
)
```

## Stock Code Format

All functions accept stock codes as **6-digit strings** (without market prefix):

```python
get_quote("600036")   # 招商银行 ✅
get_quote("002335")   # 科华数据 ✅
get_index_quote("000001")  # 上证指数 ✅
```

NOT `SH600036` or `sz002335` — the prefix is handled internally.

## Handling Non-Trading Hours

During evenings/weekends/holidays, eastmoney push2 API disconnects. This is **normal behavior**, not a bug.

```python
q = get_quote("600036")
if q is None:
    # Non-trading hours — data unavailable from eastmoney
    # (mootdx/tencent still work for 行情 and 指数)
    pass
```

Sources that work 24/7:
- `get_quote` → mootdx TCP + tencent HTTP (全天候)
- `get_kline` → mootdx TCP (全天候)
- `get_index_quote` → tencent HTTP (全天候)

Sources that only work during trading hours:
- `get_fund_flow` → eastmoney
- `get_dragon_tiger` → eastmoney
- `get_north_flow` → eastmoney
- `get_sector_spot` → eastmoney
- `get_fund_flow_rank` → eastmoney
- `get_board_betting` → eastmoney

## Router Priority Chains

Configured in `config.yaml`. Each data type has its own priority chain:

```yaml
quote_priority:
  - mootdx     # Fastest, TCP direct, no IP ban
  - tencent    # HTTP, rich fields
  - eastmoney  # Rate-limited, last resort

kline_priority:
  - mootdx     # Raw kline bars
  - eastmoney  # Forward-adjusted (复权)
  - tencent    # Fallback
```

## Caching

Built-in TTL cache. Default TTLs:
- Quote: 5 seconds
- KLine: 5 minutes
- FundFlow: 1 minute
- ResearchReport: 1 hour
- News: 30 minutes

```python
# Force refresh (skip cache)
q = get_quote("600036", force=True)

# Clear all caches
clear_all()
```

## Rate Limiting

Each source has quota config (daily limit + min interval + cooldown):

```python
from stockdata import quota_manager

# Check current quota status
for s in quota_manager.status():
    print(s)

# Default limits: 10000 calls/day, 0.05s interval
```

When quota is exhausted, the source is silently skipped (router falls through to next source).

## Adding a New Data Source

1. Create `stockdata/sources/your_source.py`
2. Implement a class with methods matching the router API (e.g., `get_quote`, `get_kline`, etc.)
3. Call `register_source("your_name", YourSourceClass)` at module level
4. Add priority chain in `config.yaml`

See `stockdata/sources/tencent_source.py` (80 lines) for a minimal example.

## Configuration

Config file search order:
1. `STOCKDATA_CONFIG` environment variable
2. `./config.yaml` (current working directory)
3. Package's built-in `config.yaml`

## API Keys (Environment Variables)

| Variable | Required | Source |
|----------|----------|--------|
| `IWENCAI_API_KEY` | Only if using `stock_screener()` | 问财 OpenAPI |
| `MX_APIKEY` | Only if using MX source (not yet shipped) | 妙想MX |
| `MX_APIKEY2` | Same | 妙想MX |
| `MX_APIKEY3` | Same | 妙想MX |

## Architecture Overview

```
┌─ Caller ──────────────────────────┐
│  from stockdata import get_quote  │
└──────────────┬────────────────────┘
               │
┌──────────────▼────────────────────┐
│          router.py                │  ← priority chain iteration
│  - _route(data_type, method)     │
│  - cache before/after            │
│  - quota check per source        │
├───────────────────────────────────┤
│  cache.py     TTLCache           │
│  quota.py     Lock + counters    │
│  config.py    YAML loader        │
├───────────────────────────────────┤
│  sources/                        │
│  ├── mootdx_source    TCP        │
│  ├── tencent_source   HTTP       │
│  ├── eastmoney_source HTTP+限流   │
│  └── iwencai_source   HTTP+Auth  │
└───────────────────────────────────┘
```

## CLI Pattern

For quick data fetching in scripts/tests:

```bash
python -c "from stockdata import get_quote; q=get_quote('600036'); print(f'{q.name}: {q.price}')"
```

## Data Sources Comparison

| Source | Type | Auth | 非交易时段 | Fields |
|--------|------|------|-----------|--------|
| mootdx | TCP直连 | None | ✅ 全天候 | 46字段行情+日K |
| tencent | HTTP | None | ✅ 全天候 | 88字段行情+指数 |
| eastmoney | HTTP | IP限流 | ❌ 断连 | 资金/研报/新闻/打板/龙虎榜/北向/复权K线 |
| iwencai | HTTP | Bearer | ✅ | 自然语言选股/基本面 |

## Troubleshooting

**Q: `get_quote` returns None during market hours**
→ Check internet connectivity. Try `force=True` to bypass cache.

**Q: `get_fund_flow_rank` always returns empty**
→ Check if `push2.eastmoney.com` is accessible from your network. Some corporate networks block it.

**Q: SSL errors when installing from GitHub**
→ Try: `pip install git+https://github.com/wangyuhao0507/stockdata.git --trusted-host github.com`

**Q: "No module named 'stockdata'" after install**
→ Run `pip list | grep stockdata` to verify. If not listed, reinstall.

## Repository Structure

```
stockdata/
├── pyproject.toml           # pip install -e .
├── config.yaml              # Global config (copied into package)
├── README.md                # Human-readable docs
├── AGENTS.md                # This file — AI agent instructions
├── stockdata/
│   ├── __init__.py          # Public API exports
│   ├── router.py            # Core routing + fallback
│   ├── cache.py             # TTL memory cache
│   ├── quota.py             # Rate limit + cooldown
│   ├── config.py            # YAML config loader
│   ├── types.py             # Dataclass definitions
│   └── sources/             # Data source implementations
│       ├── __init__.py      # Source registry
│       ├── common.py        # Shared utilities
│       ├── mock_source.py   # Fake data for testing
│       ├── mootdx_source.py # 通达信 TCP
│       ├── tencent_source.py# 腾讯 HTTP
│       ├── eastmoney_source.py # 东方财富 HTTP
│       └── iwencai_source.py   # 问财 OpenAPI
├── examples/demo.py         # Usage examples
└── test_minimal.py          # Quick smoke test
```
