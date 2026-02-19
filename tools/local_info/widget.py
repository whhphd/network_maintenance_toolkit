"""本机网络信息界面，展示网卡、IP、MAC、网关等。"""

import socket
import psutil

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGroupBox, QHBoxLayout, QHeaderView, QLabel, QPushButton,
    QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from utils.platform_utils import run_command


class LocalInfoWidget(QWidget):
    """本机网络信息模块，无需 Worker（本地信息直接读取）。"""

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

        self.label_hostname = QLabel('')
        self.label_hostname.setStyleSheet('font-size: 14px; font-weight: bold;')
        top_row.addSpacing(16)
        top_row.addWidget(self.label_hostname)
        top_row.addStretch()
        layout.addLayout(top_row)

        # 网卡信息滚动区
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.cards_container = QWidget()
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        scroll.setWidget(self.cards_container)
        layout.addWidget(scroll, stretch=1)

        # DNS 信息
        dns_group = QGroupBox('DNS 服务器')
        dns_layout = QVBoxLayout(dns_group)
        self.dns_label = QLabel('')
        self.dns_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.dns_label.setStyleSheet('font-family: Consolas, monospace;')
        dns_layout.addWidget(self.dns_label)
        layout.addWidget(dns_group)

    def _refresh(self):
        # 清空旧卡片
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        # 主机名
        hostname = socket.gethostname()
        self.label_hostname.setText(f'主机名: {hostname}')

        # 网卡信息
        addrs = psutil.net_if_addrs()
        stats = psutil.net_if_stats()

        for iface_name, addr_list in addrs.items():
            stat = stats.get(iface_name)
            is_up = stat.isup if stat else False

            card = QGroupBox(f'{iface_name}  {"● 已连接" if is_up else "○ 未连接"}')
            if is_up:
                card.setStyleSheet('QGroupBox { color: #a6e3a1; }')
            else:
                card.setStyleSheet('QGroupBox { color: #a6adc8; }')

            card_layout = QVBoxLayout(card)

            table = QTableWidget()
            table.setColumnCount(3)
            table.setHorizontalHeaderLabels(['类型', '地址', '掩码/前缀'])
            table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            table.setAlternatingRowColors(True)
            header = table.horizontalHeader()
            header.setStretchLastSection(True)
            for i in range(3):
                header.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)

            rows = []
            for addr in addr_list:
                if addr.family == socket.AF_INET:
                    rows.append(('IPv4', addr.address, addr.netmask or ''))
                elif addr.family == socket.AF_INET6:
                    rows.append(('IPv6', addr.address, addr.netmask or ''))
                elif addr.family == psutil.AF_LINK:
                    rows.append(('MAC', addr.address, ''))

            table.setRowCount(len(rows))
            for i, (atype, address, mask) in enumerate(rows):
                table.setItem(i, 0, QTableWidgetItem(atype))
                table.setItem(i, 1, QTableWidgetItem(address))
                table.setItem(i, 2, QTableWidgetItem(mask))

            table.setMaximumHeight(30 + len(rows) * 30)
            card_layout.addWidget(table)

            # 速度信息
            if stat:
                speed_text = f'速度: {stat.speed} Mbps  MTU: {stat.mtu}'
                speed_label = QLabel(speed_text)
                speed_label.setStyleSheet('font-size: 12px; color: #a6adc8;')
                card_layout.addWidget(speed_label)

            self.cards_layout.addWidget(card)

        # DNS 信息
        try:
            import dns.resolver
            resolver = dns.resolver.Resolver()
            dns_servers = resolver.nameservers
            self.dns_label.setText('\n'.join(dns_servers))
        except Exception:
            self.dns_label.setText('无法获取 DNS 信息')

    def on_theme_changed(self, theme_name: str):
        pass
