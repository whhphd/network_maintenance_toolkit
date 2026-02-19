"""Ping 工具界面，实时延迟折线图 + 统计面板。"""

import time
from collections import deque

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QRadioButton, QSpinBox,
    QVBoxLayout, QWidget,
)

from core.base_tool_widget import BaseToolWidget
from core.theme_manager import ThemeManager
from tools.ping.worker import PingWorker


class PingWidget(BaseToolWidget):
    """Ping 工具模块。"""

    MAX_POINTS = 200  # 图表最多显示点数

    def __init__(self, parent=None):
        self._latencies = deque(maxlen=self.MAX_POINTS)
        self._x_data = deque(maxlen=self.MAX_POINTS)
        self._stats = {'sent': 0, 'recv': 0, 'lost': 0,
                       'min': float('inf'), 'max': 0, 'sum': 0}
        super().__init__(title='Ping', parent=parent)

    def _create_params_panel(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        # 第一行：目标、包大小、MTU快速选择
        row1 = QHBoxLayout()

        self.input_target = QLineEdit()
        self.input_target.setPlaceholderText('IP 地址或域名，如 8.8.8.8')
        self.input_target.setToolTip('输入要测试的 IP 地址或域名')
        self.input_target.setMinimumWidth(200)
        self.input_target.returnPressed.connect(self._on_start)
        row1.addWidget(QLabel('目标地址:'))
        row1.addWidget(self.input_target)

        row1.addSpacing(16)
        self.input_size = QSpinBox()
        self.input_size.setRange(1, 65500)
        self.input_size.setValue(32)
        self.input_size.setToolTip('ICMP 数据部分大小(字节)，默认 32')
        row1.addWidget(QLabel('包大小:'))
        row1.addWidget(self.input_size)

        # MTU 快速选择按钮
        row1.addSpacing(8)
        btn_mtu = QPushButton(' MTU 1472 ')
        btn_mtu.setToolTip('设置包大小为 1472 字节（MTU 1500 - 28字节IP/ICMP头）')
        btn_mtu.clicked.connect(lambda: self.input_size.setValue(1472))
        row1.addWidget(btn_mtu)

        row1.addStretch()
        layout.addLayout(row1)

        # 第二行：间隔、超时、ping模式
        row2 = QHBoxLayout()

        self.input_interval = QComboBox()
        self.input_interval.addItems(['0.5', '1', '2', '5'])
        self.input_interval.setCurrentText('1')
        self.input_interval.setEditable(True)
        self.input_interval.setToolTip('两次 Ping 之间的等待时间')
        row2.addWidget(QLabel('间隔(秒):'))
        row2.addWidget(self.input_interval)

        row2.addSpacing(16)
        self.input_timeout = QSpinBox()
        self.input_timeout.setRange(100, 30000)
        self.input_timeout.setValue(1000)
        self.input_timeout.setSingleStep(100)
        self.input_timeout.setSuffix(' ms')
        self.input_timeout.setToolTip('等待回复的最长时间，局域网建议 1000ms，外网建议 3000-5000ms')
        row2.addWidget(QLabel('超时:'))
        row2.addWidget(self.input_timeout)

        # Ping 模式：一直 ping / 指定次数
        row2.addSpacing(24)
        self.radio_continuous = QRadioButton('持续 Ping')
        self.radio_continuous.setToolTip('一直 Ping 直到手动停止')
        self.radio_count = QRadioButton('指定次数')
        self.radio_count.setToolTip('Ping 指定次数后自动停止')
        self.radio_continuous.setChecked(True)
        row2.addWidget(self.radio_continuous)
        row2.addWidget(self.radio_count)

        self.input_count = QSpinBox()
        self.input_count.setRange(1, 99999)
        self.input_count.setValue(100)
        self.input_count.setEnabled(False)
        self.input_count.setToolTip('Ping 的总次数')
        row2.addWidget(self.input_count)

        self.radio_count.toggled.connect(self.input_count.setEnabled)

        row2.addStretch()
        layout.addLayout(row2)

        return w

    def _create_chart_area(self) -> QWidget:
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setLabel('left', '延迟', units='ms')
        self.plot_widget.setLabel('bottom', '序号')
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3)
        self.plot_widget.setMouseEnabled(x=True, y=True)

        # 延迟曲线
        pen = pg.mkPen(color='#89b4fa', width=2)
        self.curve = self.plot_widget.plot([], [], pen=pen, name='延迟')

        # 超时标记（红色散点）
        self.timeout_scatter = pg.ScatterPlotItem(
            size=8, brush=pg.mkBrush('#f38ba8'), pen=pg.mkPen(None))
        self.plot_widget.addItem(self.timeout_scatter)

        # 平均线
        self.avg_line = pg.InfiniteLine(
            angle=0, pen=pg.mkPen('#a6e3a1', width=1, style=Qt.PenStyle.DashLine))
        self.plot_widget.addItem(self.avg_line)

        return self.plot_widget

    def _create_result_panel(self) -> QWidget:
        w = QWidget()
        main_layout = QHBoxLayout(w)
        main_layout.setContentsMargins(0, 4, 0, 0)

        # 统计面板
        stats_group = QGroupBox('统计')
        grid = QGridLayout(stats_group)

        labels = [
            ('已发送:', 'sent'), ('已接收:', 'recv'),
            ('丢失:', 'lost'), ('丢包率:', 'loss_rate'),
            ('最小延迟:', 'min'), ('最大延迟:', 'max'),
            ('平均延迟:', 'avg'), ('最新延迟:', 'last'),
        ]

        self.stat_labels = {}
        for i, (text, key) in enumerate(labels):
            row, col = divmod(i, 4)
            lbl = QLabel(text)
            val = QLabel('--')
            val.setObjectName(f'stat_{key}')
            val.setStyleSheet('font-weight: bold; font-size: 14px;')
            grid.addWidget(lbl, row, col * 2)
            grid.addWidget(val, row, col * 2 + 1)
            self.stat_labels[key] = val

        main_layout.addWidget(stats_group)

        # 最新日志
        log_group = QGroupBox('日志')
        log_layout = QVBoxLayout(log_group)
        self.log_label = QLabel('')
        self.log_label.setWordWrap(True)
        self.log_label.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.log_label.setStyleSheet('font-family: Consolas, monospace; font-size: 12px;')
        log_layout.addWidget(self.log_label)
        main_layout.addWidget(log_group)

        return w

    def _create_worker(self):
        target = self.input_target.text().strip()
        if not target:
            self.label_status.setText('请输入目标地址')
            return None

        try:
            interval = float(self.input_interval.currentText())
        except ValueError:
            interval = 1.0

        max_count = 0  # 持续 ping
        if self.radio_count.isChecked():
            max_count = self.input_count.value()

        return PingWorker(
            target=target,
            packet_size=self.input_size.value(),
            interval=interval,
            timeout=self.input_timeout.value(),
            max_count=max_count,
        )

    def _on_result(self, data: dict):
        seq = data['seq']
        latency = data['time']
        self._stats['sent'] += 1

        if data['success']:
            self._stats['recv'] += 1
            self._stats['min'] = min(self._stats['min'], latency)
            self._stats['max'] = max(self._stats['max'], latency)
            self._stats['sum'] += latency

            self._latencies.append(latency)
            self._x_data.append(seq)
        else:
            self._stats['lost'] += 1
            self._latencies.append(0)
            self._x_data.append(seq)

        self._update_chart(data)
        self._update_stats(data)
        self._update_log(data)

    def _update_chart(self, data: dict):
        x = list(self._x_data)
        y = list(self._latencies)

        # 正常延迟曲线（过滤超时点）
        valid_x = [xi for xi, yi in zip(x, y) if yi > 0]
        valid_y = [yi for yi in y if yi > 0]
        self.curve.setData(valid_x, valid_y)

        # 超时散点
        timeout_x = [xi for xi, yi in zip(x, y) if yi == 0]
        if timeout_x:
            self.timeout_scatter.setData(timeout_x, [0] * len(timeout_x))
        else:
            self.timeout_scatter.setData([], [])

        # 平均线
        if self._stats['recv'] > 0:
            avg = self._stats['sum'] / self._stats['recv']
            self.avg_line.setValue(avg)

    def _update_stats(self, data: dict):
        s = self._stats
        sent = s['sent']
        recv = s['recv']
        lost = s['lost']
        loss_rate = (lost / sent * 100) if sent > 0 else 0
        avg = (s['sum'] / recv) if recv > 0 else 0

        self.stat_labels['sent'].setText(str(sent))
        self.stat_labels['recv'].setText(str(recv))
        self.stat_labels['lost'].setText(str(lost))
        self.stat_labels['loss_rate'].setText(f'{loss_rate:.1f}%')

        if recv > 0:
            self.stat_labels['min'].setText(f'{s["min"]:.2f} ms')
            self.stat_labels['max'].setText(f'{s["max"]:.2f} ms')
            self.stat_labels['avg'].setText(f'{avg:.2f} ms')

        if data['success']:
            self.stat_labels['last'].setText(f'{data["time"]:.2f} ms')
        else:
            self.stat_labels['last'].setText('超时')
            self.stat_labels['last'].setStyleSheet(
                'font-weight: bold; font-size: 14px; color: #f38ba8;')

        if data['success']:
            self.stat_labels['last'].setStyleSheet(
                'font-weight: bold; font-size: 14px;')

    def _update_log(self, data: dict):
        if data['success']:
            line = (f"来自 {data['target']} 的回复: "
                    f"字节={data['bytes']} 时间={data['time']:.0f}ms "
                    f"TTL={data['ttl']}")
        else:
            line = f"请求超时 (seq={data['seq']})"

        # 保留最近 8 行日志
        current = self.log_label.text()
        lines = current.split('\n') if current else []
        lines.append(line)
        if len(lines) > 8:
            lines = lines[-8:]
        self.log_label.setText('\n'.join(lines))

    def _on_reset(self):
        self._latencies.clear()
        self._x_data.clear()
        self._stats = {'sent': 0, 'recv': 0, 'lost': 0,
                       'min': float('inf'), 'max': 0, 'sum': 0}
        self.curve.setData([], [])
        self.timeout_scatter.setData([], [])
        self.avg_line.setValue(0)
        for val in self.stat_labels.values():
            val.setText('--')
        self.log_label.setText('')

    def on_theme_changed(self, theme_name: str):
        """主题切换时刷新图表配色。"""
        if theme_name == 'dark':
            self.plot_widget.setBackground('#1e1e2e')
            self.curve.setPen(pg.mkPen('#89b4fa', width=2))
        else:
            self.plot_widget.setBackground('#ffffff')
            self.curve.setPen(pg.mkPen('#1e66f5', width=2))
