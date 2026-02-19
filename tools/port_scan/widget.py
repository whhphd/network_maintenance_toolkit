"""端口扫描工具界面，结果表格 + 端口状态可视化。"""

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QProgressBar, QPushButton, QSpinBox, QSplitter,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from core.base_tool_widget import BaseToolWidget
from tools.port_scan.worker import PortScanWorker


class PortScanWidget(BaseToolWidget):
    """端口扫描工具模块。"""

    def __init__(self, parent=None):
        self._open_ports = []
        self._closed_count = 0
        super().__init__(title='端口扫描', parent=parent)

    def _create_params_panel(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        row = QHBoxLayout()

        self.input_target = QLineEdit()
        self.input_target.setPlaceholderText('IP 地址或域名')
        self.input_target.setToolTip('输入要扫描的目标主机地址')
        self.input_target.setMinimumWidth(180)
        self.input_target.returnPressed.connect(self._on_start)
        row.addWidget(QLabel('目标地址:'))
        row.addWidget(self.input_target)

        row.addSpacing(16)
        self.input_port_start = QSpinBox()
        self.input_port_start.setRange(1, 65535)
        self.input_port_start.setValue(1)
        self.input_port_start.setToolTip('扫描范围的起始端口号')
        row.addWidget(QLabel('起始端口:'))
        row.addWidget(self.input_port_start)

        row.addSpacing(8)
        self.input_port_end = QSpinBox()
        self.input_port_end.setRange(1, 65535)
        self.input_port_end.setValue(1024)
        self.input_port_end.setToolTip('扫描范围的结束端口号')
        row.addWidget(QLabel('结束端口:'))
        row.addWidget(self.input_port_end)

        row.addSpacing(16)
        self.input_threads = QSpinBox()
        self.input_threads.setRange(1, 200)
        self.input_threads.setValue(50)
        self.input_threads.setToolTip('并发扫描数，太高可能触发防火墙拦截，建议 50-100')
        row.addWidget(QLabel('线程数:'))
        row.addWidget(self.input_threads)

        row.addSpacing(16)
        self.input_timeout = QSpinBox()
        self.input_timeout.setRange(100, 10000)
        self.input_timeout.setValue(500)
        self.input_timeout.setSuffix(' ms')
        self.input_timeout.setToolTip('等待端口响应的时间，局域网 200-500ms，外网建议 1000ms+')
        row.addWidget(QLabel('超时:'))
        row.addWidget(self.input_timeout)

        row.addStretch()
        layout.addLayout(row)

        # 常用端口快速选择
        preset_row = QHBoxLayout()
        preset_row.addWidget(QLabel('快速选择:'))
        presets = [
            ('Web', 80, 443),
            ('SSH/RDP', 22, 3389),
            ('数据库', 1433, 3306),
            ('常用', 1, 1024),
            ('全端口', 1, 65535),
        ]
        for label, start, end in presets:
            btn = QPushButton(label)
            btn.setToolTip(f'端口 {start}-{end}')
            btn.clicked.connect(
                lambda checked, s=start, e=end: (
                    self.input_port_start.setValue(s),
                    self.input_port_end.setValue(e),
                ))
            preset_row.addWidget(btn)
        preset_row.addStretch()
        layout.addLayout(preset_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFixedHeight(18)
        layout.addWidget(self.progress_bar)

        return w

    def _create_chart_area(self) -> QWidget:
        splitter = QSplitter(Qt.Orientation.Vertical)

        # 开放端口表格
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(['端口', '状态', '服务'])
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        header = self.table.horizontalHeader()
        header.setStretchLastSection(True)
        for i in range(3):
            header.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        splitter.addWidget(self.table)

        # 端口分布散点图
        self.scatter_widget = pg.PlotWidget()
        self.scatter_widget.setLabel('left', '状态')
        self.scatter_widget.setLabel('bottom', '端口号')
        self.scatter_widget.showGrid(x=True, y=False, alpha=0.3)
        self.scatter_widget.setYRange(-0.5, 1.5)

        self.scatter_open = pg.ScatterPlotItem(
            size=8, brush=pg.mkBrush('#a6e3a1'), pen=pg.mkPen(None))
        self.scatter_widget.addItem(self.scatter_open)
        splitter.addWidget(self.scatter_widget)

        splitter.setSizes([300, 200])
        return splitter

    def _create_result_panel(self) -> QWidget:
        w = QWidget()
        layout = QHBoxLayout(w)
        layout.setContentsMargins(0, 4, 0, 0)

        stats_group = QGroupBox('扫描统计')
        stats_layout = QHBoxLayout(stats_group)

        self.label_total = QLabel('总端口: --')
        self.label_open = QLabel('开放: --')
        self.label_closed = QLabel('关闭: --')
        self.label_open.setStyleSheet('font-weight: bold; color: #a6e3a1;')

        stats_layout.addWidget(self.label_total)
        stats_layout.addSpacing(24)
        stats_layout.addWidget(self.label_open)
        stats_layout.addSpacing(24)
        stats_layout.addWidget(self.label_closed)
        stats_layout.addStretch()

        layout.addWidget(stats_group)
        return w

    def _create_worker(self):
        target = self.input_target.text().strip()
        if not target:
            self.label_status.setText('请输入目标地址')
            return None

        port_start = self.input_port_start.value()
        port_end = self.input_port_end.value()
        if port_start > port_end:
            self.label_status.setText('起始端口不能大于结束端口')
            return None

        total = port_end - port_start + 1
        self.progress_bar.setVisible(True)
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(0)

        return PortScanWorker(
            target=target,
            port_start=port_start,
            port_end=port_end,
            timeout=self.input_timeout.value() / 1000,
            max_threads=self.input_threads.value(),
        )

    def _on_start(self):
        super()._on_start()
        if self._worker:
            self._worker.progress.connect(self._on_progress)

    def _on_result(self, data: dict):
        if data['open']:
            self._open_ports.append(data)
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(str(data['port'])))

            status_item = QTableWidgetItem('开放')
            status_item.setForeground(pg.mkColor('#a6e3a1'))
            self.table.setItem(row, 1, status_item)
            self.table.setItem(row, 2, QTableWidgetItem(data['service']))
            self.table.scrollToBottom()

            # 更新散点图
            x = [p['port'] for p in self._open_ports]
            y = [1] * len(x)
            self.scatter_open.setData(x, y)
        else:
            self._closed_count += 1

        self._update_stats()

    def _on_progress(self, current, total):
        self.progress_bar.setValue(current)
        self.label_status.setText(f'扫描中 {current}/{total}')

    def _update_stats(self):
        total = len(self._open_ports) + self._closed_count
        self.label_total.setText(f'已扫描: {total}')
        self.label_open.setText(f'开放: {len(self._open_ports)}')
        self.label_closed.setText(f'关闭: {self._closed_count}')

    def _on_reset(self):
        self._open_ports = []
        self._closed_count = 0
        self.table.setRowCount(0)
        self.scatter_open.setData([], [])
        self.label_total.setText('总端口: --')
        self.label_open.setText('开放: --')
        self.label_closed.setText('关闭: --')
        self.progress_bar.setValue(0)

    def _on_worker_finished(self):
        super()._on_worker_finished()
        self.progress_bar.setVisible(False)

    def on_theme_changed(self, theme_name: str):
        if theme_name == 'dark':
            self.scatter_widget.setBackground('#1e1e2e')
            self.scatter_open.setBrush(pg.mkBrush('#a6e3a1'))
        else:
            self.scatter_widget.setBackground('#ffffff')
            self.scatter_open.setBrush(pg.mkBrush('#40a02b'))
