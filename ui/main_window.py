"""主窗口"""

import sys
import threading
from typing import Dict, Optional
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QTextEdit, QTableWidget,
    QTableWidgetItem, QHeaderView, QGroupBox,
    QLineEdit, QSpinBox, QStatusBar,
    QMenuBar, QMenu, QMessageBox, QFileDialog
)
from PySide6.QtCore import Qt, QTimer, Signal, Slot
from PySide6.QtGui import QAction

from network.server import ModbusTCPServer
from simulator.slave import SlaveSimulator, RequestLog
from simulator.response_control import ResponseControl, ErrorType
from config.settings import Settings
from utils.logger import setup_logger


class MainWindow(QMainWindow):
    """
    主窗口

    提供:
    - 服务器控制 (启动/停止)
    - 从机状态监控
    - 数据监控
    - 配置管理
    """

    def __init__(self):
        super().__init__()
        self.settings = Settings()
        self.server: Optional[ModbusTCPServer] = None
        self.slaves: Dict[int, SlaveSimulator] = {}
        self.server_thread: Optional[threading.Thread] = None

        self._setup_logger()
        self._init_ui()
        self._init_server()
        self._setup_timers()

    def _setup_logger(self):
        """设置日志"""
        self.logger = setup_logger("modbus_simulator", console=False)

    def _init_ui(self):
        """初始化UI（单界面布局）"""
        self.setWindowTitle("Modbus TCP 模拟系统")
        self.setMinimumSize(1400, 1000)

        # 创建菜单
        self._create_menu()

        # 中央部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # 主布局
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(15, 15, 15, 15)

        # 状态栏
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_label = QLabel("就绪")
        self.status_bar.addWidget(self.status_label)

        # 顶部：服务器和客户端控制区域
        top_widget = QWidget()
        top_layout = QHBoxLayout(top_widget)
        top_layout.setSpacing(20)
        
        # 服务器设置区域
        self._create_server_control_area(top_layout)
        
        # 客户端设置区域
        self._create_client_control_area(top_layout)
        
        main_layout.addWidget(top_widget)

        # 中间：Modbus 请求设置和执行区域
        request_widget = QWidget()
        request_layout = QVBoxLayout(request_widget)
        request_layout.setSpacing(15)
        
        # 请求设置区域
        self._create_request_settings_area(request_layout)
        
        # 写入数据区域
        self._create_write_data_area(request_layout)
        
        # 操作按钮区域
        self._create_action_buttons_area(request_layout)
        
        main_layout.addWidget(request_widget)

        # 数据监控和编辑区域
        monitor_widget = QWidget()
        monitor_layout = QVBoxLayout(monitor_widget)
        monitor_layout.setSpacing(15)
        
        self._create_data_monitor_area(monitor_layout)
        self._create_register_edit_area(monitor_layout)
        
        main_layout.addWidget(monitor_widget)

        # 底部：响应显示和日志区域
        bottom_widget = QWidget()
        bottom_layout = QHBoxLayout(bottom_widget)
        bottom_layout.setSpacing(20)
        
        # 响应显示区域
        self._create_response_area(bottom_layout)
        
        # 日志区域
        self._create_logs_area(bottom_layout)
        
        main_layout.addWidget(bottom_widget)

        # 初始化客户端
        self.modbus_client = None
        self.client_connected = False
        
        # 初始化服务器状态
        self._update_server_status()

    def _create_menu(self):
        """创建菜单"""
        menubar = self.menuBar()

        # 文件菜单
        file_menu = menubar.addMenu("文件")

        load_action = QAction("加载配置", self)
        load_action.triggered.connect(self._on_load_config)
        file_menu.addAction(load_action)

        save_action = QAction("保存配置", self)
        save_action.triggered.connect(self._on_save_config)
        file_menu.addAction(save_action)

        file_menu.addSeparator()

        exit_action = QAction("退出", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # 帮助菜单
        help_menu = menubar.addMenu("帮助")

        about_action = QAction("关于", self)
        about_action.triggered.connect(self._on_about)
        help_menu.addAction(about_action)

    def _create_server_control_area(self, parent_layout):
        """创建服务器控制区域"""
        server_group = QGroupBox("服务器控制")
        server_group.setMinimumWidth(500)
        layout = QVBoxLayout(server_group)
        layout.setSpacing(8)

        # 协议类型
        protocol_layout = QHBoxLayout()
        protocol_layout.addWidget(QLabel("协议类型:"))
        self.protocol_combo = self._create_protocol_combo()
        protocol_layout.addWidget(self.protocol_combo)
        protocol_layout.addStretch()
        layout.addLayout(protocol_layout)

        # IP 地址和端口
        addr_layout = QHBoxLayout()
        addr_layout.addWidget(QLabel("监听地址:"))
        self.server_ip_input = QLineEdit()
        # 使用0.0.0.0作为默认监听地址，绑定所有可用接口
        self.server_ip_input.setText(self.settings.server.host if self.settings.server.host != "192.168.31.140" else "0.0.0.0")
        addr_layout.addWidget(self.server_ip_input)
        
        addr_layout.addWidget(QLabel("端口:"))
        self.server_port_input = QSpinBox()
        self.server_port_input.setRange(1, 65535)
        self.server_port_input.setValue(self.settings.server.port)
        addr_layout.addWidget(self.server_port_input)
        layout.addLayout(addr_layout)

        # 从机ID设置
        slave_layout = QHBoxLayout()
        slave_layout.addWidget(QLabel("从机ID:"))
        self.slave_id_input = QSpinBox()
        self.slave_id_input.setRange(1, 247)
        self.slave_id_input.setValue(1)
        slave_layout.addWidget(self.slave_id_input)
        layout.addLayout(slave_layout)

        # TCP Client 目标地址 (初始隐藏)
        self.target_widget = QWidget()  # 容器widget用于控制可见性
        target_layout = QHBoxLayout()
        target_layout.addWidget(QLabel("目标地址:"))

        self.target_host_input = QLineEdit()
        self.target_host_input.setPlaceholderText("目标主机 IP")
        target_layout.addWidget(self.target_host_input)

        target_layout.addWidget(QLabel("端口:"))
        self.target_port_input = QSpinBox()
        self.target_port_input.setRange(1, 65535)
        self.target_port_input.setValue(502)
        target_layout.addWidget(self.target_port_input)

        target_layout.addStretch()
        self.target_widget.setLayout(target_layout)
        self.target_widget.setVisible(False)  # 初始隐藏
        layout.addWidget(self.target_widget)

        # 启动/停止按钮
        btn_layout = QHBoxLayout()
        self.server_toggle_btn = QPushButton("启动服务器")
        self.server_toggle_btn.clicked.connect(self._on_toggle_server)
        btn_layout.addWidget(self.server_toggle_btn)
        
        self.add_slave_btn = QPushButton("添加从机")
        self.add_slave_btn.clicked.connect(self._on_add_slave)
        btn_layout.addWidget(self.add_slave_btn)
        
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        # 当前状态
        status_layout = QHBoxLayout()
        self.server_status_label = QLabel("服务器状态: 已停止")
        status_layout.addWidget(self.server_status_label)
        status_layout.addStretch()
        layout.addLayout(status_layout)

        parent_layout.addWidget(server_group)

        # 更新服务器状态
        self._update_server_status()

    def _create_protocol_combo(self):
        """创建协议选择下拉框"""
        from PySide6.QtWidgets import QComboBox
        combo = QComboBox()
        combo.addItems(["TCP 服务器", "TCP 客户端", "UDP"])
        combo.currentIndexChanged.connect(self._on_protocol_changed)
        # 设置当前协议
        protocol_map = {"tcp_server": 0, "tcp_client": 1, "udp": 2}
        current = protocol_map.get(self.settings.server.protocol, 0)
        combo.setCurrentIndex(current)
        return combo

    def _create_data_monitor_area(self, parent_layout):
        """创建数据监控区域"""
        monitor_group = QGroupBox("数据监控")
        monitor_group.setMinimumHeight(300)
        layout = QVBoxLayout(monitor_group)

        # 控制栏
        control_layout = QHBoxLayout()

        control_layout.addWidget(QLabel("从机:"))
        self.monitor_slave_combo = self._create_slave_combo()
        control_layout.addWidget(self.monitor_slave_combo)

        control_layout.addWidget(QLabel("数据类型:"))
        self.monitor_data_type_combo = self._create_data_type_combo()
        control_layout.addWidget(self.monitor_data_type_combo)

        control_layout.addWidget(QLabel("起始地址:"))
        self.monitor_start_addr = QSpinBox()
        self.monitor_start_addr.setRange(0, 65535)
        self.monitor_start_addr.setValue(0)
        control_layout.addWidget(self.monitor_start_addr)

        control_layout.addWidget(QLabel("数量:"))
        self.monitor_quantity = QSpinBox()
        self.monitor_quantity.setRange(1, 125)
        self.monitor_quantity.setValue(10)
        control_layout.addWidget(self.monitor_quantity)

        self.monitor_refresh_btn = QPushButton("刷新")
        self.monitor_refresh_btn.clicked.connect(self._on_refresh_monitor)
        control_layout.addWidget(self.monitor_refresh_btn)

        control_layout.addStretch()
        layout.addLayout(control_layout)

        # 数据表格
        self.data_table = QTableWidget()
        self.data_table.setColumnCount(3)
        self.data_table.setHorizontalHeaderLabels(["地址", "当前值", "历史值"])
        self.data_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.data_table)

        parent_layout.addWidget(monitor_group)

    def _create_register_edit_area(self, parent_layout):
        """创建寄存器编辑区域"""
        edit_group = QGroupBox("寄存器编辑")
        edit_group.setMinimumHeight(300)
        layout = QVBoxLayout(edit_group)

        # 控制栏
        control_layout = QHBoxLayout()

        control_layout.addWidget(QLabel("从机:"))
        self.reg_slave_combo = self._create_slave_combo()
        self.reg_slave_combo.currentIndexChanged.connect(self._on_reg_slave_changed)
        control_layout.addWidget(self.reg_slave_combo)

        control_layout.addWidget(QLabel("寄存器类型:"))
        self.reg_type_combo = self._create_data_type_combo()
        self.reg_type_combo.currentIndexChanged.connect(self._on_reg_type_changed)
        control_layout.addWidget(self.reg_type_combo)

        self.reg_refresh_btn = QPushButton("刷新")
        self.reg_refresh_btn.clicked.connect(self._on_refresh_registers)
        control_layout.addWidget(self.reg_refresh_btn)

        control_layout.addStretch()
        layout.addLayout(control_layout)

        # 寄存器表格 (地址: 值)
        self.reg_table = QTableWidget()
        self.reg_table.setColumnCount(2)
        self.reg_table.setHorizontalHeaderLabels(["地址", "值"])
        self.reg_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.reg_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.reg_table.setAlternatingRowColors(True)
        layout.addWidget(self.reg_table)

        # 编辑栏
        edit_controls = QGroupBox("编辑操作")
        edit_layout = QHBoxLayout()

        edit_layout.addWidget(QLabel("起始地址:"))
        self.reg_start_addr = QSpinBox()
        self.reg_start_addr.setRange(0, 65535)
        self.reg_start_addr.setValue(0)
        edit_layout.addWidget(self.reg_start_addr)

        edit_layout.addWidget(QLabel("数量:"))
        self.reg_count = QSpinBox()
        self.reg_count.setRange(1, 100)
        self.reg_count.setValue(10)
        edit_layout.addWidget(self.reg_count)

        self.reg_batch_write_btn = QPushButton("批量写入")
        self.reg_batch_write_btn.clicked.connect(self._on_batch_write_registers)
        edit_layout.addWidget(self.reg_batch_write_btn)

        edit_layout.addStretch()

        # 预设值输入
        edit_layout.addWidget(QLabel("预设值:"))
        self.reg_preset_value = QLineEdit()
        self.reg_preset_value.setPlaceholderText("多个值用逗号分隔，如: 1,2,3,4,5")
        self.reg_preset_value.setMaximumWidth(300)
        edit_layout.addWidget(self.reg_preset_value)

        edit_controls.setLayout(edit_layout)
        layout.addWidget(edit_controls)

        parent_layout.addWidget(edit_group)

    def _create_request_settings_area(self, parent_layout):
        """创建Modbus请求设置区域"""
        request_group = QGroupBox("Modbus 请求设置")
        layout = QHBoxLayout(request_group)
        layout.setSpacing(10)

        # 从机选择
        layout.addWidget(QLabel("从机:"))
        self.send_slave_combo = self._create_slave_combo()
        layout.addWidget(self.send_slave_combo)

        # 功能码
        layout.addWidget(QLabel("功能码:"))
        self.send_function_code = QSpinBox()
        self.send_function_code.setRange(1, 127)
        self.send_function_code.setValue(3)
        self.send_function_code.valueChanged.connect(self._on_function_code_changed)
        layout.addWidget(self.send_function_code)

        # 起始地址
        layout.addWidget(QLabel("起始地址:"))
        self.send_start_addr = QSpinBox()
        self.send_start_addr.setRange(0, 65535)
        self.send_start_addr.setValue(0)
        layout.addWidget(self.send_start_addr)

        # 数量
        layout.addWidget(QLabel("数量:"))
        self.send_quantity = QSpinBox()
        self.send_quantity.setRange(1, 125)
        self.send_quantity.setValue(10)
        layout.addWidget(self.send_quantity)

        layout.addStretch()
        parent_layout.addWidget(request_group)

    def _on_function_code_changed(self, code):
        """功能码变化处理"""
        # 根据功能码判断是读操作还是写操作
        if code in [1, 2, 3, 4]:  # 读操作
            self.write_data_group.setVisible(False)
        else:  # 写操作
            self.write_data_group.setVisible(True)

    def _create_client_control_area(self, parent_layout):
        """创建客户端控制区域"""
        client_group = QGroupBox("客户端控制")
        client_group.setMinimumWidth(500)
        layout = QVBoxLayout(client_group)
        layout.setSpacing(8)

        # 服务器地址和端口
        addr_layout = QHBoxLayout()
        addr_layout.addWidget(QLabel("服务器地址:"))
        self.client_host_input = QLineEdit()
        self.client_host_input.setPlaceholderText("127.0.0.1")
        self.client_host_input.setText("127.0.0.1")
        addr_layout.addWidget(self.client_host_input)
        
        addr_layout.addWidget(QLabel("端口:"))
        self.client_port_input = QSpinBox()
        self.client_port_input.setRange(1, 65535)
        self.client_port_input.setValue(502)
        addr_layout.addWidget(self.client_port_input)
        layout.addLayout(addr_layout)

        # 从机ID
        slave_layout = QHBoxLayout()
        slave_layout.addWidget(QLabel("从机ID:"))
        self.client_unit_id_input = QSpinBox()
        self.client_unit_id_input.setRange(1, 247)
        self.client_unit_id_input.setValue(1)
        slave_layout.addWidget(self.client_unit_id_input)
        layout.addLayout(slave_layout)

        # 连接控制按钮
        conn_layout = QHBoxLayout()
        self.client_connect_btn = QPushButton("连接")
        self.client_connect_btn.clicked.connect(self._on_client_connect)
        conn_layout.addWidget(self.client_connect_btn)
        
        self.client_disconnect_btn = QPushButton("断开")
        self.client_disconnect_btn.clicked.connect(self._on_client_disconnect)
        self.client_disconnect_btn.setEnabled(False)
        conn_layout.addWidget(self.client_disconnect_btn)
        conn_layout.addStretch()
        layout.addLayout(conn_layout)

        # 客户端状态
        status_layout = QHBoxLayout()
        self.client_status_label = QLabel("客户端状态: 未连接")
        status_layout.addWidget(self.client_status_label)
        status_layout.addStretch()
        layout.addLayout(status_layout)

        parent_layout.addWidget(client_group)

        # 发送请求设置
        req_group = QGroupBox("Modbus 请求设置")
        req_layout = QHBoxLayout()

        req_layout.addWidget(QLabel("功能码:"))
        self.client_function_code = QSpinBox()
        self.client_function_code.setRange(1, 127)
        self.client_function_code.setValue(3)
        req_layout.addWidget(self.client_function_code)

        req_layout.addWidget(QLabel("起始地址:"))
        self.client_start_addr = QSpinBox()
        self.client_start_addr.setRange(0, 65535)
        self.client_start_addr.setValue(0)
        req_layout.addWidget(self.client_start_addr)

        req_layout.addWidget(QLabel("数量:"))
        self.client_quantity = QSpinBox()
        self.client_quantity.setRange(1, 125)
        self.client_quantity.setValue(10)
        req_layout.addWidget(self.client_quantity)

        req_layout.addStretch()
        req_group.setLayout(req_layout)
        layout.addWidget(req_group)

        # 写入数据设置
        write_group = QGroupBox("写入数据设置")
        write_layout = QHBoxLayout()

        write_layout.addWidget(QLabel("值:"))
        self.client_write_value = QLineEdit()
        self.client_write_value.setPlaceholderText("单个值或逗号分隔的值")
        write_layout.addWidget(self.client_write_value)

        self.client_write_value.setReadOnly(True)  # 默认只读，写操作时启用
        
        write_layout.addStretch()
        write_group.setLayout(write_layout)
        layout.addWidget(write_group)
        
        # 连接功能码变化信号
        self.client_function_code.valueChanged.connect(self._on_client_function_code_changed)
        # 初始化输入框状态
        self._on_client_function_code_changed(self.client_function_code.value())

        # 操作按钮
        btn_group = QGroupBox("操作")
        btn_layout = QHBoxLayout()

        self.client_read_btn = QPushButton("发送读请求")
        self.client_read_btn.clicked.connect(self._on_client_send_read_request)
        btn_layout.addWidget(self.client_read_btn)

        self.client_write_single_btn = QPushButton("写入单个值")
        self.client_write_single_btn.clicked.connect(self._on_client_send_write_single_request)
        btn_layout.addWidget(self.client_write_single_btn)

        self.client_write_multiple_btn = QPushButton("批量写入")
        self.client_write_multiple_btn.clicked.connect(self._on_client_send_write_multiple_request)
        btn_layout.addWidget(self.client_write_multiple_btn)

        self.client_clear_btn = QPushButton("清空日志")
        self.client_clear_btn.clicked.connect(self._on_client_clear_log)
        btn_layout.addWidget(self.client_clear_btn)

        btn_group.setLayout(btn_layout)
        layout.addWidget(btn_group)

        # 响应显示
        resp_group = QGroupBox("响应结果")
        resp_layout = QVBoxLayout()

        self.client_resp_text = QTextEdit()
        self.client_resp_text.setReadOnly(True)
        self.client_resp_text.setLineWrapMode(QTextEdit.NoWrap)
        resp_layout.addWidget(self.client_resp_text)

        resp_group.setLayout(resp_layout)
        layout.addWidget(resp_group)

        # 通信日志
        log_group = QGroupBox("通信日志")
        log_layout = QVBoxLayout()

        self.client_log_text = QTextEdit()
        self.client_log_text.setReadOnly(True)
        log_layout.addWidget(self.client_log_text)

        log_group.setLayout(log_layout)
        layout.addWidget(log_group)

        # 初始化客户端
        self.modbus_client = None
        self.client_connected = False

    def _create_write_data_area(self, parent_layout):
        """创建写入数据区域"""
        self.write_data_group = QGroupBox("写入数据设置")
        self.write_data_group.setVisible(False)  # 初始隐藏，写操作时显示
        layout = QHBoxLayout(self.write_data_group)
        layout.setSpacing(10)

        # 写入值输入
        layout.addWidget(QLabel("值:"))
        self.write_value_input = QLineEdit()
        self.write_value_input.setPlaceholderText("单个值或逗号分隔的值")
        layout.addWidget(self.write_value_input)

        layout.addStretch()
        parent_layout.addWidget(self.write_data_group)

    def _create_action_buttons_area(self, parent_layout):
        """创建操作按钮区域"""
        btn_group = QGroupBox("操作")
        layout = QHBoxLayout(btn_group)
        layout.setSpacing(10)

        # 发送读请求按钮
        self.send_read_btn = QPushButton("发送读请求")
        self.send_read_btn.clicked.connect(self._on_send_read_request)
        layout.addWidget(self.send_read_btn)

        # 发送写请求按钮
        self.send_write_btn = QPushButton("发送写请求")
        self.send_write_btn.clicked.connect(self._on_send_write_request)
        layout.addWidget(self.send_write_btn)

        # 清空按钮
        self.clear_logs_btn = QPushButton("清空日志")
        self.clear_logs_btn.clicked.connect(self._on_clear_logs)
        layout.addWidget(self.clear_logs_btn)

        layout.addStretch()
        parent_layout.addWidget(btn_group)

    def _create_response_area(self, parent_layout):
        """创建响应显示区域"""
        response_group = QGroupBox("响应结果")
        response_group.setMinimumWidth(600)
        layout = QVBoxLayout(response_group)

        # 响应显示文本框
        self.response_text = QTextEdit()
        self.response_text.setReadOnly(True)
        self.response_text.setLineWrapMode(QTextEdit.NoWrap)
        layout.addWidget(self.response_text)

        parent_layout.addWidget(response_group)

    def _create_logs_area(self, parent_layout):
        """创建日志显示区域"""
        logs_group = QGroupBox("通信日志")
        logs_group.setMinimumWidth(600)
        layout = QVBoxLayout(logs_group)

        # 日志控制
        control_layout = QHBoxLayout()

        control_layout.addWidget(QLabel("从机:"))
        self.log_slave_combo = self._create_slave_combo()
        control_layout.addWidget(self.log_slave_combo)

        self.clear_logs_btn = QPushButton("清空日志")
        self.clear_logs_btn.clicked.connect(self._on_clear_logs)
        control_layout.addWidget(self.clear_logs_btn)

        control_layout.addStretch()
        layout.addLayout(control_layout)

        # 日志显示
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        layout.addWidget(self.log_text)

        parent_layout.addWidget(logs_group)

    def _on_send_write_request(self):
        """发送写请求处理"""
        # 获取请求参数
        unit_id = int(self.send_slave_combo.currentData() or 1)
        function_code = self.send_function_code.value()
        start_addr = self.send_start_addr.value()
        quantity = self.send_quantity.value()
        write_value = self.write_value_input.text()

        # 处理写入值
        values = []
        if write_value:
            values = [int(v.strip()) for v in write_value.split(',') if v.strip()]

        # 执行写请求
        try:
            if unit_id in self.slaves:
                slave = self.slaves[unit_id]
                result = slave.process_request(function_code, start_addr, quantity, values)
                
                # 更新响应显示
                self.response_text.append(f"响应: {result}")
                
                # 更新日志
                self.log_text.append(f"写请求 - 从机: {unit_id}, 功能码: {function_code}, 地址: {start_addr}, 数量: {quantity}, 值: {values}")
                self.log_text.append(f"响应: {result}")
                self.log_text.append("-" * 50)
        except Exception as e:
            error_msg = f"请求失败: {str(e)}"
            self.response_text.append(error_msg)
            self.log_text.append(error_msg)
            self.log_text.append("-" * 50)

    def _create_slave_combo(self) -> 'QComboBox':
        """创建从机选择下拉框"""
        from PySide6.QtWidgets import QComboBox
        combo = QComboBox()
        combo.currentIndexChanged.connect(self._on_slave_changed)
        return combo

    def _create_data_type_combo(self) -> 'QComboBox':
        """创建数据类型下拉框"""
        from PySide6.QtWidgets import QComboBox
        combo = QComboBox()
        combo.addItems([
            "Holding Registers",
            "Input Registers",
            "Coils",
            "Discrete Inputs"
        ])
        return combo

    def _create_error_type_combo(self) -> 'QComboBox':
        """创建错误类型下拉框"""
        from PySide6.QtWidgets import QComboBox
        combo = QComboBox()
        combo.addItems([
            "None",
            "Illegal Function",
            "Illegal Data Address",
            "Illegal Data Value",
            "Server Failure",
            "Random"
        ])
        return combo

    def _init_server(self):
        """初始化服务器"""
        from network.protocol import ProtocolType
        protocol = ProtocolType.from_string(self.settings.server.protocol)
        self.server = ModbusTCPServer(
            host=self.settings.server.host,
            port=self.settings.server.port,
            protocol=protocol
        )

        # 注册从机
        for unit_id, slave_config in self.settings.slaves.items():
            slave = SlaveSimulator(unit_id=unit_id, name=slave_config.name)
            slave.on_request = self._on_request_received
            self.slaves[unit_id] = slave
            self.server.register_slave(unit_id, slave)

        self._update_slave_combos()
        # 移除slave_table和current_ip_display更新，因为我们在单界面设计中不再使用这些元素

    def _setup_timers(self):
        """设置定时器"""
        # 状态更新定时器
        self.status_timer = QTimer()
        self.status_timer.timeout.connect(self._update_server_status)
        self.status_timer.start(1000)

        # 日志更新定时器
        self.log_timer = QTimer()
        self.log_timer.timeout.connect(self._update_logs)
        self.log_timer.start(500)

    def _update_slave_combos(self):
        """更新从机选择下拉框"""
        combos = [self.monitor_slave_combo, self.log_slave_combo,
                  self.reg_slave_combo, self.send_slave_combo]
        for combo in combos:
            combo.blockSignals(True)
            combo.clear()
            for unit_id in sorted(self.slaves.keys()):
                slave = self.slaves[unit_id]
                combo.addItem(f"{slave.name} (ID:{unit_id})", unit_id)
            combo.blockSignals(False)

    def _update_server_status(self):
        """更新服务器状态"""
        if self.server and self.server.running:
            self.server_toggle_btn.setText("停止服务器")
            self.server_toggle_btn.setStyleSheet("background-color: #F44336; color: white;")
            status = self.server.get_status()
            protocol_names = {"tcp_server": "TCP 服务器", "tcp_client": "TCP 客户端", "udp": "UDP"}
            protocol_name = protocol_names.get(status.get("protocol", ""), status.get("protocol", ""))
            self.status_label.setText(
                f"运行中 [{protocol_name}] - {status['host']}:{status['port']}, "
                f"{status['clients_count']} 个连接, {status['slaves_count']} 个从机"
            )
        else:
            self.server_toggle_btn.setText("启动服务器")
            self.server_toggle_btn.setStyleSheet("")
            self.status_label.setText("已停止")

    def _update_logs(self):
        """更新日志显示"""
        if not self.log_slave_combo.currentData():
            return

        unit_id = self.log_slave_combo.currentData()
        if unit_id not in self.slaves:
            return

        slave = self.slaves[unit_id]
        logs = slave.get_request_logs(limit=50)

        if not logs:
            return

        # 构建日志文本
        log_lines = []
        for log in reversed(logs[-20:]):
            timestamp = log.timestamp.strftime("%H:%M:%S.%f")[:-3]
            log_lines.append(
                f"[{timestamp}] {log.function_name} - "
                f"地址:{log.address} 数量:{log.quantity}"
            )

        self.log_text.setPlainText("\n".join(log_lines))
        # 滚动到最后
        from PySide6.QtGui import QTextCursor
        cursor = self.log_text.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.log_text.setTextCursor(cursor)

    def _on_toggle_server(self):
        """切换服务器状态"""
        if self.server and self.server.running:
            self._stop_server()
        else:
            self._start_server()

    def _on_protocol_changed(self, index):
        """协议选择改变"""
        # index: 0=TCP Server, 1=TCP Client, 2=UDP
        is_client = (index == 1)
        self.target_widget.setVisible(is_client)

    def _update_current_ip_display(self):
        """更新当前 IP 显示"""
        import socket
        try:
            hostname = socket.gethostname()
            ip = socket.gethostbyname(hostname)
            self.current_ip_label.setText(f"当前本机 IP: {ip}")
        except Exception:
            self.current_ip_label.setText("当前本机 IP: 无法获取")

    def _start_server(self):
        """启动服务器"""
        if self.server.running:
            return

        from network.protocol import ProtocolType

        host = self.server_ip_input.text()
        port = self.server_port_input.value()

        # 获取协议类型
        protocol_map = {0: ProtocolType.TCP_SERVER, 1: ProtocolType.TCP_CLIENT, 2: ProtocolType.UDP}
        protocol = protocol_map.get(self.protocol_combo.currentIndex(), ProtocolType.TCP_SERVER)

        # 如果协议改变，需要重新创建服务器
        if self.server.protocol != protocol:
            self._recreate_server(protocol)

        self.server.host = host
        self.server.port = port

        # TCP Client 模式需要设置目标
        if protocol == ProtocolType.TCP_CLIENT:
            target_host = self.target_host_input.text()
            target_port = self.target_port_input.value()
            if not target_host:
                QMessageBox.warning(self, "警告", "TCP 客户端模式需要设置目标地址")
                return
            self.server.set_target(target_host, target_port)

        self.server_thread = threading.Thread(target=self.server.start, daemon=True)
        self.server_thread.start()
        self._update_server_status()

    def _recreate_server(self, protocol):
        """重新创建服务器"""
        # 保存现有从机
        existing_slaves = dict(self.slaves)

        # 停止现有服务器
        if self.server:
            self.server.stop()

        # 创建新服务器
        self.server = ModbusTCPServer(
            host=self.server_ip_input.text(),
            port=self.server_port_input.value(),
            protocol=protocol
        )

        # 重新注册从机
        self.slaves.clear()
        for unit_id, slave in existing_slaves.items():
            self.slaves[unit_id] = slave
            self.server.register_slave(unit_id, slave)

    def _stop_server(self):
        """停止服务器"""
        self.server.stop()
        self._update_server_status()

    def _on_add_slave(self):
        """添加从机"""
        unit_id = self.slave_id_input.value()
        if unit_id in self.slaves:
            QMessageBox.warning(self, "警告", f"从机ID {unit_id} 已存在")
            return

        slave = SlaveSimulator(unit_id=unit_id, name=f"Slave-{unit_id}")
        slave.on_request = self._on_request_received
        self.slaves[unit_id] = slave
        self.server.register_slave(unit_id, slave)

        self._update_slave_combos()
        self._update_slave_table()
        self.logger.info(f"Added slave {unit_id}")

    def _on_remove_slave(self):
        """移除从机"""
        current_row = self.slave_table.currentRow()
        if current_row < 0:
            return

        unit_id_item = self.slave_table.item(current_row, 0)
        if unit_id_item:
            unit_id = int(unit_id_item.text())
            if unit_id in self.slaves:
                del self.slaves[unit_id]
                self.server.unregister_slave(unit_id)
                self._update_slave_combos()
                self._update_slave_table()

    def _on_reset_slave(self):
        """重置从机数据"""
        current_row = self.slave_table.currentRow()
        if current_row < 0:
            return

        unit_id_item = self.slave_table.item(current_row, 0)
        if unit_id_item:
            unit_id = int(unit_id_item.text())
            if unit_id in self.slaves:
                self.slaves[unit_id].data_store.clear_all()
                self.slaves[unit_id].data_store.initialize_default_data()
                self.slaves[unit_id].clear_request_logs()

    def _on_refresh_monitor(self):
        """刷新数据监控"""
        if not self.monitor_slave_combo.currentData():
            return

        unit_id = self.monitor_slave_combo.currentData()
        if unit_id not in self.slaves:
            return

        slave = self.slaves[unit_id]
        data_type = self.monitor_data_type_combo.currentText()
        start_addr = self.monitor_start_addr.value()
        quantity = self.monitor_quantity.value()

        # 读取数据
        if "Holding" in data_type:
            values = slave.data_store.get_holding_registers(start_addr, quantity)
        elif "Input" in data_type:
            values = slave.data_store.get_input_registers(start_addr, quantity)
        elif "Coils" in data_type:
            values = slave.data_store.get_coils(start_addr, quantity)
        else:
            values = slave.data_store.get_discrete_inputs(start_addr, quantity)

        # 更新表格
        self.data_table.setRowCount(quantity)
        for i, value in enumerate(values):
            self.data_table.setItem(i, 0, QTableWidgetItem(str(start_addr + i)))
            self.data_table.setItem(i, 1, QTableWidgetItem(str(value)))
            self.data_table.setItem(i, 2, QTableWidgetItem(""))

    def _on_write_coil(self):
        """写入线圈"""
        if not self.monitor_slave_combo.currentData():
            return

        unit_id = self.monitor_slave_combo.currentData()
        if unit_id not in self.slaves:
            return

        address = self.write_address.value()
        value = self.write_value.text().lower() in ('true', '1', 'on')

        self.slaves[unit_id].data_store.write_single_coil(address, value)
        self._on_refresh_monitor()

    def _on_write_register(self):
        """写入寄存器"""
        if not self.monitor_slave_combo.currentData():
            return

        unit_id = self.monitor_slave_combo.currentData()
        if unit_id not in self.slaves:
            return

        address = self.write_address.value()
        try:
            value = int(self.write_value.text())
            self.slaves[unit_id].data_store.write_single_register(address, value)
            self._on_refresh_monitor()
        except ValueError:
            QMessageBox.warning(self, "错误", "请输入有效的整数值")

    def _on_reg_slave_changed(self):
        """寄存器标签页从机选择改变"""
        self._on_refresh_registers()

    def _on_reg_type_changed(self):
        """寄存器标签页类型改变"""
        self._on_refresh_registers()

    def _on_refresh_registers(self):
        """刷新寄存器表格"""
        if not self.reg_slave_combo.currentData():
            return

        unit_id = self.reg_slave_combo.currentData()
        if unit_id not in self.slaves:
            return

        slave = self.slaves[unit_id]
        data_type = self.reg_type_combo.currentText()
        start_addr = self.reg_start_addr.value()
        count = self.reg_count.value()

        # 读取数据
        if "Holding" in data_type:
            values = slave.data_store.get_holding_registers(start_addr, count)
        elif "Input" in data_type:
            values = slave.data_store.get_input_registers(start_addr, count)
        elif "Coils" in data_type:
            values = slave.data_store.get_coils(start_addr, count)
        else:
            values = slave.data_store.get_discrete_inputs(start_addr, count)

        # 更新表格
        self.reg_table.setRowCount(count)
        for i, value in enumerate(values):
            self.reg_table.setItem(i, 0, QTableWidgetItem(str(start_addr + i)))
            self.reg_table.setItem(i, 1, QTableWidgetItem(str(value)))

    def _on_batch_write_registers(self):
        """批量写入寄存器"""
        if not self.reg_slave_combo.currentData():
            return

        unit_id = self.reg_slave_combo.currentData()
        if unit_id not in self.slaves:
            return

        slave = self.slaves[unit_id]
        data_type = self.reg_type_combo.currentText()
        start_addr = self.reg_start_addr.value()
        preset_text = self.reg_preset_value.text()

        if not preset_text.strip():
            QMessageBox.warning(self, "错误", "请输入预设值")
            return

        # 解析预设值
        try:
            values = [int(v.strip()) for v in preset_text.split(",")]
        except ValueError:
            QMessageBox.warning(self, "错误", "预设值格式错误，请使用逗号分隔的整数")
            return

        # 写入数据
        if "Holding" in data_type:
            slave.data_store.set_holding_registers(start_addr, values)
        elif "Input" in data_type:
            slave.data_store.set_input_registers(start_addr, values)
        elif "Coils" in data_type:
            slave.data_store.set_coils(start_addr, [bool(v) for v in values])
        else:
            slave.data_store.set_discrete_inputs(start_addr, [bool(v) for v in values])

        self._on_refresh_registers()

    def _on_send_read_request(self):
        """发送读请求（模拟测试）"""
        if not self.send_slave_combo.currentData():
            return

        unit_id = self.send_slave_combo.currentData()
        if unit_id not in self.slaves:
            return

        slave = self.slaves[unit_id]
        function_code = self.send_function_code.value()
        start_addr = self.send_start_addr.value()
        quantity = self.send_quantity.value()

        # 记录日志
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        log_msg = f"[{timestamp}] 发送读请求 -> 从机ID:{unit_id} 功能码:{function_code} 地址:{start_addr} 数量:{quantity}"
        
        # 更新日志显示
        self.log_text.append(log_msg)
        self.log_text.append("-" * 50)
        
        # 执行读请求
        try:
            result = slave.process_request(function_code, start_addr, quantity)
            
            # 更新响应显示
            self.response_text.append(f"响应: {result}")
            
            # 更新日志
            self.log_text.append(f"响应: {result}")
            self.log_text.append("-" * 50)
        except Exception as e:
            error_msg = f"请求失败: {str(e)}"
            self.response_text.append(error_msg)
            self.log_text.append(error_msg)
            self.log_text.append("-" * 50)

    def _on_slave_changed(self):
        """从机选择改变"""
        pass

    def _on_clear_logs(self):
        """清空日志"""
        if not self.log_slave_combo.currentData():
            return

        unit_id = self.log_slave_combo.currentData()
        if unit_id in self.slaves:
            self.slaves[unit_id].clear_request_logs()
            self.log_text.clear()

    def _on_delay_changed(self):
        """延迟设置改变"""
        if not self.monitor_slave_combo.currentData():
            return

        unit_id = self.monitor_slave_combo.currentData()
        if unit_id not in self.slaves:
            return

        slave = self.slaves[unit_id]
        slave.response_control.fixed_delay = self.fixed_delay_input.value()
        error_prob = self.error_prob_input.value() / 100.0
        slave.response_control.error_probability = error_prob

        # 解析错误类型
        error_type_map = {
            0: ErrorType.NONE,
            1: ErrorType.ILLEGAL_FUNCTION,
            2: ErrorType.ILLEGAL_DATA_ADDRESS,
            3: ErrorType.ILLEGAL_DATA_VALUE,
            4: ErrorType.SERVER_FAILURE,
            5: ErrorType.RANDOM_ERROR,
        }
        slave.response_control.error_type = error_type_map.get(
            self.error_type_combo.currentIndex(), ErrorType.NONE
        )

    def _on_request_received(self, function_code: int, params: dict):
        """请求接收回调"""
        self.logger.info(f"Request: {function_code}, params: {params}")

    def _update_slave_table(self):
        """更新从机表格"""
        self.slave_table.setRowCount(len(self.slaves))
        for row, (unit_id, slave) in enumerate(sorted(self.slaves.items())):
            status = "运行中" if self.server and self.server.running else "已停止"
            request_count = len(slave.get_request_logs())

            self.slave_table.setItem(row, 0, QTableWidgetItem(str(unit_id)))
            self.slave_table.setItem(row, 1, QTableWidgetItem(slave.name))
            self.slave_table.setItem(row, 2, QTableWidgetItem(status))
            self.slave_table.setItem(row, 3, QTableWidgetItem(str(request_count)))

            # 操作按钮
            edit_btn = QPushButton("编辑")
            self.slave_table.setCellWidget(row, 4, edit_btn)

    def _on_load_config(self):
        """加载配置"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "加载配置", "", "JSON Files (*.json)"
        )
        if file_path:
            self.settings = Settings(file_path)
            self.server_ip_input.setText(self.settings.server.host)
            self.server_port_input.setValue(self.settings.server.port)
            QMessageBox.information(self, "成功", "配置已加载")

    def _on_save_config(self):
        """保存配置"""
        # 更新配置
        self.settings.server.host = self.server_ip_input.text()
        self.settings.server.port = self.server_port_input.value()

        file_path, _ = QFileDialog.getSaveFileName(
            self, "保存配置", "", "JSON Files (*.json)"
        )
        if file_path:
            self.settings.save(file_path)
            QMessageBox.information(self, "成功", "配置已保存")

    def _on_about(self):
        """关于"""
        QMessageBox.about(
            self,
            "关于",
            "Modbus TCP 从机模拟器 v1.0\n\n"
            "用于测试 Modbus TCP 协议通信的模拟器。\n\n"
            "支持:\n"
            "- 读写线圈/寄存器\n"
            "- 响应延迟模拟\n"
            "- 错误注入测试"
        )

    def _on_client_connect(self):
        """客户端连接到服务器"""
        host = self.client_host_input.text().strip()
        port = self.client_port_input.value()
        unit_id = self.client_unit_id_input.value()
        
        if not host:
            self._client_log("错误: 请输入服务器地址")
            return
        
        from network import ModbusTCPClient
        
        try:
            self.modbus_client = ModbusTCPClient(host, port, unit_id)
            
            # 设置回调函数
            self.modbus_client.on_connect = self._client_on_connect
            self.modbus_client.on_disconnect = self._client_on_disconnect
            self.modbus_client.on_request_sent = self._client_on_request_sent
            self.modbus_client.on_response_received = self._client_on_response_received
            self.modbus_client.on_error = self._client_on_error
            
            # 尝试连接
            if self.modbus_client.connect():
                self._client_log(f"正在连接到 {host}:{port}...")
            else:
                self._client_log(f"连接失败: {host}:{port}")
                self.modbus_client = None
                
        except Exception as e:
            self._client_log(f"连接错误: {e}")
            self.modbus_client = None
    
    def _on_client_disconnect(self):
        """客户端断开连接"""
        if self.modbus_client:
            self.modbus_client.disconnect()
            self.modbus_client = None
    
    def _on_client_send_read_request(self):
        """发送读请求"""
        if not self.modbus_client or not self.client_connected:
            self._client_log("错误: 未连接到服务器")
            return
        
        function_code = self.client_function_code.value()
        start_addr = self.client_start_addr.value()
        quantity = self.client_quantity.value()
        
        # 检查功能码是否为读操作
        read_function_codes = [1, 2, 3, 4]  # 读线圈、读离散输入、读保持寄存器、读输入寄存器
        if function_code not in read_function_codes:
            self._client_log("错误: 请选择读操作功能码 (1, 2, 3, 4)")
            return
        
        params = {
            "start_address": start_addr,
            "quantity": quantity
        }
        
        self._client_log(f"发送读请求: 功能码={function_code}, 起始地址={start_addr}, 数量={quantity}")
        
        # 发送请求
        response = self.modbus_client.send_request(function_code, params)
        if response:
            if "error" in response:
                self._client_log(f"响应错误: {response['error']}")
            else:
                self._client_display_response(response)
        else:
            self._client_log("未收到响应")
    
    def _on_client_send_write_single_request(self):
        """发送单个写请求"""
        if not self.modbus_client or not self.client_connected:
            self._client_log("错误: 未连接到服务器")
            return
        
        function_code = self.client_function_code.value()
        address = self.client_start_addr.value()
        value_text = self.client_write_value.text().strip()
        
        # 检查功能码是否为单写操作
        single_write_function_codes = [5, 6]  # 写单个线圈、写单个寄存器
        if function_code not in single_write_function_codes:
            self._client_log("错误: 请选择单写操作功能码 (5, 6)")
            return
        
        if not value_text:
            self._client_log("错误: 请输入写入值")
            return
        
        try:
            if function_code == 5:  # 写线圈
                value = value_text.lower() in ('true', '1', 'on')
            else:  # 写寄存器
                value = int(value_text)
        except ValueError:
            self._client_log("错误: 无效的值")
            return
        
        params = {
            "address": address,
            "value": value
        }
        
        self._client_log(f"发送单写请求: 功能码={function_code}, 地址={address}, 值={value}")
        
        # 发送请求
        response = self.modbus_client.send_request(function_code, params)
        if response:
            if "error" in response:
                self._client_log(f"响应错误: {response['error']}")
            else:
                self._client_display_response(response)
        else:
            self._client_log("未收到响应")
    
    def _on_client_send_write_multiple_request(self):
        """发送批量写请求"""
        if not self.modbus_client or not self.client_connected:
            self._client_log("错误: 未连接到服务器")
            return
        
        function_code = self.client_function_code.value()
        start_addr = self.client_start_addr.value()
        value_text = self.client_write_value.text().strip()
        
        # 检查功能码是否为多写操作
        multiple_write_function_codes = [15, 16]  # 写多个线圈、写多个寄存器
        if function_code not in multiple_write_function_codes:
            self._client_log("错误: 请选择多写操作功能码 (15, 16)")
            return
        
        if not value_text:
            self._client_log("错误: 请输入写入值")
            return
        
        try:
            values = [v.strip() for v in value_text.split(',')]
            if function_code == 15:  # 写多个线圈
                values = [v.lower() in ('true', '1', 'on') for v in values]
            else:  # 写多个寄存器
                values = [int(v) for v in values]
        except ValueError:
            self._client_log("错误: 无效的值格式")
            return
        
        params = {
            "start_address": start_addr,
            "values": values
        }
        
        self._client_log(f"发送批量写请求: 功能码={function_code}, 起始地址={start_addr}, 值数量={len(values)}")
        
        # 发送请求
        response = self.modbus_client.send_request(function_code, params)
        if response:
            if "error" in response:
                self._client_log(f"响应错误: {response['error']}")
            else:
                self._client_display_response(response)
        else:
            self._client_log("未收到响应")
    
    def _on_client_clear_log(self):
        """清空客户端日志"""
        self.client_log_text.clear()
        self.client_resp_text.clear()
    
    def _client_on_connect(self):
        """客户端连接成功回调"""
        self.client_connected = True
        self.client_connect_btn.setEnabled(False)
        self.client_disconnect_btn.setEnabled(True)
        self._client_log(f"已连接到 {self.modbus_client.host}:{self.modbus_client.port}")
    
    def _client_on_disconnect(self):
        """客户端断开连接回调"""
        self.client_connected = False
        self.client_connect_btn.setEnabled(True)
        self.client_disconnect_btn.setEnabled(False)
        self._client_log("已断开连接")
    
    def _client_on_request_sent(self, function_code, params):
        """请求发送成功回调"""
        func_name = {
            1: "读线圈",
            2: "读离散输入",
            3: "读保持寄存器",
            4: "读输入寄存器",
            5: "写单个线圈",
            6: "写单个寄存器",
            15: "写多个线圈",
            16: "写多个寄存器"
        }.get(function_code, f"功能码 {function_code}")
        
        log_msg = f"发送请求: {func_name}"
        if "start_address" in params:
            log_msg += f", 起始地址={params['start_address']}"
        if "address" in params:
            log_msg += f", 地址={params['address']}"
        if "quantity" in params:
            log_msg += f", 数量={params['quantity']}"
        if "value" in params:
            log_msg += f", 值={params['value']}"
        if "values" in params:
            log_msg += f", 值数量={len(params['values'])}"
        
        self._client_log(log_msg)
    
    def _client_on_response_received(self, function_code, params, response_data):
        """收到响应回调"""
        self._client_log("收到响应")
        self._client_display_response(response_data)
    
    def _client_on_error(self, error_msg):
        """客户端错误回调"""
        self._client_log(f"错误: {error_msg}")
    
    def _on_client_function_code_changed(self, function_code):
        """功能码变化事件处理"""
        # 写操作功能码: 5(写单个线圈), 6(写单个寄存器), 15(写多个线圈), 16(写多个寄存器)
        write_function_codes = [5, 6, 15, 16]
        
        if function_code in write_function_codes:
            self.client_write_value.setReadOnly(False)
            # 根据功能码调整提示信息
            if function_code in [5, 6]:  # 单写
                self.client_write_value.setPlaceholderText("输入单个值")
            else:  # 多写
                self.client_write_value.setPlaceholderText("输入逗号分隔的值")
        else:
            self.client_write_value.setReadOnly(True)
            self.client_write_value.setPlaceholderText("读操作无需输入值")
    
    def _client_log(self, message):
        """记录客户端日志"""
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.client_log_text.append(f"[{timestamp}] {message}")
        
        # 滚动到最后
        from PySide6.QtGui import QTextCursor
        cursor = self.client_log_text.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.client_log_text.setTextCursor(cursor)
    
    def _client_display_response(self, response_data):
        """显示响应结果"""
        import json
        self.client_resp_text.setPlainText(json.dumps(response_data, indent=2, ensure_ascii=False))
        
        # 滚动到顶部
        from PySide6.QtGui import QTextCursor
        cursor = self.client_resp_text.textCursor()
        cursor.movePosition(QTextCursor.Start)
        self.client_resp_text.setTextCursor(cursor)
    
    def closeEvent(self, event):
        """关闭事件"""
        if self.server and self.server.running:
            self.server.stop()
        
        # 断开客户端连接
        if self.modbus_client:
            self.modbus_client.disconnect()
            
        event.accept()
