"""主窗口，左侧导航栏 + 右侧内容区。"""

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon, QFont
from PySide6.QtWidgets import (
    QHBoxLayout, QListWidget, QListWidgetItem, QMainWindow,
    QPushButton, QStackedWidget, QVBoxLayout, QWidget, QLabel,
)

from core.theme_manager import ThemeManager


class MainWindow(QMainWindow):
    """应用主窗口。"""

    NAV_ITEMS = [
        ('Ping', 'ping'),
        ('TCPPing', 'tcp_ping'),
        ('MTR', 'mtr'),
        ('iPerf3', 'iperf3'),
        ('DNS 查询', 'dns_query'),
        ('端口扫描', 'port_scan'),
        ('HTTP 测试', 'http_test'),
        ('批量 Ping', 'batch_ping'),
        ('子网计算器', 'subnet_calc'),
        ('Whois', 'whois_query'),
        ('本机信息', 'local_info'),
        ('路由/ARP', 'route_arp'),
        ('网段扫描', 'net_scan'),
        ('MAC 查询', 'mac_lookup'),
    ]

    def __init__(self):
        super().__init__()
        self.setWindowTitle('网络运维工具箱')
        self.setMinimumSize(960, 640)
        self.resize(1100, 720)

        self._tool_widgets: dict[str, QWidget] = {}
        self._init_ui()
        ThemeManager.apply_theme(ThemeManager.DARK)

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # --- 左侧导航栏 ---
        nav_panel = QWidget()
        nav_panel.setObjectName('navPanel')
        nav_panel.setFixedWidth(160)
        nav_layout = QVBoxLayout(nav_panel)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(0)

        # 标题
        title_label = QLabel('网络运维工具箱')
        title_label.setObjectName('navTitle')
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setFixedHeight(48)
        nav_layout.addWidget(title_label)

        # 导航列表
        self.nav_list = QListWidget()
        self.nav_list.setObjectName('navList')
        for display_name, key in self.NAV_ITEMS:
            item = QListWidgetItem(display_name)
            item.setData(Qt.ItemDataRole.UserRole, key)
            item.setSizeHint(QSize(160, 40))
            self.nav_list.addItem(item)

        self.nav_list.currentRowChanged.connect(self._on_nav_changed)
        nav_layout.addWidget(self.nav_list)

        # 主题切换按钮
        self.btn_theme = QPushButton('切换主题')
        self.btn_theme.setObjectName('btnTheme')
        self.btn_theme.setFixedHeight(36)
        self.btn_theme.clicked.connect(self._on_toggle_theme)
        nav_layout.addWidget(self.btn_theme)

        main_layout.addWidget(nav_panel)

        # --- 右侧内容区 ---
        self.stack = QStackedWidget()
        self.stack.setObjectName('contentStack')
        main_layout.addWidget(self.stack)

        # 注册工具模块
        self._register_tools()

        # 默认选中第一个
        if self.nav_list.count() > 0:
            self.nav_list.setCurrentRow(0)

    def _register_tools(self):
        """注册所有工具模块。未实现的模块显示占位页面。"""
        for display_name, key in self.NAV_ITEMS:
            widget = self._create_tool_widget(key)
            if widget is None:
                widget = self._create_placeholder(display_name)
            self._tool_widgets[key] = widget
            self.stack.addWidget(widget)

    def _create_tool_widget(self, key: str) -> QWidget | None:
        """根据 key 创建对应的工具 Widget，返回 None 表示尚未实现。"""
        try:
            if key == 'ping':
                from tools.ping.widget import PingWidget
                return PingWidget()
            elif key == 'tcp_ping':
                from tools.tcp_ping.widget import TcpPingWidget
                return TcpPingWidget()
            elif key == 'mtr':
                from tools.mtr.widget import MtrWidget
                return MtrWidget()
            elif key == 'iperf3':
                from tools.iperf3.widget import Iperf3Widget
                return Iperf3Widget()
            elif key == 'dns_query':
                from tools.dns_query.widget import DnsQueryWidget
                return DnsQueryWidget()
            elif key == 'port_scan':
                from tools.port_scan.widget import PortScanWidget
                return PortScanWidget()
            elif key == 'http_test':
                from tools.http_test.widget import HttpTestWidget
                return HttpTestWidget()
            elif key == 'batch_ping':
                from tools.batch_ping.widget import BatchPingWidget
                return BatchPingWidget()
            elif key == 'subnet_calc':
                from tools.subnet_calc.widget import SubnetCalcWidget
                return SubnetCalcWidget()
            elif key == 'whois_query':
                from tools.whois_query.widget import WhoisWidget
                return WhoisWidget()
            elif key == 'local_info':
                from tools.local_info.widget import LocalInfoWidget
                return LocalInfoWidget()
            elif key == 'route_arp':
                from tools.route_arp.widget import RouteArpWidget
                return RouteArpWidget()
            elif key == 'net_scan':
                from tools.net_scan.widget import NetScanWidget
                return NetScanWidget()
            elif key == 'mac_lookup':
                from tools.mac_lookup.widget import MacLookupWidget
                return MacLookupWidget()
        except ImportError:
            return None
        return None

    def _create_placeholder(self, name: str) -> QWidget:
        """创建占位页面。"""
        w = QWidget()
        layout = QVBoxLayout(w)
        label = QLabel(f'{name}\n\n开发中...')
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet('font-size: 18px; color: #888;')
        layout.addWidget(label)
        return w

    def _on_nav_changed(self, index: int):
        if 0 <= index < self.stack.count():
            self.stack.setCurrentIndex(index)

    def _on_toggle_theme(self):
        new_theme = ThemeManager.toggle_theme()
        # 通知所有已注册的工具模块刷新图表配色
        for widget in self._tool_widgets.values():
            if hasattr(widget, 'on_theme_changed'):
                widget.on_theme_changed(new_theme)
