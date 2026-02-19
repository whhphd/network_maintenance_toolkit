"""iPerf3 工具界面，支持客户端/服务端模式切换。"""

from collections import deque

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QRadioButton, QSpinBox, QSplitter,
    QTextEdit, QVBoxLayout, QWidget,
)

from core.base_tool_widget import BaseToolWidget
from tools.iperf3.worker import Iperf3ClientWorker, Iperf3ServerWorker


class Iperf3Widget(BaseToolWidget):
    """iPerf3 工具模块，客户端+服务端。"""

    MAX_POINTS = 200

    def __init__(self, parent=None):
        self._bw_data = deque(maxlen=self.MAX_POINTS)
        self._x_data = deque(maxlen=self.MAX_POINTS)
        super().__init__(title='iPerf3', parent=parent)

    def _create_params_panel(self) -> QWidget:
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.setContentsMargins(0, 0, 0, 0)

        # 模式选择
        mode_row = QHBoxLayout()
        self.radio_client = QRadioButton('客户端模式')
        self.radio_server = QRadioButton('服务端模式')
        self.radio_client.setToolTip('连接远端 iPerf3 服务器进行测速')
        self.radio_server.setToolTip('在本机启动 iPerf3 服务器，等待客户端连接')
        self.radio_client.setChecked(True)
        self.radio_client.toggled.connect(self._on_mode_changed)
        mode_row.addWidget(self.radio_client)
        mode_row.addWidget(self.radio_server)
        mode_row.addStretch()
        outer.addLayout(mode_row)

        # --- 客户端参数 ---
        self.client_panel = QWidget()
        cl = QHBoxLayout(self.client_panel)
        cl.setContentsMargins(0, 0, 0, 0)

        self.input_server = QLineEdit()
        self.input_server.setPlaceholderText('服务器 IP')
        self.input_server.setToolTip('运行 iPerf3 服务端的远程主机地址')
        self.input_server.setMinimumWidth(160)
        self.input_server.returnPressed.connect(self._on_start)
        cl.addWidget(QLabel('服务器:'))
        cl.addWidget(self.input_server)

        cl.addSpacing(12)
        self.input_port_c = QSpinBox()
        self.input_port_c.setRange(1, 65535)
        self.input_port_c.setValue(5201)
        self.input_port_c.setToolTip('iPerf3 服务端监听的端口，默认 5201')
        cl.addWidget(QLabel('端口:'))
        cl.addWidget(self.input_port_c)

        cl.addSpacing(12)
        self.input_duration = QSpinBox()
        self.input_duration.setRange(1, 3600)
        self.input_duration.setValue(10)
        self.input_duration.setSuffix(' 秒')
        self.input_duration.setToolTip('测试持续时间，一般 10 秒即可')
        cl.addWidget(QLabel('时长:'))
        cl.addWidget(self.input_duration)

        cl.addSpacing(12)
        self.input_streams = QSpinBox()
        self.input_streams.setRange(1, 128)
        self.input_streams.setValue(1)
        self.input_streams.setToolTip('同时发起的连接数，测大带宽时可增加到 4-8')
        cl.addWidget(QLabel('并行流:'))
        cl.addWidget(self.input_streams)

        cl.addSpacing(12)
        self.input_protocol = QComboBox()
        self.input_protocol.addItems(['TCP', 'UDP'])
        self.input_protocol.setToolTip('TCP 测吞吐量，UDP 测丢包和抖动')
        cl.addWidget(QLabel('协议:'))
        cl.addWidget(self.input_protocol)

        cl.addSpacing(12)
        self.check_reverse = QCheckBox('反向(下载)')
        self.check_reverse.setToolTip('勾选后测试下载带宽，不勾选测试上传带宽')
        cl.addWidget(self.check_reverse)

        cl.addStretch()
        outer.addWidget(self.client_panel)

        # --- 服务端参数 ---
        self.server_panel = QWidget()
        sl = QHBoxLayout(self.server_panel)
        sl.setContentsMargins(0, 0, 0, 0)

        self.input_port_s = QSpinBox()
        self.input_port_s.setRange(1, 65535)
        self.input_port_s.setValue(5201)
        self.input_port_s.setToolTip('服务端监听的端口号，默认 5201')
        sl.addWidget(QLabel('监听端口:'))
        sl.addWidget(self.input_port_s)

        sl.addSpacing(16)
        self.input_bind = QLineEdit()
        self.input_bind.setPlaceholderText('留空监听所有地址')
        self.input_bind.setToolTip('指定监听的本机 IP，留空则监听所有网卡')
        self.input_bind.setMinimumWidth(140)
        sl.addWidget(QLabel('绑定地址:'))
        sl.addWidget(self.input_bind)

        sl.addStretch()
        self.server_panel.setVisible(False)
        outer.addWidget(self.server_panel)

        return w

    def _on_mode_changed(self, checked: bool):
        is_client = self.radio_client.isChecked()
        self.client_panel.setVisible(is_client)
        self.server_panel.setVisible(not is_client)

    def _create_chart_area(self) -> QWidget:
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # 带宽折线图
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setLabel('left', '带宽', units='Mbps')
        self.plot_widget.setLabel('bottom', '时间 (秒)')
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3)

        pen = pg.mkPen(color='#94e2d5', width=2)
        self.curve = self.plot_widget.plot([], [], pen=pen, name='带宽')

        self.avg_line = pg.InfiniteLine(
            angle=0, pen=pg.mkPen('#a6e3a1', width=1, style=Qt.PenStyle.DashLine))
        self.plot_widget.addItem(self.avg_line)
        splitter.addWidget(self.plot_widget)

        # 日志区
        log_widget = QWidget()
        log_layout = QVBoxLayout(log_widget)
        log_layout.setContentsMargins(4, 0, 0, 0)
        log_layout.addWidget(QLabel('输出日志:'))
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet('font-family: Consolas, monospace; font-size: 12px;')
        log_layout.addWidget(self.log_text)
        splitter.addWidget(log_widget)

        splitter.setSizes([500, 300])
        return splitter

    def _create_result_panel(self) -> QWidget:
        w = QWidget()
        layout = QHBoxLayout(w)
        layout.setContentsMargins(0, 4, 0, 0)

        stats_group = QGroupBox('统计')
        stats_layout = QHBoxLayout(stats_group)

        self.label_mode = QLabel('模式: --')
        self.label_bw_avg = QLabel('平均带宽: --')
        self.label_bw_max = QLabel('峰值带宽: --')
        self.label_transfer = QLabel('传输量: --')
        self.label_bw_avg.setStyleSheet('font-weight: bold; font-size: 14px;')

        stats_layout.addWidget(self.label_mode)
        stats_layout.addSpacing(24)
        stats_layout.addWidget(self.label_bw_avg)
        stats_layout.addSpacing(24)
        stats_layout.addWidget(self.label_bw_max)
        stats_layout.addSpacing(24)
        stats_layout.addWidget(self.label_transfer)
        stats_layout.addStretch()

        layout.addWidget(stats_group)
        return w

    def _create_worker(self):
        if self.radio_client.isChecked():
            server = self.input_server.text().strip()
            if not server:
                self.label_status.setText('请输入服务器地址')
                return None

            self.label_mode.setText('模式: 客户端')
            return Iperf3ClientWorker(
                server=server,
                port=self.input_port_c.value(),
                duration=self.input_duration.value(),
                streams=self.input_streams.value(),
                protocol=self.input_protocol.currentText(),
                reverse=self.check_reverse.isChecked(),
            )
        else:
            self.label_mode.setText('模式: 服务端')
            return Iperf3ServerWorker(
                port=self.input_port_s.value(),
                bind=self.input_bind.text().strip(),
            )

    def _on_start(self):
        super()._on_start()
        if self._worker:
            self._worker.log_message.connect(self._on_log)

    def _on_result(self, data: dict):
        if data.get('type') == 'interval':
            bw = data['bandwidth']
            end_t = data['end']

            self._bw_data.append(bw)
            self._x_data.append(end_t)

            # 更新图表
            self.curve.setData(list(self._x_data), list(self._bw_data))

            # 更新统计
            bw_list = list(self._bw_data)
            avg = sum(bw_list) / len(bw_list)
            peak = max(bw_list)
            self.avg_line.setValue(avg)

            self.label_bw_avg.setText(f'平均带宽: {avg:.2f} Mbps')
            self.label_bw_max.setText(f'峰值带宽: {peak:.2f} Mbps')
            self.label_transfer.setText(f'最新: {data["transfer"]}')

    def _on_log(self, msg: str):
        self.log_text.append(msg)

    def _on_reset(self):
        self._bw_data.clear()
        self._x_data.clear()
        self.curve.setData([], [])
        self.avg_line.setValue(0)
        self.log_text.clear()
        self.label_mode.setText('模式: --')
        self.label_bw_avg.setText('平均带宽: --')
        self.label_bw_max.setText('峰值带宽: --')
        self.label_transfer.setText('传输量: --')

    def on_theme_changed(self, theme_name: str):
        if theme_name == 'dark':
            self.plot_widget.setBackground('#1e1e2e')
            self.curve.setPen(pg.mkPen('#94e2d5', width=2))
        else:
            self.plot_widget.setBackground('#ffffff')
            self.curve.setPen(pg.mkPen('#179299', width=2))
