"""路由表/ARP 表界面，读取系统路由和 ARP 缓存。"""

import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGroupBox, QHBoxLayout, QHeaderView, QPushButton,
    QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from utils.platform_utils import run_command


class RouteArpWidget(QWidget):
    """路由表/ARP 表模块，无需 Worker。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()
        self._refresh()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(8)

        # 刷新按钮
        top_row = QHBoxLayout()
        self.btn_refresh = QPushButton('刷新')
        self.btn_refresh.setObjectName('btnStart')
        self.btn_refresh.setFixedWidth(100)
        self.btn_refresh.clicked.connect(self._refresh)
        top_row.addWidget(self.btn_refresh)
        top_row.addStretch()
        layout.addLayout(top_row)

        # Tab 切换
        self.tabs = QTabWidget()

        # 路由表
        self.route_table = QTableWidget()
        self.route_table.setColumnCount(5)
        self.route_table.setHorizontalHeaderLabels([
            '目标网络', '子网掩码', '网关', '接口', '跃点数',
        ])
        self.route_table.setAlternatingRowColors(True)
        self.route_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.route_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        header = self.route_table.horizontalHeader()
        header.setStretchLastSection(True)
        for i in range(5):
            header.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        self.tabs.addTab(self.route_table, '路由表')

        # ARP 表
        self.arp_table = QTableWidget()
        self.arp_table.setColumnCount(3)
        self.arp_table.setHorizontalHeaderLabels(['IP 地址', 'MAC 地址', '类型'])
        self.arp_table.setAlternatingRowColors(True)
        self.arp_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.arp_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        header2 = self.arp_table.horizontalHeader()
        header2.setStretchLastSection(True)
        for i in range(3):
            header2.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        self.tabs.addTab(self.arp_table, 'ARP 表')

        layout.addWidget(self.tabs)

    def _refresh(self):
        self._load_routes()
        self._load_arp()

    def _load_routes(self):
        """解析 route print 输出。"""
        proc = run_command(['route', 'print', '-4'])
        output = proc.stdout.read()
        proc.wait()

        rows = []
        in_table = False
        for line in output.splitlines():
            line = line.strip()

            # 检测表头
            if re.match(r'^\s*网络目标|Network Destination', line, re.IGNORECASE):
                in_table = True
                continue

            if in_table:
                if not line or line.startswith('='):
                    if rows:
                        break
                    continue

                parts = line.split()
                if len(parts) >= 4:
                    dest = parts[0]
                    mask = parts[1]
                    gateway = parts[2]
                    iface = parts[3] if len(parts) > 3 else ''
                    metric = parts[4] if len(parts) > 4 else ''
                    rows.append((dest, mask, gateway, iface, metric))

        self.route_table.setRowCount(len(rows))
        for i, (dest, mask, gw, iface, metric) in enumerate(rows):
            self.route_table.setItem(i, 0, QTableWidgetItem(dest))
            self.route_table.setItem(i, 1, QTableWidgetItem(mask))
            self.route_table.setItem(i, 2, QTableWidgetItem(gw))
            self.route_table.setItem(i, 3, QTableWidgetItem(iface))
            self.route_table.setItem(i, 4, QTableWidgetItem(metric))

    def _load_arp(self):
        """解析 arp -a 输出。"""
        proc = run_command(['arp', '-a'])
        output = proc.stdout.read()
        proc.wait()

        rows = []
        for line in output.splitlines():
            line = line.strip()
            # 匹配: 192.168.1.1    00-11-22-33-44-55    动态/dynamic
            match = re.match(
                r'(\d+\.\d+\.\d+\.\d+)\s+'
                r'([0-9a-fA-F-]{17})\s+'
                r'(\S+)',
                line
            )
            if match:
                rows.append((match.group(1), match.group(2), match.group(3)))

        self.arp_table.setRowCount(len(rows))
        for i, (ip, mac, atype) in enumerate(rows):
            self.arp_table.setItem(i, 0, QTableWidgetItem(ip))
            self.arp_table.setItem(i, 1, QTableWidgetItem(mac))
            self.arp_table.setItem(i, 2, QTableWidgetItem(atype))

    def on_theme_changed(self, theme_name: str):
        pass
