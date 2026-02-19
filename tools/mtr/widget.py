"""MTR 工具界面，表格 + 每跳延迟柱状图。"""

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QProgressBar, QSpinBox, QSplitter,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from core.base_tool_widget import BaseToolWidget
from tools.mtr.worker import MtrWorker


class MtrWidget(BaseToolWidget):
    """MTR 工具模块。"""

    COLUMNS = ['跳数', 'IP 地址', '主机名', '丢包率', '已发送',
               '已接收', '最小', '平均', '最大', '最新']

    def __init__(self, parent=None):
        self._hops_data = {}
        super().__init__(title='MTR', parent=parent)

    def _create_params_panel(self) -> QWidget:
        w = QWidget()
        layout = QFormLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)

        row = QHBoxLayout()

        self.input_target = QLineEdit()
        self.input_target.setPlaceholderText('IP 地址或域名')
        self.input_target.setToolTip('输入要追踪路由的目标地址')
        self.input_target.setMinimumWidth(200)
        self.input_target.returnPressed.connect(self._on_start)
        row.addWidget(QLabel('目标地址:'))
        row.addWidget(self.input_target)

        row.addSpacing(16)
        self.input_hops = QSpinBox()
        self.input_hops.setRange(1, 64)
        self.input_hops.setValue(30)
        self.input_hops.setToolTip('数据包经过的最大路由器数量，一般 30 够用')
        row.addWidget(QLabel('最大跳数:'))
        row.addWidget(self.input_hops)

        row.addSpacing(16)
        self.input_rounds = QSpinBox()
        self.input_rounds.setRange(1, 100)
        self.input_rounds.setValue(10)
        self.input_rounds.setToolTip('重复探测次数，越多统计越准确')
        row.addWidget(QLabel('测试轮数:'))
        row.addWidget(self.input_rounds)

        row.addSpacing(16)
        self.input_timeout = QSpinBox()
        self.input_timeout.setRange(100, 10000)
        self.input_timeout.setValue(1000)
        self.input_timeout.setSuffix(' ms')
        self.input_timeout.setToolTip('等待每跳回复的最长时间')
        row.addWidget(QLabel('超时:'))
        row.addWidget(self.input_timeout)

        row.addStretch()
        layout.addRow(row)

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFixedHeight(18)
        layout.addRow(self.progress_bar)

        return w

    def _create_chart_area(self) -> QWidget:
        splitter = QSplitter(Qt.Orientation.Vertical)

        # 表格
        self.table = QTableWidget()
        self.table.setColumnCount(len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        header = self.table.horizontalHeader()
        header.setStretchLastSection(True)
        for i in range(len(self.COLUMNS)):
            header.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        splitter.addWidget(self.table)

        # 柱状图
        self.bar_widget = pg.PlotWidget()
        self.bar_widget.setLabel('left', '延迟', units='ms')
        self.bar_widget.setLabel('bottom', '跳数')
        self.bar_widget.showGrid(x=False, y=True, alpha=0.3)
        self.bar_item = pg.BarGraphItem(x=[], height=[], width=0.6,
                                        brush=pg.mkBrush('#89b4fa'))
        self.bar_widget.addItem(self.bar_item)
        splitter.addWidget(self.bar_widget)

        splitter.setSizes([300, 200])
        return splitter

    def _create_result_panel(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 4, 0, 0)
        self.log_label = QLabel('')
        self.log_label.setWordWrap(True)
        self.log_label.setStyleSheet('font-family: Consolas, monospace; font-size: 12px;')
        self.log_label.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.log_label.setMaximumHeight(60)
        layout.addWidget(self.log_label)
        return w

    def _create_worker(self):
        target = self.input_target.text().strip()
        if not target:
            self.label_status.setText('请输入目标地址')
            return None

        self.progress_bar.setVisible(True)
        self.progress_bar.setMaximum(self.input_rounds.value())
        self.progress_bar.setValue(0)

        return MtrWorker(
            target=target,
            max_hops=self.input_hops.value(),
            rounds=self.input_rounds.value(),
            timeout=self.input_timeout.value(),
        )

    def _on_result(self, data: dict):
        if data['type'] == 'hops':
            self._hops_data = data['data']
            self._init_table()
        elif data['type'] == 'update':
            self._hops_data = data['data']
            self._update_table()
            self._update_chart()

    def _on_log(self, msg: str):
        current = self.log_label.text()
        lines = current.split('\n') if current else []
        lines.append(msg)
        if len(lines) > 4:
            lines = lines[-4:]
        self.log_label.setText('\n'.join(lines))

    def _init_table(self):
        hops = sorted(self._hops_data.values(), key=lambda h: h['hop'])
        self.table.setRowCount(len(hops))
        for row, hop in enumerate(hops):
            self.table.setItem(row, 0, QTableWidgetItem(str(hop['hop'])))
            self.table.setItem(row, 1, QTableWidgetItem(hop['ip']))
            self.table.setItem(row, 2, QTableWidgetItem(hop['hostname']))
            for col in range(3, 10):
                self.table.setItem(row, col, QTableWidgetItem('--'))

    def _update_table(self):
        hops = sorted(self._hops_data.values(), key=lambda h: h['hop'])
        for row, hop in enumerate(hops):
            if row >= self.table.rowCount():
                break

            sent = hop['sent']
            recv = hop['recv']
            lost = hop['lost']
            loss_rate = (lost / sent * 100) if sent > 0 else 0
            avg = (hop['sum'] / recv) if recv > 0 else 0

            self.table.item(row, 3).setText(f'{loss_rate:.1f}%')
            self.table.item(row, 4).setText(str(sent))
            self.table.item(row, 5).setText(str(recv))

            if recv > 0:
                self.table.item(row, 6).setText(f'{hop["min"]:.1f}')
                self.table.item(row, 7).setText(f'{avg:.1f}')
                self.table.item(row, 8).setText(f'{hop["max"]:.1f}')
            if hop['last'] >= 0:
                self.table.item(row, 9).setText(f'{hop["last"]:.1f}')
            else:
                self.table.item(row, 9).setText('*')

            # 丢包率高的行标红
            if loss_rate > 10:
                for col in range(self.table.columnCount()):
                    item = self.table.item(row, col)
                    if item:
                        item.setForeground(pg.mkColor('#f38ba8'))

    def _update_chart(self):
        hops = sorted(self._hops_data.values(), key=lambda h: h['hop'])
        x = []
        heights = []
        for hop in hops:
            recv = hop['recv']
            if recv > 0:
                avg = hop['sum'] / recv
                x.append(hop['hop'])
                heights.append(avg)

        if x:
            self.bar_item.setOpts(x=x, height=heights, width=0.6)

    def _on_start(self):
        # 连接 progress 信号
        super()._on_start()
        if self._worker:
            self._worker.progress.connect(self._on_progress)

    def _on_progress(self, current, total):
        self.progress_bar.setValue(current)
        self.label_status.setText(f'第 {current}/{total} 轮')

    def _on_reset(self):
        self._hops_data = {}
        self.table.setRowCount(0)
        self.bar_item.setOpts(x=[], height=[], width=0.6)
        self.log_label.setText('')
        self.progress_bar.setValue(0)

    def _on_worker_finished(self):
        super()._on_worker_finished()
        self.progress_bar.setVisible(False)

    def on_theme_changed(self, theme_name: str):
        if theme_name == 'dark':
            self.bar_widget.setBackground('#1e1e2e')
            self.bar_item.setOpts(brush=pg.mkBrush('#89b4fa'))
        else:
            self.bar_widget.setBackground('#ffffff')
            self.bar_item.setOpts(brush=pg.mkBrush('#1e66f5'))
