# stockdata — A股统一数据聚合层

v0.3.0 | 2026-07-27

统一数据源聚合层，8个数据源覆盖行情/K线/资金流/龙虎榜/北向/板块/选股/新闻。

## 数据源

| 源 | 提供 | 鉴权 |
|:---|:-----|:----:|
| **腾讯** qt.gtimg.cn | 实时行情、指数 | 无 |
| **百度** finance.pae.baidu.com | **日K线(含MA5/10/20)** 🔥新增 | 无 |
| **东方财富** push2 | 资金流、板块排行、龙虎榜 | 无(限流) |
| **东方财富** search-api-web | 个股新闻 | 无 |
| **财联社** cls.cn | 实时电报 | 无(本地签名) |
| **妙想MX** | 新闻搜索、技术面 | 3Key轮换 |
| **问财** iwencai | 选股、基本面 | 无 |
| **mootdx** | 行情、K线 | TCP |

## K线优先级（v0.3.0）

baidu → tencent → eastmoney → mootdx

百度股市通（新）返回日K线含MA5/10/20，盘中可用，零鉴权不限流。
腾讯和通达信为 fallback。
东财非交易时段可能断连。

## 快速开始

```python
from stockdata import get_quote, get_kline

# 实时行情
q = get_quote("002335")
print(q.name, q.price, q.change_pct)

# K线（v0.3.0 新增百度源）
k = get_kline("003021", count=5)
for bar in k:
    print(bar.date, bar.open, bar.close)

# 新闻
from stockdata import get_news
news = get_news("000807")
```

## 安装

```bash
pip install -e D:\AI\stockdata
```
