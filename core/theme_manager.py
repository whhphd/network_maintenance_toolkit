"""主题管理器，支持深色/浅色主题切换。"""

import pyqtgraph as pg
from PySide6.QtWidgets import QApplication

from core.resource_helper import get_theme_path


class ThemeManager:
    """管理应用主题切换。"""

    DARK = 'dark'
    LIGHT = 'light'

    _current_theme = DARK

    @classmethod
    def current_theme(cls) -> str:
        return cls._current_theme

    @classmethod
    def apply_theme(cls, theme_name: str):
        """应用指定主题。"""
        app = QApplication.instance()
        if not app:
            return

        qss_path = get_theme_path(theme_name)
        try:
            with open(qss_path, 'r', encoding='utf-8') as f:
                app.setStyleSheet(f.read())
        except FileNotFoundError:
            return

        # 同步 pyqtgraph 配色
        if theme_name == cls.DARK:
            pg.setConfigOption('background', '#1e1e2e')
            pg.setConfigOption('foreground', '#cdd6f4')
        else:
            pg.setConfigOption('background', '#ffffff')
            pg.setConfigOption('foreground', '#333333')

        cls._current_theme = theme_name

    @classmethod
    def toggle_theme(cls):
        """切换深色/浅色主题。"""
        new_theme = cls.LIGHT if cls._current_theme == cls.DARK else cls.DARK
        cls.apply_theme(new_theme)
        return new_theme

    @classmethod
    def is_dark(cls) -> bool:
        return cls._current_theme == cls.DARK
