"""资源路径辅助模块，兼容开发环境和 PyInstaller 打包环境。"""

import os
import sys


def get_resource_path(relative_path: str) -> str:
    """获取资源文件的绝对路径。

    开发时返回项目根目录下的路径，打包后返回 _MEIPASS 临时目录下的路径。
    """
    if hasattr(sys, '_MEIPASS'):
        base_path = sys._MEIPASS
    else:
        base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


def get_iperf3_path() -> str:
    """获取内嵌 iperf3.exe 的路径。"""
    return get_resource_path(os.path.join('resources', 'iperf3.exe'))


def get_theme_path(theme_name: str) -> str:
    """获取主题 QSS 文件路径。"""
    return get_resource_path(os.path.join('resources', 'themes', f'{theme_name}.qss'))
