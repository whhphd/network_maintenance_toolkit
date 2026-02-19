"""批量 Ping 工具界面，状态指示灯表格。"""

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView,
    QLabel, QSpinBox, QTableWidget, QTableWidgetItem,
    QTextEdit, QVBoxLayout, QWidget,
)

from core.base_tool_widget import BaseToolWidget
from tools.batch_ping.worker import BatchPingWorker


class BatchPingWidget(BaseToolWidget):
    """批量 Ping 工具模块。"""

    def __init__(self, parent=None):
        self._target_stats = {}  # {target: {sent, recv, lost, min, max, sum}}
        super().__init__(title='批量 Ping', parent=parent)

    def _create_params_panel(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)

        row = QHBoxLayout()

        row.addWidget(QLabel('间隔(秒):'))
        self.input_interval = QComboBox()
        self.input_interval.addItems(['1', '2', '5', '10'])
        self.input_interval.setCurrentText('2')
        self.input_interval.setEditable(True)
        self.input_interval.setToolTip('每轮 Ping 之间的等待时间')
        row.addWidget(self.input_interval)

        row.addSpacing(16)
        self.input_timeout = QSpinBox()
        self.input_timeout.setRange(100, 10000)
        self.input_timeout.setValue(1000)
        self.input_timeout.setSuffix(' ms')
        self.input_timeout.setToolTip('等待回复的最长时间，局域网建议 1000ms，外网建议 3000-5000ms')
        row.addWidget(QLabel('超时:'))
        row.addWidget(self.input_timeout)

        row.addStretch()
        layout.addLayout(row)

        # 目标输入区
        layout.addWidget(QLabel('目标列表（每行一个 IP 或域名）:'))
        self.input_targets = QTextEdit()
        self.input_targets.setPlaceholderText(
            '每行一个 IP 或域名，例如：\n'
            '8.8.8.8\n'
            '114.114.114.114\n'
            'www.baidu.com\n'
            '192.168.1.1')
        self.input_targets.setToolTip('每行输入一个目标，支持 IP 地址和域名，可同时监控多个目标的在线状态')
        self.input_targets.setMaximumHeight(80)
        self.input_targets.setStyleSheet('font-family: Consolas, monospace;')
        layout.addWidget(self.input_targets)

        return w

    def _create_chart_area(self) -> QWidget:
        # 状态表格
        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            '状态', '目标', '最新延迟', '丢包率',
            '已发送', '已接收', '最小', '平均',
        ])
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        header = self.table.horizontalHeader()
        header.setStretchLastSection(True)
        for i in range(8):
            header.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        return self.table

    def _create_result_panel(self) -> QWidget:
        w = QWidget()
        layout = QHBoxLayout(w)
        layout.setContentsMargins(0, 4, 0, 0)

        stats_group = QGroupBox('汇总')
        stats_layout = QHBoxLayout(stats_group)

        self.label_total = QLabel('目标数: --')
        self.label_online = QLabel('在线: --')
        self.label_offline = QLabel('离线: --')
        self.label_round = QLabel('轮次: --')
        self.label_online.setStyleSheet('font-weight: bold; color: #a6e3a1;')
        self.label_offline.setStyleSheet('font-weight: bold; color: #f38ba8;')

        stats_layout.addWidget(self.label_total)
        stats_layout.addSpacing(24)
        stats_layout.addWidget(self.label_online)
        stats_layout.addSpacing(24)
        stats_layout.addWidget(self.label_offline)
        stats_layout.addSpacing(24)
        stats_layout.addWidget(self.label_round)
        stats_layout.addStretch()

        layout.addWidget(stats_group)
        return w

    def _create_worker(self):
        text = self.input_targets.toPlainText().strip()
        if not text:
            self.label_status.setText('请输入目标地址')
            return None

        targets = [line.strip() for line in text.splitlines() if line.strip()]
        if not targets:
            self.label_status.setText('请输入目标地址')
            return None

        # 初始化表格
        self._target_stats = {}
        self.table.setRowCount(len(targets))
        for row, target in enumerate(targets):
            self._target_stats[target] = {
                'sent': 0, 'recv': 0, 'lost': 0,
                'min': float('inf'), 'max': 0, 'sum': 0,
            }
            # 状态灯
            status_item = QTableWidgetItem('●')
            status_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            status_item.setForeground(pg.mkColor('#a6adc8'))
            self.table.setItem(row, 0, status_item)
            self.table.setItem(row, 1, QTableWidgetItem(target))
            for col in range(2, 8):
                self.table.setItem(row, col, QTableWidgetItem('--'))

        try:
            interval = float(self.input_interval.currentText())
        except ValueError:
            interval = 2.0

        return BatchPingWorker(
            targets=targets,
            interval=interval,
            timeout=self.input_timeout.value(),
        )

    def _on_result(self, data: dict):
        results = data['results']
        round_num = data['round']
        online = 0
        offline = 0

        for row in range(self.table.rowCount()):
            target_item = self.table.item(row, 1)
            if not target_item:
                continue
            target = target_item.text()
            r = results.get(target)
            if not r:
                continue

            stats = self._target_stats[target]
            stats['sent'] += 1

            status_item = self.table.item(row, 0)

            if r['success']:
                stats['recv'] += 1
                latency = r['time']
                stats['min'] = min(stats['min'], latency)
                stats['max'] = max(stats['max'], latency)
                stats['sum'] += latency

                status_item.setForeground(pg.mkColor('#a6e3a1'))
                self.table.item(row, 2).setText(f'{latency:.0f} ms')
                online += 1
            else:
                stats['lost'] += 1
                status_item.setForeground(pg.mkColor('#f38ba8'))
                self.table.item(row, 2).setText('超时')
                offline += 1

            sent = stats['sent']
            recv = stats['recv']
            loss_rate = (stats['lost'] / sent * 100) if sent > 0 else 0
            avg = (stats['sum'] / recv) if recv > 0 else 0

            self.table.item(row, 3).setText(f'{loss_rate:.1f}%')
            self.table.item(row, 4).setText(str(sent))
            self.table.item(row, 5).setText(str(recv))
            if recv > 0:
                self.table.item(row, 6).setText(f'{stats["min"]:.0f} ms')
                self.table.item(row, 7).setText(f'{avg:.1f} ms')

        self.label_total.setText(f'目标数: {self.table.rowCount()}')
        self.label_online.setText(f'在线: {online}')
        self.label_offline.setText(f'离线: {offline}')
        self.label_round.setText(f'轮次: {round_num}')

    def _on_reset(self):
        self._target_stats = {}
        self.table.setRowCount(0)
        self.label_total.setText('目标数: --')
        self.label_online.setText('在线: --')
        self.label_offline.setText('离线: --')
        self.label_round.setText('轮次: --')

    def on_theme_changed(self, theme_name: str):
        pass  # 表格颜色由 QSS 控制
