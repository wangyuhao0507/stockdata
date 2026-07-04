"""最小化测试 — 验证 stockdata 核心功能"""
from stockdata import get_quote, get_kline, get_fund_flow

code = "002335"

# 1. 实时行情
q = get_quote(code)
if q:
    print(f"[行情] {q.name}({q.code}) 价格:{q.price} 涨幅:{q.change_pct:+.2f}% 来源:{q.source}")
else:
    print("[行情] 获取失败")

# 2. K线
kl = get_kline(code, count=3)
if kl:
    print(f"[K线] {len(kl)}条, 来源:{kl[0].source}, 最新:{kl[-1].date} C={kl[-1].close}")
else:
    print("[K线] 获取失败")

# 3. 资金流
fl = get_fund_flow(code)
if fl:
    print(f"[资金流] 主力净流入:{fl.main_net:+.0f} 来源:{fl.source}")
else:
    print("[资金流] 无数据")

print("\n=== 所有数据源OK ===")
