"""格式化工具函数。"""


def format_bytes(bytes_val: float) -> str:
    """将字节数格式化为可读字符串。"""
    for unit in ('B', 'KB', 'MB', 'GB', 'TB'):
        if abs(bytes_val) < 1024:
            return f'{bytes_val:.2f} {unit}'
        bytes_val /= 1024
    return f'{bytes_val:.2f} PB'


def format_bits_per_sec(bps: float) -> str:
    """将 bps 格式化为可读字符串。"""
    for unit in ('bps', 'Kbps', 'Mbps', 'Gbps'):
        if abs(bps) < 1000:
            return f'{bps:.2f} {unit}'
        bps /= 1000
    return f'{bps:.2f} Tbps'


def format_ms(ms: float) -> str:
    """格式化毫秒值。"""
    if ms < 1:
        return f'{ms * 1000:.0f} μs'
    elif ms < 1000:
        return f'{ms:.2f} ms'
    else:
        return f'{ms / 1000:.2f} s'
