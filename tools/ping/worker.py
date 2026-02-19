"""Ping 工作线程，调用系统 ping 命令并解析结果。"""

import re
import time

from core.base_worker import BaseWorker
from utils.platform_utils import run_command


class PingWorker(BaseWorker):
    """执行持续 ping 的工作线程。"""

    def __init__(self, target: str, packet_size: int = 32,
                 interval: float = 1.0, timeout: int = 1000,
                 max_count: int = 0, parent=None):
        super().__init__(parent)
        self.target = target
        self.packet_size = packet_size
        self.interval = interval  # 秒
        self.timeout = timeout    # 毫秒
        self.max_count = max_count  # 0 = 一直 ping

    def run(self):
        seq = 0
        while not self.is_stop_requested():
            seq += 1
            if self.max_count > 0 and seq > self.max_count:
                break
            try:
                result = self._ping_once(seq)
                self.result_ready.emit(result)
            except Exception as e:
                self.error_occurred.emit(str(e))
                break

            # 等待间隔，期间检查停止标志
            wait_end = time.time() + self.interval
            while time.time() < wait_end:
                if self.is_stop_requested():
                    break
                time.sleep(0.05)

        self.finished_work.emit()

    def _ping_once(self, seq: int) -> dict:
        """执行一次 ping 并返回解析结果。"""
        args = [
            'ping', '-n', '1',
            '-l', str(self.packet_size),
            '-w', str(self.timeout),
            self.target,
        ]

        proc = run_command(args)
        output = proc.stdout.read()
        proc.wait()

        result = {
            'seq': seq,
            'target': self.target,
            'time': -1,       # ms, -1 表示超时
            'ttl': -1,
            'bytes': self.packet_size,
            'success': False,
            'raw': output.strip(),
            'timestamp': time.time(),
        }

        # 解析延迟和 TTL
        # 英文: Reply from x.x.x.x: bytes=32 time=5ms TTL=64
        # 中文: 来自 x.x.x.x 的回复: 字节=32 时间=5ms TTL=64
        time_match = re.search(r'[时间|time][=<](\d+)\s*ms', output, re.IGNORECASE)
        ttl_match = re.search(r'TTL[=](\d+)', output, re.IGNORECASE)

        if time_match:
            result['time'] = float(time_match.group(1))
            result['success'] = True
        if ttl_match:
            result['ttl'] = int(ttl_match.group(1))

        return result
