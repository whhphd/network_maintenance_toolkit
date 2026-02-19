"""MAC 地址厂商查询界面，支持单条和批量查询。"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QTextEdit,
    QVBoxLayout, QWidget,
)

from utils.oui_lookup import lookup_vendor, lookup_vendor_batch, normalize_mac


class MacLookupWidget(QWidget):
    """MAC 地址厂商查询模块，纯本地计算，无需 Worker。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(8)

        # ── 单条查询 ──
        single_group = QGroupBox('单条查询')
        single_layout = QHBoxLayout(single_group)

        self.input_mac = QLineEdit()
        self.input_mac.setPlaceholderText('MAC 地址，如 00:50:56:AA:BB:CC')
        self.input_mac.setToolTip(
            '支持多种格式：\n'
            'AA:BB:CC:DD:EE:FF\n'
            'AA-BB-CC-DD-EE-FF\n'
            'AABB.CCDD.EEFF\n'
            'AABBCCDDEEFF')
        self.input_mac.setMinimumWidth(260)
        self.input_mac.returnPressed.connect(self._on_single_query)
        single_layout.addWidget(QLabel('MAC 地址:'))
        single_layout.addWidget(self.input_mac)

        single_layout.addSpacing(12)
        btn_query = QPushButton('查询')
        btn_query.setObjectName('btnStart')
        btn_query.setFixedWidth(80)
        btn_query.clicked.connect(self._on_single_query)
        single_layout.addWidget(btn_query)

        single_layout.addSpacing(12)
        self.label_result = QLabel('')
        self.label_result.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.label_result.setStyleSheet('font-size: 14px; font-weight: bold;')
        single_layout.addWidget(self.label_result, stretch=1)

        layout.addWidget(single_group)

        # ── 批量查询 ──
        batch_group = QGroupBox('批量查询')
        batch_layout = QVBoxLayout(batch_group)

        top_row = QHBoxLayout()
        self.input_batch = QTextEdit()
        self.input_batch.setPlaceholderText(
            '每行一个 MAC 地址，例如：\n'
            '00:50:56:AA:BB:CC\n'
            'F4-BD-9E-11-22-33\n'
            'AABB.CCDD.EEFF')
        self.input_batch.setToolTip('每行输入一个 MAC 地址，支持混合格式')
        self.input_batch.setMaximumHeight(100)
        self.input_batch.setStyleSheet('font-family: Consolas, monospace;')
        top_row.addWidget(self.input_batch)

        btn_col = QVBoxLayout()
        btn_batch = QPushButton('批量查询')
        btn_batch.setObjectName('btnStart')
        btn_batch.setFixedWidth(90)
        btn_batch.clicked.connect(self._on_batch_query)
        btn_col.addWidget(btn_batch)

        btn_clear = QPushButton('清空')
        btn_clear.setFixedWidth(90)
        btn_clear.clicked.connect(self._on_clear)
        btn_col.addWidget(btn_clear)
        btn_col.addStretch()
        top_row.addLayout(btn_col)

        batch_layout.addLayout(top_row)

        # 结果表格
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(['输入 MAC', '标准格式', 'OUI 前缀', '厂商'])
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        batch_layout.addWidget(self.table)

        # 统计标签
        self.label_stats = QLabel('')
        self.label_stats.setStyleSheet('color: #6c7086; font-size: 12px;')
        batch_layout.addWidget(self.label_stats)

        layout.addWidget(batch_group, stretch=1)

    def _on_single_query(self):
        mac = self.input_mac.text().strip()
        if not mac:
            self.label_result.setText('请输入 MAC 地址')
            return
        normalized = normalize_mac(mac)
        vendor = lookup_vendor(mac)
        if normalized:
            self.label_result.setText(f'{normalized}  →  {vendor}')
        else:
            self.label_result.setText('MAC 地址格式错误')

    def _on_batch_query(self):
        text = self.input_batch.toPlainText().strip()
        if not text:
            return
        mac_list = [line for line in text.splitlines() if line.strip()]
        results = lookup_vendor_batch(mac_list)

        self.table.setRowCount(len(results))
        known = 0
        for i, r in enumerate(results):
            self.table.setItem(i, 0, QTableWidgetItem(r['input']))
            self.table.setItem(i, 1, QTableWidgetItem(r['normalized']))
            self.table.setItem(i, 2, QTableWidgetItem(r['prefix']))
            self.table.setItem(i, 3, QTableWidgetItem(r['vendor']))
            if r['vendor'] not in ('未知厂商', '格式错误'):
                known += 1

        self.label_stats.setText(
            f'共 {len(results)} 条  |  已识别: {known}  |  未识别: {len(results) - known}')

    def _on_clear(self):
        self.input_batch.clear()
        self.table.setRowCount(0)
        self.label_stats.setText('')

    def on_theme_changed(self, theme_name: str):
        pass
