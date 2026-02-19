"""网段扫描工作线程，并发 ping + ARP 获取 MAC + 主机名解析。"""

import ipaddress
import re
import socket
from concurrent.futures import ThreadPoolExecutor, as_completed

from core.base_worker import BaseWorker
from utils.oui_lookup import lookup_vendor
from utils.platform_utils import run_command


class NetScanWorker(BaseWorker):
    """网段扫描工作线程。"""

    def __init__(self, subnet: str, timeout: int = 1000,
                 max_threads: int = 50, parent=None):
        super().__init__(parent)
        self.subnet = subnet
        self.timeout = timeout
        self.max_threads = max_threads

    def run(self):
        # 解析子网
        try:
            network = ipaddress.IPv4Network(self.subnet, strict=False)
        except ValueError as e:
            self.error_occurred.emit(f'子网格式错误: {e}')
            self.finished_work.emit()
            return

        hosts = [str(ip) for ip in network.hosts()]
        if not hosts:
            self.error_occurred.emit('子网中没有可用主机地址')
            self.finished_work.emit()
            return

        total = len(hosts)
        self.log_message.emit(f'开始扫描 {self.subnet}，共 {total} 个地址...')

        # 阶段1: 并发 ping
        ping_results = {}  # ip -> latency (-1 表示离线)
        scanned = 0

        with ThreadPoolExecutor(max_workers=min(total, self.max_threads)) as pool:
            futures = {pool.submit(self._ping_host, ip): ip for ip in hosts}
            for future in as_completed(futures):
                if self.is_stop_requested():
                    pool.shutdown(wait=False, cancel_futures=True)
                    break
                ip = futures[future]
                scanned += 1
                self.progress.emit(scanned, total)
                try:
                    ping_results[ip] = future.result()
                except Exception:
                    ping_results[ip] = -1

        if self.is_stop_requested():
            self.finished_work.emit()
            return

        # 阶段2: 获取 ARP 表
        self.log_message.emit('正在读取 ARP 表...')
        arp_map = self._get_arp_table()

        # 阶段3: 逐条发送结果
        online = 0
        for ip in hosts:
            if self.is_stop_requested():
                break
            latency = ping_results.get(ip, -1)
            alive = latency >= 0
            mac = arp_map.get(ip, '')
            vendor = lookup_vendor(mac) if mac else ''
            hostname = ''
            if alive:
                online += 1
                hostname = self._resolve_hostname(ip)

            self.result_ready.emit({
                'ip': ip,
                'alive': alive,
                'latency': latency,
                'mac': mac,
                'vendor': vendor,
                'hostname': hostname,
            })

        self.log_message.emit(f'扫描完成: {total} 个地址，{online} 个在线')
        self.finished_work.emit()

    def _ping_host(self, ip: str) -> float:
        """Ping 单个主机，返回延迟(ms)，失败返回 -1。"""
        args = ['ping', '-n', '1', '-w', str(self.timeout), ip]
        proc = run_command(args)
        output = proc.stdout.read()
        proc.wait()

        match = re.search(r'[时间|time][=<](\d+)\s*ms', output, re.IGNORECASE)
        if match:
            return float(match.group(1))
        return -1

    @staticmethod
    def _get_arp_table() -> dict[str, str]:
        """执行 arp -a 解析 IP→MAC 映射。"""
        arp_map = {}
        proc = run_command(['arp', '-a'])
        output = proc.stdout.read()
        proc.wait()

        for line in output.splitlines():
            # 匹配: 192.168.1.1   00-50-56-c0-00-08   动态
            match = re.search(
                r'(\d+\.\d+\.\d+\.\d+)\s+([\da-fA-F]{2}[:-][\da-fA-F]{2}[:-][\da-fA-F]{2}[:-]'
                r'[\da-fA-F]{2}[:-][\da-fA-F]{2}[:-][\da-fA-F]{2})',
                line)
            if match:
                ip = match.group(1)
                mac = match.group(2).upper().replace('-', ':')
                # 跳过广播地址
                if mac != 'FF:FF:FF:FF:FF:FF':
                    arp_map[ip] = mac
        return arp_map

    @staticmethod
    def _resolve_hostname(ip: str) -> str:
        """反向解析主机名，失败返回空字符串。"""
        try:
            hostname, _, _ = socket.gethostbyaddr(ip)
            return hostname
        except (socket.herror, socket.gaierror, OSError):
            return ''
