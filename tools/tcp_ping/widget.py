"""TCPPing 工具界面，实时延迟折线图 + 统计面板。"""

from collections import deque

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QSpinBox, QVBoxLayout, QWidget,
)

from core.base_tool_widget import BaseToolWidget
from core.theme_manager import ThemeManager
from tools.tcp_ping.worker import TcpPingWorker


class TcpPingWidget(BaseToolWidget):
    """TCPPing 工具模块。"""

    MAX_POINTS = 200

    def __init__(self, parent=None):
        self._latencies = deque(maxlen=self.MAX_POINTS)
        self._x_data = deque(maxlen=self.MAX_POINTS)
        self._stats = {'sent': 0, 'recv': 0, 'lost': 0,
                       'min': float('inf'), 'max': 0, 'sum': 0}
        super().__init__(title='TCPPing', parent=parent)

    def _create_params_panel(self) -> QWidget:
        w = QWidget()
        layout = QFormLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)

        row = QHBoxLayout()

        self.input_target = QLineEdit()
        self.input_target.setPlaceholderText('IP 地址或域名')
        self.input_target.setToolTip('输入要测试的 IP 地址或域名')
        self.input_target.setMinimumWidth(200)
        self.input_target.returnPressed.connect(self._on_start)
        row.addWidget(QLabel('目标地址:'))
        row.addWidget(self.input_target)

        row.addSpacing(16)
        self.input_port = QSpinBox()
        self.input_port.setRange(1, 65535)
        self.input_port.setValue(80)
        self.input_port.setToolTip('常用: 80(HTTP) 443(HTTPS) 22(SSH) 3389(RDP) 3306(MySQL)')
        row.addWidget(QLabel('端口:'))
        row.addWidget(self.input_port)

        row.addSpacing(16)
        self.input_interval = QComboBox()
        self.input_interval.addItems(['0.5', '1', '2', '5'])
        self.input_interval.setCurrentText('1')
        self.input_interval.setEditable(True)
        self.input_interval.setToolTip('两次探测之间的等待时间')
        row.addWidget(QLabel('间隔(秒):'))
        row.addWidget(self.input_interval)

        row.addSpacing(16)
        self.input_timeout = QSpinBox()
        self.input_timeout.setRange(1, 30)
        self.input_timeout.setValue(2)
        self.input_timeout.setSuffix(' 秒')
        self.input_timeout.setToolTip('等待 TCP 连接建立的最长时间')
        row.addWidget(QLabel('超时:'))
        row.addWidget(self.input_timeout)

        row.addStretch()
        layout.addRow(row)
        return w

    def _create_chart_area(self) -> QWidget:
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setLabel('left', '延迟', units='ms')
        self.plot_widget.setLabel('bottom', '序号')
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3)
        self.plot_widget.setMouseEnabled(x=True, y=True)

        pen = pg.mkPen(color='#f9e2af', width=2)
        self.curve = self.plot_widget.plot([], [], pen=pen, name='延迟')

        self.timeout_scatter = pg.ScatterPlotItem(
            size=8, brush=pg.mkBrush('#f38ba8'), pen=pg.mkPen(None))
        self.plot_widget.addItem(self.timeout_scatter)

        self.avg_line = pg.InfiniteLine(
            angle=0, pen=pg.mkPen('#a6e3a1', width=1, style=Qt.PenStyle.DashLine))
        self.plot_widget.addItem(self.avg_line)

        return self.plot_widget

    def _create_result_panel(self) -> QWidget:
        w = QWidget()
        main_layout = QHBoxLayout(w)
        main_layout.setContentsMargins(0, 4, 0, 0)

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
            val.setStyleSheet('font-weight: bold; font-size: 14px;')
            grid.addWidget(lbl, row, col * 2)
            grid.addWidget(val, row, col * 2 + 1)
            self.stat_labels[key] = val

        main_layout.addWidget(stats_group)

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

        return TcpPingWorker(
            target=target,
            port=self.input_port.value(),
            interval=interval,
            timeout=self.input_timeout.value(),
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
        else:
            self._stats['lost'] += 1
            self._latencies.append(0)

        self._x_data.append(seq)
        self._update_chart()
        self._update_stats(data)
        self._update_log(data)

    def _update_chart(self):
        x = list(self._x_data)
        y = list(self._latencies)

        valid_x = [xi for xi, yi in zip(x, y) if yi > 0]
        valid_y = [yi for yi in y if yi > 0]
        self.curve.setData(valid_x, valid_y)

        timeout_x = [xi for xi, yi in zip(x, y) if yi == 0]
        if timeout_x:
            self.timeout_scatter.setData(timeout_x, [0] * len(timeout_x))
        else:
            self.timeout_scatter.setData([], [])

        if self._stats['recv'] > 0:
            avg = self._stats['sum'] / self._stats['recv']
            self.avg_line.setValue(avg)

    def _update_stats(self, data: dict):
        s = self._stats
        sent, recv, lost = s['sent'], s['recv'], s['lost']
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
            self.stat_labels['last'].setStyleSheet('font-weight: bold; font-size: 14px;')
        else:
            self.stat_labels['last'].setText(data['error'] or '失败')
            self.stat_labels['last'].setStyleSheet(
                'font-weight: bold; font-size: 14px; color: #f38ba8;')

    def _update_log(self, data: dict):
        if data['success']:
            line = (f"TCP {data['target']}:{data['port']} "
                    f"连接成功 时间={data['time']:.2f}ms (seq={data['seq']})")
        else:
            line = (f"TCP {data['target']}:{data['port']} "
                    f"{data['error']} (seq={data['seq']})")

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
        if theme_name == 'dark':
            self.plot_widget.setBackground('#1e1e2e')
            self.curve.setPen(pg.mkPen('#f9e2af', width=2))
        else:
            self.plot_widget.setBackground('#ffffff')
            self.curve.setPen(pg.mkPen('#df8e1d', width=2))
