"""网段扫描工具界面，发现子网内在线主机及其 MAC/厂商/主机名。"""

import ipaddress
import socket

import psutil
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QProgressBar, QPushButton, QSpinBox, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from core.base_tool_widget import BaseToolWidget
from tools.net_scan.worker import NetScanWorker


class NetScanWidget(BaseToolWidget):
    """网段扫描工具模块。"""

    def __init__(self, parent=None):
        self._results: list[dict] = []
        self._online_count = 0
        self._show_offline = False
        super().__init__(title='网段扫描', parent=parent)

    def _create_params_panel(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        # 参数行
        row = QHBoxLayout()

        self.input_subnet = QLineEdit()
        self.input_subnet.setPlaceholderText('如 192.168.1.0/24')
        self.input_subnet.setToolTip('输入 CIDR 格式的子网，如 192.168.1.0/24')
        self.input_subnet.setMinimumWidth(200)
        self.input_subnet.returnPressed.connect(self._on_start)
        row.addWidget(QLabel('子网:'))
        row.addWidget(self.input_subnet)

        row.addSpacing(16)
        self.input_timeout = QSpinBox()
        self.input_timeout.setRange(100, 10000)
        self.input_timeout.setValue(1000)
        self.input_timeout.setSuffix(' ms')
        self.input_timeout.setToolTip('等待 Ping 回复的最长时间，局域网建议 500-1000ms')
        row.addWidget(QLabel('超时:'))
        row.addWidget(self.input_timeout)

        row.addSpacing(16)
        self.input_threads = QSpinBox()
        self.input_threads.setRange(1, 200)
        self.input_threads.setValue(50)
        self.input_threads.setToolTip('并发扫描线程数，建议 30-100')
        row.addWidget(QLabel('线程数:'))
        row.addWidget(self.input_threads)

        row.addSpacing(16)
        self.check_show_offline = QCheckBox('显示离线主机')
        self.check_show_offline.setToolTip('勾选后表格中也显示未响应的 IP')
        self.check_show_offline.toggled.connect(self._on_toggle_offline)
        row.addWidget(self.check_show_offline)

        row.addStretch()
        layout.addLayout(row)

        # 快速选择行：自动检测本机网卡子网
        preset_row = QHBoxLayout()
        preset_row.addWidget(QLabel('本机子网:'))
        subnets = self._detect_local_subnets()
        if subnets:
            for label, cidr in subnets:
                btn = QPushButton(f'{label} ({cidr})')
                btn.setToolTip(f'扫描 {cidr}')
                btn.clicked.connect(
                    lambda checked, c=cidr: self.input_subnet.setText(c))
                preset_row.addWidget(btn)
        else:
            preset_row.addWidget(QLabel('未检测到'))
        preset_row.addStretch()
        layout.addLayout(preset_row)

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFixedHeight(18)
        layout.addWidget(self.progress_bar)

        return w

    def _create_chart_area(self) -> QWidget:
        # 结果表格
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(
            ['状态', 'IP 地址', 'MAC 地址', '厂商', '主机名', '延迟'])
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSortingEnabled(True)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        return self.table

    def _create_result_panel(self) -> QWidget:
        w = QWidget()
        layout = QHBoxLayout(w)
        layout.setContentsMargins(0, 4, 0, 0)

        stats_group = QGroupBox('扫描统计')
        stats_layout = QHBoxLayout(stats_group)

        self.label_total = QLabel('已扫描: --')
        self.label_online = QLabel('在线: --')
        self.label_offline = QLabel('离线: --')
        self.label_online.setStyleSheet('font-weight: bold; color: #a6e3a1;')

        stats_layout.addWidget(self.label_total)
        stats_layout.addSpacing(24)
        stats_layout.addWidget(self.label_online)
        stats_layout.addSpacing(24)
        stats_layout.addWidget(self.label_offline)
        stats_layout.addStretch()

        layout.addWidget(stats_group)
        return w

    def _create_worker(self):
        subnet = self.input_subnet.text().strip()
        if not subnet:
            self.label_status.setText('请输入子网地址')
            return None

        # 验证子网格式
        try:
            net = ipaddress.IPv4Network(subnet, strict=False)
            host_count = net.num_addresses - 2
            if host_count <= 0:
                self.label_status.setText('子网太小，没有可用主机')
                return None
        except ValueError:
            self.label_status.setText('子网格式错误，请使用 CIDR 格式如 192.168.1.0/24')
            return None

        self.progress_bar.setVisible(True)
        self.progress_bar.setMaximum(host_count)
        self.progress_bar.setValue(0)

        return NetScanWorker(
            subnet=subnet,
            timeout=self.input_timeout.value(),
            max_threads=self.input_threads.value(),
        )

    def _on_start(self):
        super()._on_start()
        if self._worker:
            self._worker.progress.connect(self._on_progress)

    def _on_result(self, data: dict):
        self._results.append(data)
        if data['alive']:
            self._online_count += 1

        # 根据过滤条件决定是否显示
        if data['alive'] or self._show_offline:
            self._add_table_row(data)

        self._update_stats()

    def _add_table_row(self, data: dict):
        """向表格添加一行。"""
        self.table.setSortingEnabled(False)
        row = self.table.rowCount()
        self.table.insertRow(row)

        # 状态
        if data['alive']:
            status_item = QTableWidgetItem('● 在线')
            status_item.setForeground(pg.mkColor('#a6e3a1'))
        else:
            status_item = QTableWidgetItem('○ 离线')
            status_item.setForeground(pg.mkColor('#6c7086'))
        self.table.setItem(row, 0, status_item)

        # IP (用于正确排序，存储原始 IP 整数值)
        ip_item = QTableWidgetItem(data['ip'])
        try:
            ip_item.setData(Qt.ItemDataRole.UserRole,
                            int(ipaddress.IPv4Address(data['ip'])))
        except ValueError:
            pass
        self.table.setItem(row, 1, ip_item)

        self.table.setItem(row, 2, QTableWidgetItem(data.get('mac', '')))
        self.table.setItem(row, 3, QTableWidgetItem(data.get('vendor', '')))
        self.table.setItem(row, 4, QTableWidgetItem(data.get('hostname', '')))

        # 延迟
        latency = data.get('latency', -1)
        if latency >= 0:
            lat_item = QTableWidgetItem(f'{latency:.0f} ms')
            lat_item.setData(Qt.ItemDataRole.UserRole, latency)
        else:
            lat_item = QTableWidgetItem('--')
            lat_item.setData(Qt.ItemDataRole.UserRole, 99999)
        self.table.setItem(row, 5, lat_item)

        self.table.setSortingEnabled(True)

    def _on_progress(self, current, total):
        self.progress_bar.setValue(current)
        self.label_status.setText(f'扫描中 {current}/{total}')

    def _on_toggle_offline(self, checked: bool):
        """切换是否显示离线主机，重建表格。"""
        self._show_offline = checked
        self._rebuild_table()

    def _rebuild_table(self):
        """根据当前过滤条件重建表格。"""
        self.table.setSortingEnabled(False)
        self.table.setRowCount(0)
        for data in self._results:
            if data['alive'] or self._show_offline:
                self._add_table_row(data)
        self.table.setSortingEnabled(True)

    def _update_stats(self):
        total = len(self._results)
        self.label_total.setText(f'已扫描: {total}')
        self.label_online.setText(f'在线: {self._online_count}')
        self.label_offline.setText(f'离线: {total - self._online_count}')

    def _on_reset(self):
        self._results = []
        self._online_count = 0
        self.table.setRowCount(0)
        self.label_total.setText('已扫描: --')
        self.label_online.setText('在线: --')
        self.label_offline.setText('离线: --')
        self.progress_bar.setValue(0)

    def _on_worker_finished(self):
        super()._on_worker_finished()
        self.progress_bar.setVisible(False)

    def on_theme_changed(self, theme_name: str):
        pass  # 表格颜色由 QSS 控制

    @staticmethod
    def _detect_local_subnets() -> list[tuple[str, str]]:
        """检测本机网卡的 IPv4 子网，返回 [(网卡名, CIDR), ...]。"""
        results = []
        addrs = psutil.net_if_addrs()
        stats = psutil.net_if_stats()
        for iface, addr_list in addrs.items():
            stat = stats.get(iface)
            if not stat or not stat.isup:
                continue
            for addr in addr_list:
                if addr.family != socket.AF_INET:
                    continue
                ip = addr.address
                mask = addr.netmask
                if not ip or not mask or ip.startswith('127.'):
                    continue
                try:
                    net = ipaddress.IPv4Network(f'{ip}/{mask}', strict=False)
                    # 跳过太大的子网 (> /16)
                    if net.prefixlen < 16:
                        continue
                    cidr = str(net)
                    # 简化网卡名
                    short_name = iface
                    if len(iface) > 15:
                        short_name = iface[:12] + '...'
                    results.append((short_name, cidr))
                except ValueError:
                    continue
        return results
