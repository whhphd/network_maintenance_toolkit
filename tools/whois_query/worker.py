"""Whois 查询工作线程。"""

import whois

from core.base_worker import BaseWorker


class WhoisWorker(BaseWorker):
    """Whois 查询工作线程。"""

    def __init__(self, target: str, parent=None):
        super().__init__(parent)
        self.target = target

    def run(self):
        try:
            result = whois.whois(self.target)
            data = {
                'success': True,
                'target': self.target,
                'domain_name': result.domain_name,
                'registrar': result.registrar,
                'creation_date': str(result.creation_date) if result.creation_date else '',
                'expiration_date': str(result.expiration_date) if result.expiration_date else '',
                'updated_date': str(result.updated_date) if result.updated_date else '',
                'name_servers': result.name_servers if result.name_servers else [],
                'status': result.status if result.status else [],
                'emails': result.emails if result.emails else [],
                'org': result.org or '',
                'country': result.country or '',
                'raw': result.text if hasattr(result, 'text') else str(result),
            }
            self.result_ready.emit(data)
        except Exception as e:
            self.result_ready.emit({
                'success': False,
                'target': self.target,
                'error': str(e),
            })

        self.finished_work.emit()
