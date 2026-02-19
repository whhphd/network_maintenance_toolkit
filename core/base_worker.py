"""QThread 工作线程基类，所有网络操作的 Worker 继承此类。"""

from PySide6.QtCore import QThread, Signal


class BaseWorker(QThread):
    """工作线程基类。

    信号:
        result_ready(object): 单条结果数据
        progress(int, int): 进度 (当前, 总数)
        error_occurred(str): 错误信息
        log_message(str): 日志文本
        finished_work(): 任务完成
    """

    result_ready = Signal(object)
    progress = Signal(int, int)
    error_occurred = Signal(str)
    log_message = Signal(str)
    finished_work = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stop_requested = False

    def request_stop(self):
        """请求停止线程。"""
        self._stop_requested = True

    def is_stop_requested(self) -> bool:
        """检查是否已请求停止。"""
        return self._stop_requested

    def run(self):
        """子类必须重写此方法。"""
        raise NotImplementedError

    def start(self, priority=QThread.Priority.InheritPriority):
        """重置停止标志后启动线程。"""
        self._stop_requested = False
        super().start(priority)
