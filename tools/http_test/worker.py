"""HTTP(S) 连通测试工作线程。"""

import ssl
import socket
import time

import requests

from core.base_worker import BaseWorker


class HttpTestWorker(BaseWorker):
    """HTTP(S) 连通测试工作线程。"""

    def __init__(self, url: str, method: str = 'GET',
                 timeout: float = 10.0, rounds: int = 1,
                 interval: float = 1.0, parent=None):
        super().__init__(parent)
        self.url = url
        self.method = method
        self.timeout = timeout
        self.rounds = rounds
        self.interval = interval

    def run(self):
        for i in range(1, self.rounds + 1):
            if self.is_stop_requested():
                break

            self.progress.emit(i, self.rounds)
            result = self._test_once(i)
            self.result_ready.emit(result)

            if i < self.rounds:
                wait_end = time.time() + self.interval
                while time.time() < wait_end:
                    if self.is_stop_requested():
                        break
                    time.sleep(0.05)

        self.finished_work.emit()

    def _test_once(self, seq: int) -> dict:
        """执行一次 HTTP 请求。"""
        result = {
            'seq': seq,
            'url': self.url,
            'method': self.method,
            'success': False,
            'status_code': 0,
            'time': 0,
            'content_length': 0,
            'headers': {},
            'ssl_info': None,
            'error': '',
        }

        try:
            start = time.perf_counter()
            resp = requests.request(
                self.method, self.url,
                timeout=self.timeout,
                allow_redirects=True,
                verify=True,
            )
            elapsed = (time.perf_counter() - start) * 1000

            result['success'] = True
            result['status_code'] = resp.status_code
            result['time'] = elapsed
            result['content_length'] = len(resp.content)
            result['headers'] = dict(resp.headers)

            # SSL 证书信息
            if self.url.startswith('https://'):
                result['ssl_info'] = self._get_ssl_info()

        except requests.exceptions.Timeout:
            result['error'] = '请求超时'
        except requests.exceptions.ConnectionError as e:
            result['error'] = f'连接失败: {str(e)[:100]}'
        except requests.exceptions.SSLError as e:
            result['error'] = f'SSL 错误: {str(e)[:100]}'
        except Exception as e:
            result['error'] = str(e)[:100]

        return result

    def _get_ssl_info(self) -> dict | None:
        """获取 SSL 证书信息。"""
        try:
            from urllib.parse import urlparse
            parsed = urlparse(self.url)
            hostname = parsed.hostname
            port = parsed.port or 443

            ctx = ssl.create_default_context()
            with ctx.wrap_socket(socket.socket(), server_hostname=hostname) as s:
                s.settimeout(5)
                s.connect((hostname, port))
                cert = s.getpeercert()

            return {
                'subject': dict(x[0] for x in cert.get('subject', ())),
                'issuer': dict(x[0] for x in cert.get('issuer', ())),
                'notBefore': cert.get('notBefore', ''),
                'notAfter': cert.get('notAfter', ''),
                'serialNumber': cert.get('serialNumber', ''),
            }
        except Exception:
            return None
