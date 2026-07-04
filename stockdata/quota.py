"""配额管理。

功能：
- 每日调用上限计数（每天自动重置）
- 最小调用间隔控制（防限流）
- 连续失败达到阈值后自动停用该源一段时间
- 收到限流信号（HTTP 429）后快速冷却
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import date
from threading import Lock
from typing import Any

from stockdata.config import get_quota

logger = logging.getLogger("stockdata.quota")


@dataclass
class SourceState:
    """一个数据源在一种数据类型上的运行时状态。"""
    date: date                           # 当前计数日期
    call_count: int = 0                  # 当日调用次数
    consecutive_failures: int = 0        # 当前连续失败数
    last_call_time: float = 0.0          # 上一次调用时间戳
    cooldown_until: float = 0.0          # 冷却到（时间戳），0=不在冷却
    disabled: bool = False               # 是否被永久禁用


class QuotaManager:
    """配额管理器。全局单例。"""

    def __init__(self) -> None:
        self._lock = Lock()
        # key: (source_name, data_type) → SourceState
        self._states: dict[tuple[str, str], SourceState] = {}
        # 缓存配置避免频繁读文件
        self._configs: dict[str, dict[str, Any]] = {}

    # ── 公共接口 ──────────────────────────────

    def can_call(self, source_name: str, data_type: str) -> bool:
        """检查是否可以调用此源。"""
        state = self._get_state(source_name, data_type)
        cfg = self._get_cfg(source_name, data_type)

        with self._lock:
            self._maybe_reset(state)

            if state.disabled:
                return False

            # 冷却中？
            now = time.time()
            if state.cooldown_until > now:
                return False

            # 配额超限？
            if state.call_count >= cfg["daily_limit"]:
                return False

            # 最小间隔？
            elapsed = now - state.last_call_time
            if elapsed < cfg.get("min_interval", 0):
                return False

            return True

    def record_call(self, source_name: str, data_type: str,
                    ok: bool, rate_limited: bool = False) -> None:
        """记录一次调用结果。"""
        state = self._get_state(source_name, data_type)
        cfg = self._get_cfg(source_name, data_type)

        with self._lock:
            self._maybe_reset(state)
            state.call_count += 1
            state.last_call_time = time.time()

            if ok:
                state.consecutive_failures = 0
            else:
                state.consecutive_failures += 1
                # 触发冷却？
                if rate_limited:
                    cooldown = cfg.get("rate_limit_cooldown", 60)
                    state.cooldown_until = time.time() + cooldown
                    logger.warning(
                        "%s/%s 触发限流，冷却 %ds",
                        source_name, data_type, cooldown,
                    )
                elif state.consecutive_failures >= cfg.get("max_consecutive_failures", 5):
                    cooldown = cfg.get("failure_cooldown", 300)
                    state.cooldown_until = time.time() + cooldown
                    logger.warning(
                        "%s/%s 连续 %d 次失败，冷却 %ds",
                        source_name, data_type,
                        state.consecutive_failures, cooldown,
                    )

    def force_cooldown(self, source_name: str, data_type: str,
                       seconds: int = 300) -> None:
        """手动强制冷却某源（外部调用发现异常时用）。"""
        state = self._get_state(source_name, data_type)
        with self._lock:
            state.cooldown_until = time.time() + seconds
            logger.info("手动冷却 %s/%s %ds", source_name, data_type, seconds)

    def is_alive(self, source_name: str, data_type: str) -> bool:
        """检查一个源是否"活着"（可被路由器使用）。"""
        state = self._get_state(source_name, data_type)
        with self._lock:
            self._maybe_reset(state)
            if state.disabled:
                return False
            now = time.time()
            if state.cooldown_until > now:
                return False
            if state.call_count >= self._get_cfg(source_name, data_type)["daily_limit"]:
                return False
            return True

    def status(self) -> list[dict[str, Any]]:
        """返回所有源的配额状态快照（调试/监控用）。"""
        results = []
        now = time.time()
        with self._lock:
            for (src, dtype), state in self._states.items():
                results.append({
                    "source": src,
                    "data_type": dtype,
                    "call_count": state.call_count,
                    "consecutive_failures": state.consecutive_failures,
                    "cooldown_remaining": max(0, state.cooldown_until - now),
                    "disabled": state.disabled,
                })
        return results

    # ── 内部方法 ──────────────────────────────

    def _get_state(self, source_name: str, data_type: str) -> SourceState:
        key = (source_name, data_type)
        if key not in self._states:
            self._states[key] = SourceState(date=date.today())
        return self._states[key]

    def _get_cfg(self, source_name: str, data_type: str | None = None) -> dict[str, Any]:
        """获取配额配置。"""
        cfg_key = f"{source_name}:{data_type or ''}"
        if cfg_key not in self._configs:
            self._configs[cfg_key] = get_quota(source_name, data_type)
        return self._configs[cfg_key]

    def _maybe_reset(self, state: SourceState) -> None:
        """如果新的一天了，重置计数器。"""
        today = date.today()
        if state.date != today:
            state.date = today
            state.call_count = 0
            state.consecutive_failures = 0


# 全局单例
quota_manager = QuotaManager()


# ── 便捷函数（供 router.py 调用）──

def can_call(source_name: str, data_type: str = "quote") -> bool:
    return quota_manager.can_call(source_name, data_type)


def record_call(source_name: str, data_type: str = "quote",
                ok: bool = True, rate_limited: bool = False) -> None:
    quota_manager.record_call(source_name, data_type, ok=ok,
                              rate_limited=rate_limited)


def force_cooldown(source_name: str, data_type: str = "quote",
                   seconds: int = 300) -> None:
    quota_manager.force_cooldown(source_name, data_type, seconds=seconds)


def is_alive(source_name: str, data_type: str = "quote") -> bool:
    return quota_manager.is_alive(source_name, data_type)
