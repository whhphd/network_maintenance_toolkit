"""批量 Ping 工作线程，并发 ping 多个目标。"""

import re
import time
from concurrent.futures import ThreadPoolExecutor

from core.base_worker import BaseWorker
from utils.platform_utils import run_command


class BatchPingWorker(BaseWorker):
    """批量 Ping 工作线程。"""

    def __init__(self, targets: list[str], interval: float = 2.0,
                 timeout: int = 1000, parent=None):
        super().__init__(parent)
        self.targets = targets
        self.interval = interval
        self.timeout = timeout

    def run(self):
        round_num = 0
        while not self.is_stop_requested():
            round_num += 1
            results = {}

            with ThreadPoolExecutor(max_workers=min(len(self.targets), 20)) as pool:
                futures = {pool.submit(self._ping_once, t): t for t in self.targets}
                for future in futures:
                    if self.is_stop_requested():
                        break
                    target = futures[future]
                    results[target] = future.result()

            self.result_ready.emit({
                'round': round_num,
                'results': results,
                'timestamp': time.time(),
            })

            # 等待间隔
            wait_end = time.time() + self.interval
            while time.time() < wait_end:
                if self.is_stop_requested():
                    break
                time.sleep(0.05)

        self.finished_work.emit()

    def _ping_once(self, target: str) -> dict:
        """Ping 单个目标一次。"""
        args = ['ping', '-n', '1', '-w', str(self.timeout), target]
        proc = run_command(args)
        output = proc.stdout.read()
        proc.wait()

        result = {'target': target, 'time': -1, 'success': False}

        time_match = re.search(r'[时间|time][=<](\d+)\s*ms', output, re.IGNORECASE)
        if time_match:
            result['time'] = float(time_match.group(1))
            result['success'] = True

        return result
