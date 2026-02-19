"""平台相关工具函数。"""

import subprocess
import locale


def get_system_encoding() -> str:
    """获取系统控制台编码，中文 Windows 通常为 gbk。"""
    return locale.getpreferredencoding(False) or 'utf-8'


def run_command(args: list[str], encoding: str | None = None) -> subprocess.Popen:
    """启动子进程，返回 Popen 对象用于流式读取。"""
    enc = encoding or get_system_encoding()
    return subprocess.Popen(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding=enc,
        errors='replace',
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
