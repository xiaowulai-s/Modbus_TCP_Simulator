"""从机模拟器"""

import logging
import time
from typing import Optional, Callable, List, Dict, Any
from datetime import datetime

from core.modbus_core import ModbusCore
from core.function_codes import FunctionCode
from core.exceptions import (
    ModbusException,
    IllegalDataAddressException,
    IllegalDataValueException,
)
from .data_store import DataStore
from .response_control import ResponseControl, ErrorType

logger = logging.getLogger(__name__)


class RequestLog:
    """请求日志"""
    def __init__(self, timestamp: datetime, function_code: int,
                 address: int, quantity: int, raw_pdu: bytes):
        self.timestamp = timestamp
        self.function_code = function_code
        self.function_name = FunctionCode.get_name(function_code)
        self.address = address
        self.quantity = quantity
        self.raw_pdu = raw_pdu


class SlaveSimulator:
    """
    从机模拟器

    模拟一个 Modbus TCP 从机设备
    """

    def __init__(self, unit_id: int = 1, name: str = ""):
        """
        初始化从机模拟器

        Args:
            unit_id: 从机ID (1-247)
            name: 从机名称
        """
        if unit_id < 1 or unit_id > 247:
            raise ValueError(f"Unit ID must be 1-247, got {unit_id}")

        self.unit_id = unit_id
        self.name = name or f"Slave-{unit_id}"
        self.data_store = DataStore()
        self.response_control = ResponseControl()
        self._request_logs: List[RequestLog] = []
        self._max_logs = 1000
        self._lock = None  # Will be initialized lazily

        # 初始化默认数据
        self.data_store.initialize_default_data()

        # 回调函数
        self.on_request: Optional[Callable] = None
        self.on_response: Optional[Callable] = None
        self.on_data_change: Optional[Callable] = None

    @property
    def lock(self):
        """延迟初始化锁"""
        if self._lock is None:
            import threading
            self._lock = threading.RLock()
        return self._lock

    def process_request(self, pdu: bytes) -> Optional[bytes]:
        """
        处理 Modbus 请求

        Args:
            pdu: 请求 PDU

        Returns:
            响应 PDU
        """
        if not pdu:
            return None

        # 应用响应延迟
        self.response_control.apply_delay()

        # 检查是否注入错误
        if self.response_control.should_inject_error():
            error_type = self.response_control.get_error_type()
            return self._create_error_response(pdu[0], error_type)

        try:
            # 解码请求
            function_code, params = ModbusCore.decode_request(pdu)

            # 记录请求
            self._log_request(function_code, params, pdu)

            # 调用请求回调
            if self.on_request:
                self.on_request(function_code, params)

            # 处理请求
            response = self._handle_request(function_code, params)

            # 调用响应回调
            if self.on_response:
                self.on_response(function_code, params, response)

            return response

        except ModbusException as e:
            logger.warning(f"Modbus exception: {e.message}")
            return ModbusCore.create_error_response(pdu[0], e)
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            return ModbusCore.create_error_response(
                pdu[0],
                ModbusException(f"Internal error: {e}", 0x04)
            )

    def _handle_request(self, function_code: int, params: dict) -> bytes:
        """处理请求并生成响应"""
        if function_code == FunctionCode.READ_COILS:
            return self._read_coils(params)
        elif function_code == FunctionCode.READ_DISCRETE_INPUTS:
            return self._read_discrete_inputs(params)
        elif function_code == FunctionCode.READ_HOLDING_REGISTERS:
            return self._read_holding_registers(params)
        elif function_code == FunctionCode.READ_INPUT_REGISTERS:
            return self._read_input_registers(params)
        elif function_code == FunctionCode.WRITE_SINGLE_COIL:
            return self._write_single_coil(params)
        elif function_code == FunctionCode.WRITE_SINGLE_REGISTER:
            return self._write_single_register(params)
        elif function_code == FunctionCode.WRITE_MULTIPLE_COILS:
            return self._write_multiple_coils(params)
        elif function_code == FunctionCode.WRITE_MULTIPLE_REGISTERS:
            return self._write_multiple_registers(params)
        else:
            raise IllegalDataAddressException(f"Unsupported function: 0x{function_code:02X}")

    def _read_coils(self, params: dict) -> bytes:
        """读线圈"""
        start_address = params["start_address"]
        quantity = params["quantity"]

        # 检查地址范围
        if start_address + quantity > DataStore.MAX_ADDRESS:
            raise IllegalDataAddressException("Address out of range")

        values = self.data_store.get_coils(start_address, quantity)
        return bytes([FunctionCode.READ_COILS]) + ModbusCore.encode_read_coils_response(values)

    def _read_discrete_inputs(self, params: dict) -> bytes:
        """读离散输入"""
        start_address = params["start_address"]
        quantity = params["quantity"]

        if start_address + quantity > DataStore.MAX_ADDRESS:
            raise IllegalDataAddressException("Address out of range")

        values = self.data_store.get_discrete_inputs(start_address, quantity)
        return bytes([FunctionCode.READ_DISCRETE_INPUTS]) + ModbusCore.encode_read_discrete_inputs_response(values)

    def _read_holding_registers(self, params: dict) -> bytes:
        """读保持寄存器"""
        start_address = params["start_address"]
        quantity = params["quantity"]

        if start_address + quantity > DataStore.MAX_ADDRESS:
            raise IllegalDataAddressException("Address out of range")

        values = self.data_store.get_holding_registers(start_address, quantity)
        return bytes([FunctionCode.READ_HOLDING_REGISTERS]) + ModbusCore.encode_read_holding_registers_response(values)

    def _read_input_registers(self, params: dict) -> bytes:
        """读输入寄存器"""
        start_address = params["start_address"]
        quantity = params["quantity"]

        if start_address + quantity > DataStore.MAX_ADDRESS:
            raise IllegalDataAddressException("Address out of range")

        values = self.data_store.get_input_registers(start_address, quantity)
        return bytes([FunctionCode.READ_INPUT_REGISTERS]) + ModbusCore.encode_read_input_registers_response(values)

    def _write_single_coil(self, params: dict) -> bytes:
        """写单个线圈"""
        address = params["address"]
        value = params["value"]

        if address >= DataStore.MAX_ADDRESS:
            raise IllegalDataAddressException("Address out of range")

        self.data_store.write_single_coil(address, value)
        self._notify_data_change("coils", address, value)

        return ModbusCore.encode_write_single_coil_response(address, value)

    def _write_single_register(self, params: dict) -> bytes:
        """写单个寄存器"""
        address = params["address"]
        value = params["value"]

        if address >= DataStore.MAX_ADDRESS:
            raise IllegalDataAddressException("Address out of range")

        self.data_store.write_single_register(address, value)
        self._notify_data_change("holding_registers", address, value)

        return ModbusCore.encode_write_single_register_response(address, value)

    def _write_multiple_coils(self, params: dict) -> bytes:
        """写多个线圈"""
        start_address = params["start_address"]
        quantity = params["quantity"]
        values = params["values"]

        if start_address + quantity > DataStore.MAX_ADDRESS:
            raise IllegalDataAddressException("Address out of range")

        self.data_store.set_coils(start_address, values)
        self._notify_data_change("coils", start_address, values)

        return ModbusCore.encode_write_multiple_coils_response(start_address, quantity)

    def _write_multiple_registers(self, params: dict) -> bytes:
        """写多个寄存器"""
        start_address = params["start_address"]
        quantity = params["quantity"]
        values = params["values"]

        if start_address + quantity > DataStore.MAX_ADDRESS:
            raise IllegalDataAddressException("Address out of range")

        self.data_store.set_holding_registers(start_address, values)
        self._notify_data_change("holding_registers", start_address, values)

        return ModbusCore.encode_write_multiple_registers_response(start_address, quantity)

    def _create_error_response(self, function_code: int, error_type: ErrorType) -> bytes:
        """创建错误响应"""
        error_map = {
            ErrorType.ILLEGAL_FUNCTION: 0x01,
            ErrorType.ILLEGAL_DATA_ADDRESS: 0x02,
            ErrorType.ILLEGAL_DATA_VALUE: 0x03,
            ErrorType.SERVER_FAILURE: 0x04,
        }
        exception_code = error_map.get(error_type, 0x04)
        return bytes([function_code | 0x80, exception_code])

    def _log_request(self, function_code: int, params: dict, raw_pdu: bytes):
        """记录请求"""
        with self.lock:
            address = params.get("start_address", params.get("address", 0))
            quantity = params.get("quantity", 1)

            log = RequestLog(
                timestamp=datetime.now(),
                function_code=function_code,
                address=address,
                quantity=quantity,
                raw_pdu=raw_pdu
            )
            self._request_logs.append(log)

            # 限制日志数量
            if len(self._request_logs) > self._max_logs:
                self._request_logs = self._request_logs[-self._max_logs:]

    def _notify_data_change(self, data_type: str, address: int, value: Any):
        """通知数据变化"""
        if self.on_data_change:
            self.on_data_change(data_type, address, value)

    def get_request_logs(self, limit: int = 100) -> List[RequestLog]:
        """获取请求日志"""
        with self.lock:
            return self._request_logs[-limit:]

    def clear_request_logs(self):
        """清空请求日志"""
        with self.lock:
            self._request_logs.clear()

    def get_status(self) -> Dict[str, Any]:
        """获取从机状态"""
        return {
            "unit_id": self.unit_id,
            "name": self.name,
            "enabled": True,
            "request_count": len(self._request_logs),
        }
