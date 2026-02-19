"""MTR 工作线程，tracert + 逐跳 ping 实现路由追踪。"""

import re
import socket
import time
from concurrent.futures import ThreadPoolExecutor

from core.base_worker import BaseWorker
from utils.platform_utils import run_command


class MtrWorker(BaseWorker):
    """MTR 工作线程：先 tracert 获取路径，再持续对每跳 ping 采集统计。"""

    def __init__(self, target: str, max_hops: int = 30,
                 rounds: int = 10, timeout: int = 1000, parent=None):
        super().__init__(parent)
        self.target = target
        self.max_hops = max_hops
        self.rounds = rounds
        self.timeout = timeout

    def run(self):
        # 阶段1: tracert 获取路径
        self.log_message.emit(f'正在追踪到 {self.target} 的路由...')
        hops = self._tracert()

        if self.is_stop_requested():
            return

        if not hops:
            self.error_occurred.emit('tracert 未获取到任何跳数')
            self.finished_work.emit()
            return

        self.log_message.emit(f'发现 {len(hops)} 跳，开始逐跳 ping 统计...')

        # 初始化统计
        stats = {}
        for hop_num, ip in hops:
            stats[hop_num] = {
                'hop': hop_num,
                'ip': ip,
                'hostname': self._resolve_hostname(ip) if ip != '*' else '*',
                'sent': 0, 'recv': 0, 'lost': 0,
                'min': float('inf'), 'max': 0, 'sum': 0,
                'last': -1,
            }

        # 发送初始路由信息
        self.result_ready.emit({'type': 'hops', 'data': stats})

        # 阶段2: 多轮 ping
        for round_num in range(1, self.rounds + 1):
            if self.is_stop_requested():
                break

            self.progress.emit(round_num, self.rounds)
            pingable = [(h, ip) for h, ip in hops if ip != '*']

            # 并发 ping 所有跳
            with ThreadPoolExecutor(max_workers=min(len(pingable), 10)) as pool:
                futures = {}
                for hop_num, ip in pingable:
                    futures[hop_num] = pool.submit(self._ping_once, ip)

                for hop_num, future in futures.items():
                    if self.is_stop_requested():
                        break
                    latency = future.result()
                    s = stats[hop_num]
                    s['sent'] += 1
                    if latency >= 0:
                        s['recv'] += 1
                        s['min'] = min(s['min'], latency)
                        s['max'] = max(s['max'], latency)
                        s['sum'] += latency
                        s['last'] = latency
                    else:
                        s['lost'] += 1
                        s['last'] = -1

            self.result_ready.emit({'type': 'update', 'round': round_num, 'data': stats})
            time.sleep(0.5)

        self.finished_work.emit()

    def _tracert(self) -> list[tuple[int, str]]:
        """执行 tracert 并解析每跳 IP。"""
        args = ['tracert', '-d', '-h', str(self.max_hops),
                '-w', str(self.timeout), self.target]
        proc = run_command(args)
        hops = []

        for line in proc.stdout:
            if self.is_stop_requested():
                proc.terminate()
                break

            line = line.strip()
            if not line:
                continue

            # 匹配: "  1    <1 ms    <1 ms    <1 ms  192.168.1.1"
            # 或:    "  2     *        *        *     请求超时。"
            match = re.match(r'^\s*(\d+)\s+', line)
            if match:
                hop_num = int(match.group(1))
                ip_match = re.search(r'(\d+\.\d+\.\d+\.\d+)\s*$', line)
                ip = ip_match.group(1) if ip_match else '*'
                hops.append((hop_num, ip))
                self.log_message.emit(f'  跳 {hop_num}: {ip}')

        proc.wait()
        return hops

    def _ping_once(self, ip: str) -> float:
        """Ping 一次，返回延迟(ms)，超时返回 -1。"""
        args = ['ping', '-n', '1', '-w', str(self.timeout), ip]
        proc = run_command(args)
        output = proc.stdout.read()
        proc.wait()

        match = re.search(r'[时间|time][=<](\d+)\s*ms', output, re.IGNORECASE)
        if match:
            return float(match.group(1))
        return -1

    def _resolve_hostname(self, ip: str) -> str:
        """尝试反向解析主机名。"""
        if ip == '*':
            return '*'
        try:
            hostname, _, _ = socket.gethostbyaddr(ip)
            return hostname
        except (socket.herror, socket.gaierror, OSError):
            return ip
