"""iPerf3 工作线程，支持客户端和服务端模式。"""

import re
import time

from core.base_worker import BaseWorker
from core.resource_helper import get_iperf3_path
from utils.platform_utils import run_command


class Iperf3ClientWorker(BaseWorker):
    """iPerf3 客户端工作线程。"""

    def __init__(self, server: str, port: int = 5201, duration: int = 10,
                 streams: int = 1, protocol: str = 'TCP', reverse: bool = False,
                 bandwidth: str = '', parent=None):
        super().__init__(parent)
        self.server = server
        self.port = port
        self.duration = duration
        self.streams = streams
        self.protocol = protocol
        self.reverse = reverse
        self.bandwidth = bandwidth

    def run(self):
        iperf3 = get_iperf3_path()
        args = [iperf3, '-c', self.server, '-p', str(self.port),
                '-t', str(self.duration), '-P', str(self.streams)]

        if self.protocol == 'UDP':
            args.append('-u')
            if self.bandwidth:
                args.extend(['-b', self.bandwidth])

        if self.reverse:
            args.append('-R')

        self.log_message.emit(f'启动 iPerf3 客户端: {" ".join(args)}')

        try:
            proc = run_command(args, encoding='utf-8')
        except FileNotFoundError:
            self.error_occurred.emit('未找到 iperf3.exe，请确认已放置在 resources 目录')
            self.finished_work.emit()
            return

        for line in proc.stdout:
            if self.is_stop_requested():
                proc.terminate()
                break

            line = line.strip()
            if not line:
                continue

            self.log_message.emit(line)
            parsed = self._parse_line(line)
            if parsed:
                self.result_ready.emit(parsed)

        proc.wait()
        self.finished_work.emit()

    def _parse_line(self, line: str) -> dict | None:
        """解析 iperf3 输出行，提取带宽数据。

        典型格式:
        [  5]   0.00-1.00   sec  112 MBytes   940 Mbits/sec    0   ...
        """
        # 匹配间隔行
        match = re.match(
            r'\[\s*\d+\]\s+'
            r'(\d+\.?\d*)-(\d+\.?\d*)\s+sec\s+'
            r'([\d.]+)\s+(\w+)\s+'
            r'([\d.]+)\s+(\w+/sec)',
            line
        )
        if match:
            start_t = float(match.group(1))
            end_t = float(match.group(2))
            transfer = float(match.group(3))
            transfer_unit = match.group(4)
            bandwidth = float(match.group(5))
            bw_unit = match.group(6)

            # 转换为 Mbps
            bw_mbps = bandwidth
            if 'Gbits' in bw_unit:
                bw_mbps = bandwidth * 1000
            elif 'Kbits' in bw_unit:
                bw_mbps = bandwidth / 1000
            elif 'bits' in bw_unit and 'M' not in bw_unit and 'G' not in bw_unit and 'K' not in bw_unit:
                bw_mbps = bandwidth / 1_000_000

            return {
                'type': 'interval',
                'start': start_t,
                'end': end_t,
                'transfer': f'{transfer} {transfer_unit}',
                'bandwidth': bw_mbps,
                'bandwidth_raw': f'{bandwidth} {bw_unit}',
            }

        return None


class Iperf3ServerWorker(BaseWorker):
    """iPerf3 服务端工作线程。"""

    def __init__(self, port: int = 5201, bind: str = '', parent=None):
        super().__init__(parent)
        self.port = port
        self.bind = bind
        self._proc = None

    def run(self):
        iperf3 = get_iperf3_path()
        args = [iperf3, '-s', '-p', str(self.port)]

        if self.bind:
            args.extend(['-B', self.bind])

        self.log_message.emit(f'启动 iPerf3 服务端: {" ".join(args)}')

        try:
            self._proc = run_command(args, encoding='utf-8')
        except FileNotFoundError:
            self.error_occurred.emit('未找到 iperf3.exe，请确认已放置在 resources 目录')
            self.finished_work.emit()
            return

        for line in self._proc.stdout:
            if self.is_stop_requested():
                break
            line = line.strip()
            if line:
                self.log_message.emit(line)

        self._proc.terminate()
        self._proc.wait()
        self.finished_work.emit()

    def request_stop(self):
        super().request_stop()
        if self._proc:
            try:
                self._proc.terminate()
            except Exception:
                pass
