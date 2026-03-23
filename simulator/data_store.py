"""数据存储模块 - 模拟 Modbus 从机的数据存储"""

from typing import List, Optional, Dict
import threading


class DataStore:
    """
    Modbus 数据存储

    管理线圈、离散输入、保持寄存器、输入寄存器
    地址范围: 0-65535
    """

    # 地址空间大小
    MAX_ADDRESS = 65536

    def __init__(self):
        # 线圈 (Read/Write)
        self._coils: Dict[int, bool] = {}
        # 离散输入 (Read Only)
        self._discrete_inputs: Dict[int, bool] = {}
        # 保持寄存器 (Read/Write)
        self._holding_registers: Dict[int, int] = {}
        # 输入寄存器 (Read Only)
        self._input_registers: Dict[int, int] = {}
        self._lock = threading.RLock()

    def get_coils(self, start_address: int, quantity: int) -> List[bool]:
        """读取线圈"""
        with self._lock:
            return [self._coils.get(start_address + i, False) for i in range(quantity)]

    def set_coils(self, start_address: int, values: List[bool]):
        """设置线圈"""
        with self._lock:
            for i, value in enumerate(values):
                self._coils[start_address + i] = bool(value)

    def get_discrete_inputs(self, start_address: int, quantity: int) -> List[bool]:
        """读取离散输入"""
        with self._lock:
            return [self._discrete_inputs.get(start_address + i, False) for i in range(quantity)]

    def set_discrete_inputs(self, start_address: int, values: List[bool]):
        """设置离散输入"""
        with self._lock:
            for i, value in enumerate(values):
                self._discrete_inputs[start_address + i] = bool(value)

    def get_holding_registers(self, start_address: int, quantity: int) -> List[int]:
        """读取保持寄存器"""
        with self._lock:
            return [self._holding_registers.get(start_address + i, 0) for i in range(quantity)]

    def set_holding_registers(self, start_address: int, values: List[int]):
        """设置保持寄存器"""
        with self._lock:
            for i, value in enumerate(values):
                self._holding_registers[start_address + i] = value & 0xFFFF

    def get_input_registers(self, start_address: int, quantity: int) -> List[int]:
        """读取输入寄存器"""
        with self._lock:
            return [self._input_registers.get(start_address + i, 0) for i in range(quantity)]

    def set_input_registers(self, start_address: int, values: List[int]):
        """设置输入寄存器"""
        with self._lock:
            for i, value in enumerate(values):
                self._input_registers[start_address + i] = value & 0xFFFF

    def write_single_coil(self, address: int, value: bool):
        """写单个线圈"""
        with self._lock:
            self._coils[address] = bool(value)

    def write_single_register(self, address: int, value: int):
        """写单个寄存器"""
        with self._lock:
            self._holding_registers[address] = value & 0xFFFF

    def clear_all(self):
        """清空所有数据"""
        with self._lock:
            self._coils.clear()
            self._discrete_inputs.clear()
            self._holding_registers.clear()
            self._input_registers.clear()

    def get_all_data(self) -> dict:
        """获取所有数据"""
        with self._lock:
            return {
                "coils": dict(self._coils),
                "discrete_inputs": dict(self._discrete_inputs),
                "holding_registers": dict(self._holding_registers),
                "input_registers": dict(self._input_registers),
            }

    def load_data(self, data: dict):
        """加载数据"""
        with self._lock:
            self._coils = data.get("coils", {})
            self._discrete_inputs = data.get("discrete_inputs", {})
            self._holding_registers = data.get("holding_registers", {})
            self._input_registers = data.get("input_registers", {})

    def initialize_default_data(self, coils_count: int = 100,
                                  discrete_inputs_count: int = 100,
                                  holding_registers_count: int = 100,
                                  input_registers_count: int = 100):
        """
        初始化默认数据

        Args:
            coils_count: 线圈数量
            discrete_inputs_count: 离散输入数量
            holding_registers_count: 保持寄存器数量
            input_registers_count: 输入寄存器数量
        """
        with self._lock:
            # 初始化线圈为 False
            for i in range(coils_count):
                self._coils[i] = False

            # 初始化离散输入
            for i in range(discrete_inputs_count):
                self._discrete_inputs[i] = False

            # 初始化保持寄存器为递增值
            for i in range(holding_registers_count):
                self._holding_registers[i] = i % 65536

            # 初始化输入寄存器为递增值
            for i in range(input_registers_count):
                self._input_registers[i] = (i * 10) % 65536
