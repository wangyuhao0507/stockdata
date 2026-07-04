"""加载和访问 YAML 配置。

查找顺序：
1. 环境变量 STOCKDATA_CONFIG
2. 当前工作目录下的 config.yaml
3. 包目录下的 config.yaml
"""

from __future__ import annotations

import os
import logging
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger("stockdata.config")

# 全局配置对象
_config: dict[str, Any] | None = None


def _find_config_path() -> Path | None:
    """按优先级查找配置文件路径。"""
    # 1. 环境变量
    env_path = os.environ.get("STOCKDATA_CONFIG")
    if env_path:
        p = Path(env_path)
        if p.exists():
            return p
        logger.warning("STOCKDATA_CONFIG=%s 不存在，忽略", env_path)

    # 2. 当前工作目录
    cwd_path = Path.cwd() / "config.yaml"
    if cwd_path.exists():
        return cwd_path

    # 3. 包目录
    pkg_path = Path(__file__).resolve().parent / "config.yaml"
    if pkg_path.exists():
        return pkg_path

    return None


def load() -> dict[str, Any]:
    """加载并返回配置字典。首次调用时从文件读取。"""
    global _config
    if _config is not None:
        return _config

    path = _find_config_path()
    if path is None:
        logger.info("未找到配置文件，使用空配置")
        _config = {}
        return _config

    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    _config = cfg
    logger.info("已加载配置: %s", path)
    return _config


def reload() -> dict[str, Any]:
    """重新加载配置文件（开发/调试用）。"""
    global _config
    _config = None
    return load()


def get(key: str, default: Any = None) -> Any:
    """``get("section.nested.key")`` 点号分隔取值。"""
    cfg = load()
    parts = key.split(".")
    val: Any = cfg
    for part in parts:
        if not isinstance(val, dict):
            return default
        val = val.get(part)
        if val is None:
            return default
    return val


def get_priority(data_type: str) -> list[str]:
    """获取指定数据类型的优先级链（如 quote_priority → [...])。"""
    key = f"{data_type}_priority"
    return get(key, [])


def get_quota(source_name: str, data_type: str | None = None) -> dict[str, Any]:
    """获取某数据源的配额配置，合并全局默认值。"""
    defaults = get("quota_defaults", {
        "daily_limit": 10000,
        "min_interval": 0.2,
        "max_consecutive_failures": 5,
        "failure_cooldown": 300,
        "rate_limit_cooldown": 60,
    })
    quotas = get("quotas", {})
    source_cfg = quotas.get(source_name, {})
    if data_type:
        specific = source_cfg.get(data_type, {})
    else:
        specific = source_cfg
    # 合并：specific 覆盖 defaults
    result = dict(defaults)
    result.update(specific)
    return result


def get_cache_ttl(data_type: str, default: int = 300) -> int:
    """获取指定数据类型的缓存 TTL（秒）。"""
    ttl_map = get("cache_ttl", {})
    return ttl_map.get(data_type, default)


def get_log_level() -> str:
    return get("log_level", "INFO").upper()
