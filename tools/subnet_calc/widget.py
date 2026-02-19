"""子网计算器界面，纯计算无需 Worker。"""

import ipaddress

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFormLayout, QGridLayout, QGroupBox, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)


class SubnetCalcWidget(QWidget):
    """子网计算器模块，不继承 BaseToolWidget（纯计算，无需线程）。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(8)

        # 输入区
        input_group = QGroupBox('输入')
        input_layout = QHBoxLayout(input_group)

        self.input_ip = QLineEdit()
        self.input_ip.setPlaceholderText('IP 地址，如 192.168.1.0')
        self.input_ip.setToolTip('输入要计算子网的 IP 地址')
        self.input_ip.setMinimumWidth(180)
        self.input_ip.returnPressed.connect(self._on_calc)
        input_layout.addWidget(QLabel('IP 地址:'))
        input_layout.addWidget(self.input_ip)

        input_layout.addSpacing(16)
        self.input_cidr = QLineEdit()
        self.input_cidr.setPlaceholderText('/24')
        self.input_cidr.setToolTip('CIDR 前缀长度，如 /24 表示 256 个地址')
        self.input_cidr.setFixedWidth(60)
        input_layout.addWidget(QLabel('CIDR:'))
        input_layout.addWidget(self.input_cidr)

        input_layout.addSpacing(16)
        self.input_mask = QLineEdit()
        self.input_mask.setPlaceholderText('255.255.255.0')
        self.input_mask.setToolTip('子网掩码，与 CIDR 自动联动，填一个即可')
        self.input_mask.setFixedWidth(140)
        input_layout.addWidget(QLabel('子网掩码:'))
        input_layout.addWidget(self.input_mask)

        # CIDR 和掩码互相联动
        self._syncing = False
        self.input_cidr.textChanged.connect(self._on_cidr_changed)
        self.input_mask.textChanged.connect(self._on_mask_changed)

        # 默认值
        self.input_cidr.setText('/24')

        input_layout.addSpacing(16)
        self.btn_calc = QPushButton('计算')
        self.btn_calc.setObjectName('btnStart')
        self.btn_calc.setFixedWidth(100)
        self.btn_calc.clicked.connect(self._on_calc)
        input_layout.addWidget(self.btn_calc)

        input_layout.addStretch()
        layout.addWidget(input_group)

        # 结果区
        result_group = QGroupBox('计算结果')
        result_layout = QGridLayout(result_group)

        labels = [
            ('网络地址:', 'network'), ('广播地址:', 'broadcast'),
            ('子网掩码:', 'mask'), ('反掩码:', 'wildcard'),
            ('CIDR:', 'cidr'), ('可用主机数:', 'hosts'),
            ('第一个可用:', 'first'), ('最后一个可用:', 'last'),
            ('IP 类型:', 'ip_class'), ('是否私有:', 'is_private'),
        ]

        self.result_labels = {}
        for i, (text, key) in enumerate(labels):
            row, col = divmod(i, 2)
            lbl = QLabel(text)
            val = QLabel('--')
            val.setStyleSheet('font-weight: bold; font-size: 14px;')
            val.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            result_layout.addWidget(lbl, row, col * 2)
            result_layout.addWidget(val, row, col * 2 + 1)
            self.result_labels[key] = val

        layout.addWidget(result_group)

        # 子网划分表格
        split_group = QGroupBox('子网划分参考')
        split_layout = QVBoxLayout(split_group)

        self.split_table = QTableWidget()
        self.split_table.setColumnCount(5)
        self.split_table.setHorizontalHeaderLabels([
            'CIDR', '子网掩码', '网络数', '每网络主机数', '总可用主机',
        ])
        self.split_table.setAlternatingRowColors(True)
        self.split_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        header = self.split_table.horizontalHeader()
        header.setStretchLastSection(True)
        for i in range(5):
            header.setSectionResizeMode(i, QHeaderView.ResizeMode.Stretch)

        split_layout.addWidget(self.split_table)
        layout.addWidget(split_group, stretch=1)

    def _on_cidr_changed(self, text: str):
        """CIDR 输入变化时，自动更新掩码输入框。"""
        if self._syncing:
            return
        self._syncing = True
        try:
            clean = text.strip().lstrip('/')
            if clean and clean.isdigit():
                prefix = int(clean)
                if 0 <= prefix <= 32:
                    self.input_mask.setText(self._cidr_to_mask(prefix))
        except ValueError:
            pass
        finally:
            self._syncing = False

    def _on_mask_changed(self, text: str):
        """掩码输入变化时，自动更新 CIDR 输入框。"""
        if self._syncing:
            return
        self._syncing = True
        try:
            mask_text = text.strip()
            prefix = self._mask_to_cidr(mask_text)
            if prefix is not None:
                self.input_cidr.setText(f'/{prefix}')
        except ValueError:
            pass
        finally:
            self._syncing = False

    @staticmethod
    def _mask_to_cidr(mask_str: str) -> int | None:
        """子网掩码字符串转 CIDR 前缀长度，无效返回 None。"""
        try:
            parts = mask_str.split('.')
            if len(parts) != 4:
                return None
            num = 0
            for p in parts:
                octet = int(p)
                if not (0 <= octet <= 255):
                    return None
                num = (num << 8) | octet
            # 验证是合法掩码（连续的1后面跟连续的0）
            if num == 0:
                return 0
            inverted = num ^ 0xFFFFFFFF
            if (inverted & (inverted + 1)) != 0:
                return None
            return bin(num).count('1')
        except (ValueError, TypeError):
            return None

    def _on_calc(self):
        ip_text = self.input_ip.text().strip()

        # 优先从 CIDR 获取前缀长度，否则从掩码解析
        prefix_len = None
        cidr_text = self.input_cidr.text().strip().lstrip('/')
        if cidr_text and cidr_text.isdigit():
            val = int(cidr_text)
            if 0 <= val <= 32:
                prefix_len = val

        if prefix_len is None:
            mask_text = self.input_mask.text().strip()
            prefix_len = self._mask_to_cidr(mask_text)

        if prefix_len is None:
            self.result_labels['network'].setText('掩码格式错误，请输入 /24 或 255.255.255.0')
            return

        try:
            network = ipaddress.IPv4Network(f'{ip_text}/{prefix_len}', strict=False)
        except (ipaddress.AddressValueError, ipaddress.NetmaskValueError, ValueError) as e:
            self.result_labels['network'].setText(f'输入错误: {e}')
            return

        ip_obj = ipaddress.IPv4Address(ip_text)

        # 填充结果
        self.result_labels['network'].setText(str(network.network_address))
        self.result_labels['broadcast'].setText(str(network.broadcast_address))
        self.result_labels['mask'].setText(str(network.netmask))
        self.result_labels['wildcard'].setText(str(network.hostmask))
        self.result_labels['cidr'].setText(str(network))
        self.result_labels['hosts'].setText(str(max(network.num_addresses - 2, 0)))

        hosts = list(network.hosts())
        if hosts:
            self.result_labels['first'].setText(str(hosts[0]))
            self.result_labels['last'].setText(str(hosts[-1]))
        else:
            self.result_labels['first'].setText('N/A')
            self.result_labels['last'].setText('N/A')

        # IP 类型
        first_octet = int(ip_text.split('.')[0])
        if first_octet < 128:
            ip_class = 'A 类'
        elif first_octet < 192:
            ip_class = 'B 类'
        elif first_octet < 224:
            ip_class = 'C 类'
        elif first_octet < 240:
            ip_class = 'D 类 (组播)'
        else:
            ip_class = 'E 类 (保留)'
        self.result_labels['ip_class'].setText(ip_class)
        self.result_labels['is_private'].setText('是' if ip_obj.is_private else '否')

        # 子网划分参考表
        self._fill_split_table(prefix_len)

    def _fill_split_table(self, current_prefix: int):
        """填充子网划分参考表。"""
        rows = []
        for prefix in range(max(current_prefix - 4, 8), min(current_prefix + 8, 31)):
            mask = self._cidr_to_mask(prefix)
            if current_prefix <= prefix:
                subnets = 2 ** (prefix - current_prefix)
            else:
                subnets = '-'
            hosts_per = max(2 ** (32 - prefix) - 2, 0)
            total = hosts_per * subnets if isinstance(subnets, int) else '-'
            rows.append((f'/{prefix}', mask, str(subnets), str(hosts_per), str(total)))

        self.split_table.setRowCount(len(rows))
        for i, (cidr, mask, nets, hosts, total) in enumerate(rows):
            self.split_table.setItem(i, 0, QTableWidgetItem(cidr))
            self.split_table.setItem(i, 1, QTableWidgetItem(mask))
            self.split_table.setItem(i, 2, QTableWidgetItem(nets))
            self.split_table.setItem(i, 3, QTableWidgetItem(hosts))
            self.split_table.setItem(i, 4, QTableWidgetItem(total))

            # 高亮当前掩码行
            if cidr == f'/{current_prefix}':
                for col in range(5):
                    item = self.split_table.item(i, col)
                    item.setForeground(pg.mkColor('#cba6f7') if True else pg.mkColor('#7c3aed'))

    @staticmethod
    def _cidr_to_mask(prefix: int) -> str:
        """CIDR 前缀长度转子网掩码。"""
        mask = (0xFFFFFFFF << (32 - prefix)) & 0xFFFFFFFF
        return f'{(mask >> 24) & 0xFF}.{(mask >> 16) & 0xFF}.{(mask >> 8) & 0xFF}.{mask & 0xFF}'
