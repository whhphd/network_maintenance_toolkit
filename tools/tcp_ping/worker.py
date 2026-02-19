"""TCPPing 工作线程，通过 TCP 连接测试端口连通性和延迟。"""

import socket
import time

from core.base_worker import BaseWorker


class TcpPingWorker(BaseWorker):
    """执行持续 TCP Ping 的工作线程。"""

    def __init__(self, target: str, port: int = 80,
                 interval: float = 1.0, timeout: float = 2.0, parent=None):
        super().__init__(parent)
        self.target = target
        self.port = port
        self.interval = interval  # 秒
        self.timeout = timeout    # 秒

    def run(self):
        seq = 0
        while not self.is_stop_requested():
            seq += 1
            result = self._tcp_ping_once(seq)
            self.result_ready.emit(result)

            # 等待间隔
            wait_end = time.time() + self.interval
            while time.time() < wait_end:
                if self.is_stop_requested():
                    break
                time.sleep(0.05)

        self.finished_work.emit()

    def _tcp_ping_once(self, seq: int) -> dict:
        """执行一次 TCP 连接测试。"""
        result = {
            'seq': seq,
            'target': self.target,
            'port': self.port,
            'time': -1,
            'success': False,
            'error': '',
            'timestamp': time.time(),
        }

        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)

        try:
            start = time.perf_counter()
            sock.connect((self.target, self.port))
            elapsed = (time.perf_counter() - start) * 1000  # ms

            result['time'] = elapsed
            result['success'] = True
        except socket.timeout:
            result['error'] = '连接超时'
        except ConnectionRefusedError:
            result['error'] = '连接被拒绝'
        except OSError as e:
            result['error'] = str(e)
        finally:
            sock.close()

        return result
