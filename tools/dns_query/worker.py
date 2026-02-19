"""DNS 查询工作线程。"""

import time

import dns.resolver

from core.base_worker import BaseWorker


class DnsQueryWorker(BaseWorker):
    """执行 DNS 查询的工作线程。"""

    def __init__(self, domain: str, record_type: str = 'A',
                 dns_server: str = '', timeout: float = 5.0, parent=None):
        super().__init__(parent)
        self.domain = domain
        self.record_type = record_type
        self.dns_server = dns_server.strip()
        self.timeout = timeout

    def run(self):
        try:
            resolver = dns.resolver.Resolver()
            resolver.lifetime = self.timeout

            if self.dns_server:
                resolver.nameservers = [self.dns_server]

            start = time.perf_counter()
            answers = resolver.resolve(self.domain, self.record_type)
            elapsed = (time.perf_counter() - start) * 1000

            records = []
            for rdata in answers:
                records.append(str(rdata))

            self.result_ready.emit({
                'success': True,
                'domain': self.domain,
                'type': self.record_type,
                'server': self.dns_server or resolver.nameservers[0],
                'records': records,
                'time': elapsed,
                'ttl': answers.rrset.ttl,
            })

        except dns.resolver.NXDOMAIN:
            self.result_ready.emit({
                'success': False,
                'domain': self.domain,
                'type': self.record_type,
                'error': '域名不存在 (NXDOMAIN)',
                'time': 0,
            })
        except dns.resolver.NoAnswer:
            self.result_ready.emit({
                'success': False,
                'domain': self.domain,
                'type': self.record_type,
                'error': f'无 {self.record_type} 记录',
                'time': 0,
            })
        except dns.resolver.Timeout:
            self.result_ready.emit({
                'success': False,
                'domain': self.domain,
                'type': self.record_type,
                'error': '查询超时',
                'time': 0,
            })
        except Exception as e:
            self.error_occurred.emit(str(e))

        self.finished_work.emit()
