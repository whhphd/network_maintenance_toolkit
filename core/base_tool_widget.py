"""工具模块 Widget 基类，提供统一的 UI 骨架。"""

import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QGroupBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from core.base_worker import BaseWorker


class BaseToolWidget(QWidget):
    """所有工具模块的基类。

    子类需要重写:
        _create_params_panel() -> QWidget: 参数面板
        _create_chart_area() -> QWidget: 图表区域
        _create_result_panel() -> QWidget: 结果/统计面板
        _create_worker() -> BaseWorker: 创建工作线程
        _get_params() -> dict: 收集当前参数
        _on_result(data): 处理单条结果
        _on_reset(): 重置 UI 状态
    """

    def __init__(self, title: str = '', parent=None):
        super().__init__(parent)
        self._title = title
        self._worker: BaseWorker | None = None
        self._is_running = False
        self._start_time = 0.0

        # 运行计时器
        self._elapsed_timer = QTimer(self)
        self._elapsed_timer.setInterval(1000)
        self._elapsed_timer.timeout.connect(self._update_elapsed)

        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(8)

        # 参数面板
        params_group = QGroupBox('参数设置')
        params_layout = QVBoxLayout(params_group)
        params_layout.setContentsMargins(8, 12, 8, 8)

        params_content = self._create_params_panel()
        if params_content:
            params_layout.addWidget(params_content)

        # 按钮行
        btn_row = QHBoxLayout()
        self.btn_start = QPushButton('▶ 开始')
        self.btn_stop = QPushButton('■ 停止')
        self.btn_start.setFixedWidth(100)
        self.btn_stop.setFixedWidth(100)
        self.btn_stop.setEnabled(False)
        self.btn_start.setObjectName('btnStart')
        self.btn_stop.setObjectName('btnStop')

        self.btn_start.clicked.connect(self._on_start)
        self.btn_stop.clicked.connect(self._on_stop)

        btn_row.addWidget(self.btn_start)
        btn_row.addWidget(self.btn_stop)
        btn_row.addStretch()

        # 状态标签
        self.label_status = QLabel('')
        self.label_status.setObjectName('labelStatus')
        btn_row.addWidget(self.label_status)

        # 运行时间标签
        self.label_elapsed = QLabel('')
        self.label_elapsed.setStyleSheet('color: #6c7086; font-size: 12px;')
        btn_row.addWidget(self.label_elapsed)

        params_layout.addLayout(btn_row)
        layout.addWidget(params_group)

        # 图表区域
        chart = self._create_chart_area()
        if chart:
            layout.addWidget(chart, stretch=2)

        # 结果/统计面板
        result = self._create_result_panel()
        if result:
            layout.addWidget(result, stretch=1)

    # --- 子类重写 ---

    def _create_params_panel(self) -> QWidget | None:
        return None

    def _create_chart_area(self) -> QWidget | None:
        return None

    def _create_result_panel(self) -> QWidget | None:
        return None

    def _create_worker(self) -> BaseWorker | None:
        raise NotImplementedError

    def _get_params(self) -> dict:
        return {}

    def _on_result(self, data):
        pass

    def _on_reset(self):
        pass

    def _on_error(self, msg: str):
        self.label_status.setText(f'错误: {msg}')

    def _on_log(self, msg: str):
        pass

    # --- 启停逻辑 ---

    def _on_start(self):
        if self._is_running:
            return

        self._on_reset()
        self._worker = self._create_worker()
        if not self._worker:
            return

        self._worker.result_ready.connect(self._on_result)
        self._worker.error_occurred.connect(self._on_error)
        self._worker.log_message.connect(self._on_log)
        self._worker.finished.connect(self._on_worker_finished)

        self._is_running = True
        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.label_status.setText('运行中...')

        self._start_time = time.time()
        self.label_elapsed.setText('00:00')
        self._elapsed_timer.start()

        self._worker.start()

    def _on_stop(self):
        if self._worker and self._is_running:
            self._worker.request_stop()
            self.label_status.setText('正在停止...')

    def _on_worker_finished(self):
        self._is_running = False
        self._elapsed_timer.stop()
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        if self.label_status.text() == '正在停止...':
            self.label_status.setText('已停止')
        elif self.label_status.text() == '运行中...':
            self.label_status.setText('已完成')
        self._worker = None

    def _update_elapsed(self):
        elapsed = int(time.time() - self._start_time)
        minutes, seconds = divmod(elapsed, 60)
        if minutes >= 60:
            hours, minutes = divmod(minutes, 60)
            self.label_elapsed.setText(f'{hours:d}:{minutes:02d}:{seconds:02d}')
        else:
            self.label_elapsed.setText(f'{minutes:02d}:{seconds:02d}')
