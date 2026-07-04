"""stockdata 使用示例 — 生产场景。

展示统一接口在各种场景下的使用。
"""

from __future__ import annotations

from stockdata import (
    get_quote, get_kline, get_fund_flow,
    get_research_report, get_board_betting,
    quota_manager,
)


def demo_stock_analysis(code: str = "600036") -> None:
    """个股综合数据查询示例。"""
    print(f"\n{'=' * 60}")
    print(f"个股分析: {code}")
    print(f"{'=' * 60}")

    # 1. 实时行情（自动路由：mootdx > 腾讯 > 东财）
    quote = get_quote(code)
    if quote:
        print(f"[行情] {quote.name}({quote.code})")
        print(f"  价格: {quote.price:.2f}  涨幅: {quote.change_pct:+.2f}%")
        print(f"  今开: {quote.open:.2f}  最高: {quote.high:.2f}  最低: {quote.low:.2f}")
        print(f"  昨收: {quote.last_close:.2f}  成交额: {quote.amount:.0f}")
        print(f"  来源: {quote.source}")
    else:
        print("[行情] 获取失败")

    # 2. K线数据（mootdx）
    klines = get_kline(code, count=5)
    if klines:
        print(f"\n[K线] 最近 {len(klines)} 条（{klines[0].date} ~ {klines[-1].date}）")
        for k in klines[-3:]:
            direction = "📈" if k.close >= k.open else "📉"
            print(f"  {direction} {k.date} O={k.open:.2f} H={k.high:.2f} "
                  f"L={k.low:.2f} C={k.close:.2f} V={k.volume}")
        print(f"  来源: {klines[0].source}")
    else:
        print("\n[K线] 获取失败")

    # 3. 资金流（东财独有）
    flow = get_fund_flow(code)
    if flow:
        direction = "📗" if flow.main_net > 0 else "📕"
        print(f"\n[资金流]")
        print(f"  {direction} 主力净流入: {flow.main_net:+.0f} 元")
        print(f"  散户净流入: {flow.retail_net:+.0f} 元")
        print(f"  来源: {flow.source}")
    else:
        print("\n[资金流] 无数据（非交易时段）")

    # 4. 研报（东财）
    reports = get_research_report(code, count=3)
    if reports:
        print(f"\n[研报] 最近 {len(reports)} 篇:")
        for r in reports:
            print(f"  📄 {r.date} {r.org} [{r.rating}] {r.title[:50]}")
    else:
        print("\n[研报] 无数据")


def demo_board_betting() -> None:
    """打板情绪数据。"""
    print(f"\n{'=' * 60}")
    print("市场打板情绪")
    print(f"{'=' * 60}")

    board = get_board_betting()
    if board:
        for b in board:
            labels = {
                "zt": "📗 涨停", "zb": "📙 炸板",
                "dt": "📕 跌停", "zt_yesterday": "📋 昨涨停今表现",
            }
            label = labels.get(b.board_type, b.board_type)
            cnt = len(b.stocks)
            if cnt > 0:
                top5 = ", ".join(b.stocks[:5])
                print(f"  {label}: {cnt} 只  [{top5}...]")
            else:
                print(f"  {label}: {cnt} 只")
    else:
        print("  打板数据获取失败")


def demo_quota_status() -> None:
    """配额状态监控。"""
    print(f"\n{'=' * 60}")
    print("数据源配额状态")
    print(f"{'=' * 60}")
    status = quota_manager.status()
    for s in status:
        print(f"  {s['source']}/{s['data_type']:15s}: "
              f"计数={s['call_count']:>4d}  "
              f"失败={s['consecutive_failures']}  "
              f"冷却={s['cooldown_remaining']:>4.0f}s")
    if not status:
        print("  (无调用记录)")


def main() -> None:
    print(f"\n{'#' * 60}")
    print("#  stockdata 统一数据聚合层 — 使用示例")
    print(f"{'#' * 60}")

    # 个股分析
    for code in ["600036", "000001"]:
        demo_stock_analysis(code)

    # 打板情绪
    demo_board_betting()

    # 配额状态
    demo_quota_status()

    print(f"\n{'#' * 60}")
    print("#  全部示例运行完成 ✅")
    print(f"{'#' * 60}")


if __name__ == "__main__":
    main()
