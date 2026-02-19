"""DNS 查询工具界面，查询结果 + 响应时间柱状图。"""

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QSpinBox, QSplitter, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from core.base_tool_widget import BaseToolWidget
from tools.dns_query.worker import DnsQueryWorker


class DnsQueryWidget(BaseToolWidget):
    """DNS 查询工具模块。"""

    RECORD_TYPES = ['A', 'AAAA', 'MX', 'CNAME', 'NS', 'TXT', 'SOA', 'PTR', 'SRV']

    def __init__(self, parent=None):
        self._query_history = []  # [(domain, type, time_ms), ...]
        super().__init__(title='DNS 查询', parent=parent)

    def _create_params_panel(self) -> QWidget:
        w = QWidget()
        layout = QFormLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)

        row = QHBoxLayout()

        self.input_domain = QLineEdit()
        self.input_domain.setPlaceholderText('域名，如 example.com')
        self.input_domain.setToolTip('输入要查询的域名')
        self.input_domain.setMinimumWidth(200)
        self.input_domain.returnPressed.connect(self._on_start)
        row.addWidget(QLabel('域名:'))
        row.addWidget(self.input_domain)

        row.addSpacing(16)
        self.input_type = QComboBox()
        self.input_type.addItems(self.RECORD_TYPES)
        self.input_type.setToolTip(
            'A=IPv4地址  AAAA=IPv6地址  MX=邮件服务器\n'
            'CNAME=别名  NS=域名服务器  TXT=文本记录\n'
            'SOA=授权起始  PTR=反向解析  SRV=服务记录')
        row.addWidget(QLabel('记录类型:'))
        row.addWidget(self.input_type)

        row.addSpacing(16)
        self.input_server = QLineEdit()
        self.input_server.setPlaceholderText('留空使用系统默认')
        self.input_server.setToolTip(
            '指定 DNS 服务器地址，留空使用系统默认\n'
            '常用: 8.8.8.8(Google)  114.114.114.114(国内)\n'
            '223.5.5.5(阿里)  1.1.1.1(Cloudflare)')
        self.input_server.setMinimumWidth(140)
        row.addWidget(QLabel('DNS 服务器:'))
        row.addWidget(self.input_server)

        row.addSpacing(16)
        self.input_timeout = QSpinBox()
        self.input_timeout.setRange(1, 30)
        self.input_timeout.setValue(5)
        self.input_timeout.setSuffix(' 秒')
        self.input_timeout.setToolTip('等待 DNS 服务器响应的最长时间')
        row.addWidget(QLabel('超时:'))
        row.addWidget(self.input_timeout)

        row.addStretch()
        layout.addRow(row)
        return w

    def _create_chart_area(self) -> QWidget:
        splitter = QSplitter(Qt.Orientation.Vertical)

        # 结果表格
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(['域名', '类型', '记录值', 'TTL', '响应时间'])
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        header = self.table.horizontalHeader()
        header.setStretchLastSection(True)
        for i in range(5):
            header.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        splitter.addWidget(self.table)

        # 响应时间柱状图
        self.bar_widget = pg.PlotWidget()
        self.bar_widget.setLabel('left', '响应时间', units='ms')
        self.bar_widget.setLabel('bottom', '查询序号')
        self.bar_widget.showGrid(x=False, y=True, alpha=0.3)
        self.bar_item = pg.BarGraphItem(x=[], height=[], width=0.6,
                                        brush=pg.mkBrush('#a6e3a1'))
        self.bar_widget.addItem(self.bar_item)
        splitter.addWidget(self.bar_widget)

        splitter.setSizes([300, 200])
        return splitter

    def _create_result_panel(self) -> QWidget:
        w = QWidget()
        layout = QHBoxLayout(w)
        layout.setContentsMargins(0, 4, 0, 0)

        info_group = QGroupBox('查询信息')
        info_layout = QVBoxLayout(info_group)
        self.info_label = QLabel('等待查询...')
        self.info_label.setWordWrap(True)
        self.info_label.setStyleSheet('font-family: Consolas, monospace; font-size: 12px;')
        info_layout.addWidget(self.info_label)
        layout.addWidget(info_group)

        return w

    def _create_worker(self):
        domain = self.input_domain.text().strip()
        if not domain:
            self.label_status.setText('请输入域名')
            return None

        return DnsQueryWorker(
            domain=domain,
            record_type=self.input_type.currentText(),
            dns_server=self.input_server.text().strip(),
            timeout=self.input_timeout.value(),
        )

    def _on_result(self, data: dict):
        if data.get('success'):
            domain = data['domain']
            rtype = data['type']
            elapsed = data['time']
            ttl = data.get('ttl', '')
            records = data['records']

            for record in records:
                row = self.table.rowCount()
                self.table.insertRow(row)
                self.table.setItem(row, 0, QTableWidgetItem(domain))
                self.table.setItem(row, 1, QTableWidgetItem(rtype))
                self.table.setItem(row, 2, QTableWidgetItem(record))
                self.table.setItem(row, 3, QTableWidgetItem(str(ttl)))
                self.table.setItem(row, 4, QTableWidgetItem(f'{elapsed:.2f} ms'))

            self.table.scrollToBottom()
            self._query_history.append((domain, rtype, elapsed))
            self._update_chart()

            self.info_label.setText(
                f'查询: {domain} ({rtype})\n'
                f'DNS 服务器: {data["server"]}\n'
                f'记录数: {len(records)}  TTL: {ttl}\n'
                f'响应时间: {elapsed:.2f} ms'
            )
        else:
            self.info_label.setText(
                f'查询: {data["domain"]} ({data["type"]})\n'
                f'错误: {data.get("error", "未知错误")}'
            )

    def _update_chart(self):
        if self._query_history:
            x = list(range(1, len(self._query_history) + 1))
            heights = [h[2] for h in self._query_history]
            self.bar_item.setOpts(x=x, height=heights, width=0.6)

    def _on_reset(self):
        pass  # DNS 查询保留历史记录，不清空

    def on_theme_changed(self, theme_name: str):
        if theme_name == 'dark':
            self.bar_widget.setBackground('#1e1e2e')
            self.bar_item.setOpts(brush=pg.mkBrush('#a6e3a1'))
        else:
            self.bar_widget.setBackground('#ffffff')
            self.bar_item.setOpts(brush=pg.mkBrush('#40a02b'))
