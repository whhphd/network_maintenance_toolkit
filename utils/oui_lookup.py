"""OUI 厂商查询模块，基于 IEEE 官方 oui.csv 数据库。"""

import csv
import re

from core.resource_helper import get_resource_path

# 模块级缓存，全局只加载一次
_oui_db: dict[str, str] | None = None


def _load_db() -> dict[str, str]:
    """加载 OUI 数据库，返回 {大写6位hex: 厂商名} 字典。"""
    global _oui_db
    if _oui_db is not None:
        return _oui_db

    _oui_db = {}
    path = get_resource_path('data/oui.csv')
    with open(path, encoding='utf-8', errors='replace') as f:
        reader = csv.DictReader(f)
        for row in reader:
            assignment = row.get('Assignment', '').strip().upper()
            org = row.get('Organization Name', '').strip()
            if assignment and org:
                _oui_db[assignment] = org
    return _oui_db


def normalize_mac(mac: str) -> str | None:
    """统一 MAC 格式为 AA:BB:CC:DD:EE:FF。

    支持格式：
      AA:BB:CC:DD:EE:FF
      AA-BB-CC-DD-EE-FF
      AABB.CCDD.EEFF
      AABBCCDDEEFF
      AA:BB:CC (仅前缀也接受)
    """
    raw = re.sub(r'[:\-.]', '', mac.strip().upper())
    if len(raw) == 12 or len(raw) == 6:
        if not re.fullmatch(r'[0-9A-F]+', raw):
            return None
        # 补齐到 12 位显示
        padded = raw.ljust(12, '0')
        return ':'.join(padded[i:i+2] for i in range(0, 12, 2))
    return None


def get_oui_prefix(mac: str) -> str:
    """从 MAC 地址提取 OUI 前缀（大写6位hex，如 '00500C'）。"""
    raw = re.sub(r'[:\-.]', '', mac.strip().upper())
    return raw[:6] if len(raw) >= 6 else ''


def lookup_vendor(mac: str) -> str:
    """查询单个 MAC 地址的厂商，返回厂商名或 '未知厂商'。"""
    prefix = get_oui_prefix(mac)
    if not prefix:
        return '格式错误'
    db = _load_db()
    return db.get(prefix, '未知厂商')


def lookup_vendor_batch(mac_list: list[str]) -> list[dict]:
    """批量查询，返回 [{input, normalized, prefix, vendor}, ...]。"""
    db = _load_db()
    results = []
    for mac in mac_list:
        mac = mac.strip()
        if not mac:
            continue
        normalized = normalize_mac(mac)
        prefix = get_oui_prefix(mac)
        prefix_display = ':'.join(prefix[i:i+2] for i in range(0, 6, 2)) if len(prefix) == 6 else prefix
        vendor = db.get(prefix, '未知厂商') if prefix else '格式错误'
        results.append({
            'input': mac,
            'normalized': normalized or '格式错误',
            'prefix': prefix_display,
            'vendor': vendor,
        })
    return results
