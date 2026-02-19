"""Whois 查询工具界面。"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFormLayout, QGroupBox, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QTextEdit, QVBoxLayout, QWidget,
)

from core.base_tool_widget import BaseToolWidget
from tools.whois_query.worker import WhoisWorker


class WhoisWidget(BaseToolWidget):
    """Whois 查询模块。"""

    def __init__(self, parent=None):
        super().__init__(title='Whois', parent=parent)

    def _create_params_panel(self) -> QWidget:
        w = QWidget()
        layout = QFormLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)

        row = QHBoxLayout()
        self.input_target = QLineEdit()
        self.input_target.setPlaceholderText('域名或 IP，如 example.com')
        self.input_target.setToolTip('输入要查询注册信息的域名或 IP 地址')
        self.input_target.setMinimumWidth(300)
        self.input_target.returnPressed.connect(self._on_start)
        row.addWidget(QLabel('查询目标:'))
        row.addWidget(self.input_target)
        row.addStretch()
        layout.addRow(row)
        return w

    def _create_chart_area(self) -> QWidget:
        splitter = QWidget()
        layout = QHBoxLayout(splitter)
        layout.setContentsMargins(0, 0, 0, 0)

        # 左侧：结构化信息
        info_group = QGroupBox('注册信息')
        info_layout = QGridLayout(info_group)

        labels = [
            ('域名:', 'domain'), ('注册商:', 'registrar'),
            ('组织:', 'org'), ('国家:', 'country'),
            ('创建日期:', 'creation'), ('过期日期:', 'expiration'),
            ('更新日期:', 'updated'), ('状态:', 'status'),
            ('邮箱:', 'emails'), ('DNS 服务器:', 'nameservers'),
        ]

        self.info_labels = {}
        for i, (text, key) in enumerate(labels):
            row, col = divmod(i, 2)
            lbl = QLabel(text)
            val = QLabel('--')
            val.setWordWrap(True)
            val.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            val.setStyleSheet('font-weight: bold;')
            info_layout.addWidget(lbl, row, col * 2)
            info_layout.addWidget(val, row, col * 2 + 1)
            self.info_labels[key] = val

        layout.addWidget(info_group)

        # 右侧：原始信息
        raw_group = QGroupBox('原始数据')
        raw_layout = QVBoxLayout(raw_group)
        self.raw_text = QTextEdit()
        self.raw_text.setReadOnly(True)
        self.raw_text.setStyleSheet('font-family: Consolas, monospace; font-size: 12px;')
        raw_layout.addWidget(self.raw_text)
        layout.addWidget(raw_group)

        return splitter

    def _create_result_panel(self) -> QWidget:
        return None

    def _create_worker(self):
        target = self.input_target.text().strip()
        if not target:
            self.label_status.setText('请输入查询目标')
            return None
        return WhoisWorker(target=target)

    def _on_result(self, data: dict):
        if data.get('success'):
            dn = data.get('domain_name', '')
            if isinstance(dn, list):
                dn = ', '.join(dn)
            self.info_labels['domain'].setText(str(dn or '--'))
            self.info_labels['registrar'].setText(str(data.get('registrar', '--') or '--'))
            self.info_labels['org'].setText(str(data.get('org', '--') or '--'))
            self.info_labels['country'].setText(str(data.get('country', '--') or '--'))
            self.info_labels['creation'].setText(str(data.get('creation_date', '--') or '--'))
            self.info_labels['expiration'].setText(str(data.get('expiration_date', '--') or '--'))
            self.info_labels['updated'].setText(str(data.get('updated_date', '--') or '--'))

            status = data.get('status', [])
            if isinstance(status, list):
                status = '\n'.join(status[:3])
            self.info_labels['status'].setText(str(status or '--'))

            emails = data.get('emails', [])
            if isinstance(emails, list):
                emails = ', '.join(emails)
            self.info_labels['emails'].setText(str(emails or '--'))

            ns = data.get('name_servers', [])
            if isinstance(ns, list):
                ns = ', '.join(ns)
            self.info_labels['nameservers'].setText(str(ns or '--'))

            self.raw_text.setText(str(data.get('raw', '')))
        else:
            self.info_labels['domain'].setText(f'错误: {data.get("error", "未知")}')
            for key in list(self.info_labels.keys())[1:]:
                self.info_labels[key].setText('--')

    def _on_reset(self):
        pass  # 保留历史

    def on_theme_changed(self, theme_name: str):
        pass
