"""端口扫描工作线程。"""

import socket
from concurrent.futures import ThreadPoolExecutor, as_completed

from core.base_worker import BaseWorker


class PortScanWorker(BaseWorker):
    """TCP 端口扫描工作线程。"""

    def __init__(self, target: str, port_start: int = 1, port_end: int = 1024,
                 timeout: float = 0.5, max_threads: int = 50, parent=None):
        super().__init__(parent)
        self.target = target
        self.port_start = port_start
        self.port_end = port_end
        self.timeout = timeout
        self.max_threads = max_threads

    def run(self):
        total = self.port_end - self.port_start + 1
        scanned = 0

        with ThreadPoolExecutor(max_workers=self.max_threads) as pool:
            futures = {}
            for port in range(self.port_start, self.port_end + 1):
                if self.is_stop_requested():
                    break
                futures[pool.submit(self._scan_port, port)] = port

            for future in as_completed(futures):
                if self.is_stop_requested():
                    break

                scanned += 1
                self.progress.emit(scanned, total)

                result = future.result()
                if result:
                    self.result_ready.emit(result)

        self.finished_work.emit()

    def _scan_port(self, port: int) -> dict | None:
        """扫描单个端口。"""
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)

        try:
            result = sock.connect_ex((self.target, port))
            is_open = result == 0

            service = ''
            if is_open:
                try:
                    service = socket.getservbyport(port, 'tcp')
                except OSError:
                    service = ''

            return {
                'port': port,
                'open': is_open,
                'service': service,
                'target': self.target,
            }
        except Exception:
            return None
        finally:
            sock.close()
