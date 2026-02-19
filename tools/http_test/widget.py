"""HTTP(S) 连通测试界面，响应时间折线图 + 详情面板。"""

from collections import deque

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QProgressBar, QSpinBox, QSplitter,
    QTableWidget, QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget,
)

from core.base_tool_widget import BaseToolWidget
from tools.http_test.worker import HttpTestWorker


class HttpTestWidget(BaseToolWidget):
    """HTTP(S) 连通测试模块。"""

    MAX_POINTS = 100

    def __init__(self, parent=None):
        self._times = deque(maxlen=self.MAX_POINTS)
        self._x_data = deque(maxlen=self.MAX_POINTS)
        super().__init__(title='HTTP 测试', parent=parent)

    def _create_params_panel(self) -> QWidget:
        w = QWidget()
        layout = QFormLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)

        row = QHBoxLayout()

        self.input_url = QLineEdit()
        self.input_url.setPlaceholderText('https://example.com')
        self.input_url.setToolTip('输入完整的网址，支持 http:// 和 https://')
        self.input_url.setMinimumWidth(280)
        self.input_url.returnPressed.connect(self._on_start)
        row.addWidget(QLabel('URL:'))
        row.addWidget(self.input_url)

        row.addSpacing(16)
        self.input_method = QComboBox()
        self.input_method.addItems(['GET', 'HEAD', 'POST', 'PUT', 'DELETE'])
        self.input_method.setToolTip('GET=获取页面  HEAD=只获取头部(更快)  POST=提交数据')
        row.addWidget(QLabel('方法:'))
        row.addWidget(self.input_method)

        row.addSpacing(16)
        self.input_rounds = QSpinBox()
        self.input_rounds.setRange(1, 100)
        self.input_rounds.setValue(5)
        self.input_rounds.setToolTip('连续请求的总次数')
        row.addWidget(QLabel('次数:'))
        row.addWidget(self.input_rounds)

        row.addSpacing(16)
        self.input_interval = QComboBox()
        self.input_interval.addItems(['0.5', '1', '2', '5'])
        self.input_interval.setCurrentText('1')
        self.input_interval.setEditable(True)
        self.input_interval.setToolTip('两次请求之间的等待时间')
        row.addWidget(QLabel('间隔(秒):'))
        row.addWidget(self.input_interval)

        row.addSpacing(16)
        self.input_timeout = QSpinBox()
        self.input_timeout.setRange(1, 60)
        self.input_timeout.setValue(10)
        self.input_timeout.setSuffix(' 秒')
        self.input_timeout.setToolTip('等待服务器响应的最长时间')
        row.addWidget(QLabel('超时:'))
        row.addWidget(self.input_timeout)

        row.addStretch()
        layout.addRow(row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFixedHeight(18)
        layout.addRow(self.progress_bar)

        return w

    def _create_chart_area(self) -> QWidget:
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # 左侧：响应时间折线图
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setLabel('left', '响应时间', units='ms')
        self.plot_widget.setLabel('bottom', '序号')
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3)

        pen = pg.mkPen(color='#fab387', width=2)
        self.curve = self.plot_widget.plot([], [], pen=pen, name='响应时间')

        self.fail_scatter = pg.ScatterPlotItem(
            size=8, brush=pg.mkBrush('#f38ba8'), pen=pg.mkPen(None))
        self.plot_widget.addItem(self.fail_scatter)
        splitter.addWidget(self.plot_widget)

        # 右侧：详情面板
        detail_widget = QWidget()
        detail_layout = QVBoxLayout(detail_widget)
        detail_layout.setContentsMargins(4, 0, 0, 0)

        self.detail_text = QTextEdit()
        self.detail_text.setReadOnly(True)
        self.detail_text.setStyleSheet('font-family: Consolas, monospace; font-size: 12px;')
        detail_layout.addWidget(self.detail_text)
        splitter.addWidget(detail_widget)

        splitter.setSizes([500, 300])
        return splitter

    def _create_result_panel(self) -> QWidget:
        w = QWidget()
        layout = QHBoxLayout(w)
        layout.setContentsMargins(0, 4, 0, 0)

        stats_group = QGroupBox('统计')
        stats_layout = QHBoxLayout(stats_group)

        self.label_total = QLabel('请求: --')
        self.label_success = QLabel('成功: --')
        self.label_fail = QLabel('失败: --')
        self.label_avg = QLabel('平均: --')
        self.label_success.setStyleSheet('font-weight: bold; color: #a6e3a1;')
        self.label_fail.setStyleSheet('font-weight: bold; color: #f38ba8;')

        stats_layout.addWidget(self.label_total)
        stats_layout.addSpacing(24)
        stats_layout.addWidget(self.label_success)
        stats_layout.addSpacing(24)
        stats_layout.addWidget(self.label_fail)
        stats_layout.addSpacing(24)
        stats_layout.addWidget(self.label_avg)
        stats_layout.addStretch()

        layout.addWidget(stats_group)
        return w

    def _create_worker(self):
        url = self.input_url.text().strip()
        if not url:
            self.label_status.setText('请输入 URL')
            return None
        if not url.startswith(('http://', 'https://')):
            url = 'http://' + url
            self.input_url.setText(url)

        try:
            interval = float(self.input_interval.currentText())
        except ValueError:
            interval = 1.0

        rounds = self.input_rounds.value()
        self.progress_bar.setVisible(True)
        self.progress_bar.setMaximum(rounds)
        self.progress_bar.setValue(0)

        return HttpTestWorker(
            url=url,
            method=self.input_method.currentText(),
            timeout=self.input_timeout.value(),
            rounds=rounds,
            interval=interval,
        )

    def _on_start(self):
        super()._on_start()
        if self._worker:
            self._worker.progress.connect(self._on_progress)

    def _on_result(self, data: dict):
        seq = data['seq']

        if data['success']:
            self._times.append(data['time'])
            self._x_data.append(seq)
        else:
            self._times.append(0)
            self._x_data.append(seq)

        self._update_chart()
        self._update_detail(data)
        self._update_stats()

    def _update_chart(self):
        x = list(self._x_data)
        y = list(self._times)

        valid_x = [xi for xi, yi in zip(x, y) if yi > 0]
        valid_y = [yi for yi in y if yi > 0]
        self.curve.setData(valid_x, valid_y)

        fail_x = [xi for xi, yi in zip(x, y) if yi == 0]
        if fail_x:
            self.fail_scatter.setData(fail_x, [0] * len(fail_x))
        else:
            self.fail_scatter.setData([], [])

    def _update_detail(self, data: dict):
        lines = []
        lines.append(f'--- 请求 #{data["seq"]} ---')
        lines.append(f'{data["method"]} {data["url"]}')

        if data['success']:
            lines.append(f'状态码: {data["status_code"]}')
            lines.append(f'响应时间: {data["time"]:.2f} ms')
            lines.append(f'内容大小: {data["content_length"]} bytes')

            if data.get('ssl_info'):
                ssl = data['ssl_info']
                lines.append(f'\nSSL 证书:')
                subj = ssl.get('subject', {})
                lines.append(f'  主体: {subj.get("commonName", "N/A")}')
                issuer = ssl.get('issuer', {})
                lines.append(f'  颁发者: {issuer.get("organizationName", "N/A")}')
                lines.append(f'  有效期: {ssl.get("notBefore", "")} ~ {ssl.get("notAfter", "")}')
        else:
            lines.append(f'错误: {data["error"]}')

        lines.append('')
        self.detail_text.append('\n'.join(lines))

    def _update_stats(self):
        times = list(self._times)
        total = len(times)
        success = sum(1 for t in times if t > 0)
        fail = total - success
        avg = sum(t for t in times if t > 0) / success if success > 0 else 0

        self.label_total.setText(f'请求: {total}')
        self.label_success.setText(f'成功: {success}')
        self.label_fail.setText(f'失败: {fail}')
        self.label_avg.setText(f'平均: {avg:.2f} ms')

    def _on_progress(self, current, total):
        self.progress_bar.setValue(current)

    def _on_reset(self):
        self._times.clear()
        self._x_data.clear()
        self.curve.setData([], [])
        self.fail_scatter.setData([], [])
        self.detail_text.clear()
        self.label_total.setText('请求: --')
        self.label_success.setText('成功: --')
        self.label_fail.setText('失败: --')
        self.label_avg.setText('平均: --')
        self.progress_bar.setValue(0)

    def _on_worker_finished(self):
        super()._on_worker_finished()
        self.progress_bar.setVisible(False)

    def on_theme_changed(self, theme_name: str):
        if theme_name == 'dark':
            self.plot_widget.setBackground('#1e1e2e')
            self.curve.setPen(pg.mkPen('#fab387', width=2))
        else:
            self.plot_widget.setBackground('#ffffff')
            self.curve.setPen(pg.mkPen('#fe640b', width=2))
