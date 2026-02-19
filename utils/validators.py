"""输入校验工具。"""

import re
import ipaddress


def is_valid_ip(text: str) -> bool:
    """检查是否为合法 IPv4/IPv6 地址。"""
    try:
        ipaddress.ip_address(text.strip())
        return True
    except ValueError:
        return False


def is_valid_hostname(text: str) -> bool:
    """检查是否为合法主机名/域名。"""
    pattern = r'^(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.[A-Za-z0-9-]{1,63})*$'
    return bool(re.match(pattern, text.strip()))


def is_valid_target(text: str) -> bool:
    """检查是否为合法的 IP 或主机名。"""
    text = text.strip()
    return bool(text) and (is_valid_ip(text) or is_valid_hostname(text))


def is_valid_port(port) -> bool:
    """检查端口号是否合法。"""
    try:
        p = int(port)
        return 1 <= p <= 65535
    except (ValueError, TypeError):
        return False


def is_valid_url(text: str) -> bool:
    """检查是否为合法 URL。"""
    pattern = r'^https?://[^\s/$.?#].[^\s]*$'
    return bool(re.match(pattern, text.strip(), re.IGNORECASE))
