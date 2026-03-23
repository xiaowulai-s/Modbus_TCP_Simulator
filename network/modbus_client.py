"""Modbus TCP 客户端实现

主动发送 Modbus TCP 请求的客户端，用于测试服务器通信功能
"""

import socket
import struct
import logging
import threading
from typing import Optional, Dict, Callable
from datetime import datetime

from core.modbus_core import ModbusCore
from core.function_codes import FunctionCode
from core.exceptions import ModbusException

logger = logging.getLogger(__name__)


class ModbusTCPClient:
    """
    Modbus TCP 客户端
    
    主动发送 Modbus 请求并接收响应
    """
    
    # Modbus TCP 报文头长度
    MBAP_HEADER_LENGTH = 7
    
    def __init__(self, host: str, port: int = 502, unit_id: int = 1):
        """
        初始化 Modbus TCP 客户端
        
        Args:
            host: 服务器地址
            port: 服务器端口
            unit_id: 从机ID (1-247)
        """
        self.host = host
        self.port = port
        self.unit_id = unit_id
        self.socket: Optional[socket.socket] = None
        self.running = False
        self._lock = threading.RLock()
        self._transaction_id = 0
        
        # 回调函数
        self.on_connect: Optional[Callable] = None
        self.on_disconnect: Optional[Callable] = None
        self.on_request_sent: Optional[Callable] = None
        self.on_response_received: Optional[Callable] = None
        self.on_error: Optional[Callable] = None
    
    def connect(self) -> bool:
        """
        连接到 Modbus TCP 服务器
        
        Returns:
            bool: 连接成功返回 True，否则返回 False
        """
        with self._lock:
            try:
                if self.socket:
                    self.disconnect()
                
                self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self.socket.settimeout(5.0)
                self.socket.connect((self.host, self.port))
                self.running = True
                logger.info(f"Connected to Modbus server {self.host}:{self.port}")
                
                if self.on_connect:
                    self.on_connect()
                
                return True
            except Exception as e:
                logger.error(f"Failed to connect to {self.host}:{self.port}: {e}")
                self.socket = None
                if self.on_error:
                    self.on_error(f"Connection failed: {e}")
                return False
    
    def disconnect(self):
        """
        断开与服务器的连接
        """
        with self._lock:
            if self.socket:
                try:
                    self.socket.close()
                    logger.info(f"Disconnected from {self.host}:{self.port}")
                except Exception as e:
                    logger.error(f"Error closing socket: {e}")
                finally:
                    self.socket = None
                    self.running = False
                    
                    if self.on_disconnect:
                        self.on_disconnect()
    
    def _next_transaction_id(self) -> int:
        """
        获取下一个事务ID
        
        Returns:
            int: 事务ID
        """
        with self._lock:
            self._transaction_id = (self._transaction_id + 1) % 65536
            return self._transaction_id
    
    def send_request(self, function_code: int, params: Dict) -> Optional[Dict]:
        """
        发送 Modbus 请求
        
        Args:
            function_code: 功能码
            params: 请求参数
            
        Returns:
            Dict: 响应结果，失败返回 None
        """
        if not self.socket or not self.running:
            if not self.connect():
                return None
        
        try:
            # 生成 PDU
            pdu = self._create_pdu(function_code, params)
            if not pdu:
                return None
            
            # 生成 MBAP 头
            transaction_id = self._next_transaction_id()
            protocol_id = 0x0000  # Modbus TCP
            length = 2 + len(pdu)  # 1 byte unit_id + pdu length
            
            mbap_header = struct.pack(">HHHB", transaction_id, protocol_id, length, self.unit_id)
            
            # 发送完整报文
            message = mbap_header + pdu
            self.socket.sendall(message)
            
            logger.debug(f"Sent request: transaction_id={transaction_id}, unit_id={self.unit_id}, pdu={pdu.hex()}")
            
            if self.on_request_sent:
                self.on_request_sent(function_code, params)
            
            # 接收响应
            response = self._receive_response()
            if not response:
                return None
            
            # 解析响应
            response_data = self._parse_response(response, function_code)
            
            if self.on_response_received:
                self.on_response_received(function_code, params, response_data)
            
            return response_data
            
        except Exception as e:
            logger.error(f"Error sending request: {e}")
            if self.on_error:
                self.on_error(f"Request failed: {e}")
            self.disconnect()
            return None
    
    def _create_pdu(self, function_code: int, params: Dict) -> Optional[bytes]:
        """
        创建 PDU (Protocol Data Unit)
        
        Args:
            function_code: 功能码
            params: 请求参数
            
        Returns:
            bytes: PDU 数据，失败返回 None
        """
        try:
            if function_code == FunctionCode.READ_COILS:
                return self._create_read_bits_pdu(function_code, params)
            elif function_code == FunctionCode.READ_DISCRETE_INPUTS:
                return self._create_read_bits_pdu(function_code, params)
            elif function_code == FunctionCode.READ_HOLDING_REGISTERS:
                return self._create_read_registers_pdu(function_code, params)
            elif function_code == FunctionCode.READ_INPUT_REGISTERS:
                return self._create_read_registers_pdu(function_code, params)
            elif function_code == FunctionCode.WRITE_SINGLE_COIL:
                return self._create_write_single_coil_pdu(params)
            elif function_code == FunctionCode.WRITE_SINGLE_REGISTER:
                return self._create_write_single_register_pdu(params)
            elif function_code == FunctionCode.WRITE_MULTIPLE_COILS:
                return self._create_write_multiple_coils_pdu(params)
            elif function_code == FunctionCode.WRITE_MULTIPLE_REGISTERS:
                return self._create_write_multiple_registers_pdu(params)
            else:
                logger.error(f"Unsupported function code: {function_code}")
                return None
        except Exception as e:
            logger.error(f"Error creating PDU: {e}")
            return None
    
    def _create_read_bits_pdu(self, function_code: int, params: Dict) -> bytes:
        """
        创建读位操作 PDU
        
        Args:
            function_code: 功能码
            params: 请求参数 (start_address, quantity)
            
        Returns:
            bytes: PDU 数据
        """
        start_address = params.get("start_address", 0)
        quantity = params.get("quantity", 1)
        return struct.pack(">BHH", function_code, start_address, quantity)
    
    def _create_read_registers_pdu(self, function_code: int, params: Dict) -> bytes:
        """
        创建读寄存器操作 PDU
        
        Args:
            function_code: 功能码
            params: 请求参数 (start_address, quantity)
            
        Returns:
            bytes: PDU 数据
        """
        start_address = params.get("start_address", 0)
        quantity = params.get("quantity", 1)
        return struct.pack(">BHH", function_code, start_address, quantity)
    
    def _create_write_single_coil_pdu(self, params: Dict) -> bytes:
        """
        创建写单个线圈 PDU
        
        Args:
            params: 请求参数 (address, value)
            
        Returns:
            bytes: PDU 数据
        """
        address = params.get("address", 0)
        value = params.get("value", False)
        coil_value = 0xFF00 if value else 0x0000
        return struct.pack(">BHH", FunctionCode.WRITE_SINGLE_COIL, address, coil_value)
    
    def _create_write_single_register_pdu(self, params: Dict) -> bytes:
        """
        创建写单个寄存器 PDU
        
        Args:
            params: 请求参数 (address, value)
            
        Returns:
            bytes: PDU 数据
        """
        address = params.get("address", 0)
        value = params.get("value", 0)
        return struct.pack(">BHH", FunctionCode.WRITE_SINGLE_REGISTER, address, value)
    
    def _create_write_multiple_coils_pdu(self, params: Dict) -> bytes:
        """
        创建写多个线圈 PDU
        
        Args:
            params: 请求参数 (start_address, values)
            
        Returns:
            bytes: PDU 数据
        """
        start_address = params.get("start_address", 0)
        values = params.get("values", [])
        quantity = len(values)
        
        byte_count = (quantity + 7) // 8
        coil_data = bytes(byte_count)
        
        # 将线圈值转换为字节
        for i, value in enumerate(values):
            byte_index = i // 8
            bit_index = i % 8
            if value:
                coil_data = coil_data[:byte_index] + bytes([coil_data[byte_index] | (1 << bit_index)]) + coil_data[byte_index + 1:]
        
        return struct.pack(">BHHB", FunctionCode.WRITE_MULTIPLE_COILS, start_address, quantity, byte_count) + coil_data
    
    def _create_write_multiple_registers_pdu(self, params: Dict) -> bytes:
        """
        创建写多个寄存器 PDU
        
        Args:
            params: 请求参数 (start_address, values)
            
        Returns:
            bytes: PDU 数据
        """
        start_address = params.get("start_address", 0)
        values = params.get("values", [])
        quantity = len(values)
        byte_count = quantity * 2
        
        pdu = struct.pack(">BHHB", FunctionCode.WRITE_MULTIPLE_REGISTERS, start_address, quantity, byte_count)
        
        # 添加寄存器值
        for value in values:
            pdu += struct.pack(">H", value)
        
        return pdu
    
    def _receive_response(self) -> Optional[bytes]:
        """
        接收响应数据
        
        Returns:
            bytes: 完整响应数据，失败返回 None
        """
        try:
            # 读取 MBAP 头
            mbap_header = self._recv_exact(7)
            if not mbap_header:
                return None
            
            transaction_id, protocol_id, length = struct.unpack(">HHH", mbap_header[:6])
            unit_id = mbap_header[6]
            
            # 读取 PDU
            pdu_length = length - 1  # 减去 unit_id 长度
            pdu = self._recv_exact(pdu_length)
            if not pdu:
                return None
            
            logger.debug(f"Received response: transaction_id={transaction_id}, unit_id={unit_id}, pdu={pdu.hex()}")
            
            return mbap_header + pdu
            
        except Exception as e:
            logger.error(f"Error receiving response: {e}")
            return None
    
    def _recv_exact(self, length: int) -> Optional[bytes]:
        """
        接收指定长度的数据
        
        Args:
            length: 数据长度
            
        Returns:
            bytes: 接收的数据，失败返回 None
        """
        data = b''
        while len(data) < length:
            try:
                chunk = self.socket.recv(length - len(data))
                if not chunk:
                    logger.warning("Connection closed by remote")
                    return None
                data += chunk
            except socket.timeout:
                logger.warning("Socket timeout")
                return None
            except Exception as e:
                logger.error(f"Error receiving data: {e}")
                return None
        return data
    
    def _parse_response(self, response: bytes, function_code: int) -> Optional[Dict]:
        """
        解析响应数据
        
        Args:
            response: 完整响应数据
            function_code: 请求功能码
            
        Returns:
            Dict: 解析后的响应数据
        """
        try:
            # 跳过 MBAP 头，解析 PDU
            pdu = response[self.MBAP_HEADER_LENGTH:]
            
            if len(pdu) < 1:
                return None
            
            response_function_code = pdu[0]
            
            # 检查是否为错误响应
            if response_function_code & 0x80:
                exception_code = pdu[1]
                error_map = {
                    0x01: "Illegal Function",
                    0x02: "Illegal Data Address",
                    0x03: "Illegal Data Value",
                    0x04: "Server Failure",
                    0x05: "Acknowledge",
                    0x06: "Server Busy",
                }
                error_message = error_map.get(exception_code, f"Unknown Error (0x{exception_code:02X})")
                logger.warning(f"Error response: {error_message}")
                return {"error": error_message, "exception_code": exception_code}
            
            # 正常响应
            if response_function_code != function_code:
                logger.warning(f"Function code mismatch: expected {function_code}, got {response_function_code}")
                return None
            
            # 解析数据
            if function_code == FunctionCode.READ_COILS:
                return self._parse_read_coils_response(pdu)
            elif function_code == FunctionCode.READ_DISCRETE_INPUTS:
                return self._parse_read_discrete_inputs_response(pdu)
            elif function_code == FunctionCode.READ_HOLDING_REGISTERS:
                return self._parse_read_holding_registers_response(pdu)
            elif function_code == FunctionCode.READ_INPUT_REGISTERS:
                return self._parse_read_input_registers_response(pdu)
            elif function_code == FunctionCode.WRITE_SINGLE_COIL:
                return self._parse_write_single_coil_response(pdu)
            elif function_code == FunctionCode.WRITE_SINGLE_REGISTER:
                return self._parse_write_single_register_response(pdu)
            elif function_code == FunctionCode.WRITE_MULTIPLE_COILS:
                return self._parse_write_multiple_coils_response(pdu)
            elif function_code == FunctionCode.WRITE_MULTIPLE_REGISTERS:
                return self._parse_write_multiple_registers_response(pdu)
            else:
                return {"raw_data": pdu[1:]}
                
        except Exception as e:
            logger.error(f"Error parsing response: {e}")
            return None
    
    def _parse_read_coils_response(self, pdu: bytes) -> Dict:
        """
        解析读线圈响应
        """
        if len(pdu) < 2:
            return {"error": "Invalid response length"}
        
        byte_count = pdu[1]
        if len(pdu) < 2 + byte_count:
            return {"error": "Response data too short"}
        
        data = pdu[2:2 + byte_count]
        values = []
        
        for byte in data:
            for bit in range(8):
                values.append((byte >> bit) & 1)
        
        return {"values": values, "byte_count": byte_count}
    
    def _parse_read_discrete_inputs_response(self, pdu: bytes) -> Dict:
        """
        解析读离散输入响应
        """
        return self._parse_read_coils_response(pdu)
    
    def _parse_read_holding_registers_response(self, pdu: bytes) -> Dict:
        """
        解析读保持寄存器响应
        """
        if len(pdu) < 2:
            return {"error": "Invalid response length"}
        
        byte_count = pdu[1]
        if len(pdu) < 2 + byte_count:
            return {"error": "Response data too short"}
        
        data = pdu[2:2 + byte_count]
        values = []
        
        for i in range(0, byte_count, 2):
            if i + 1 < byte_count:
                value = struct.unpack(">H", data[i:i+2])[0]
                values.append(value)
        
        return {"values": values, "byte_count": byte_count}
    
    def _parse_read_input_registers_response(self, pdu: bytes) -> Dict:
        """
        解析读输入寄存器响应
        """
        return self._parse_read_holding_registers_response(pdu)
    
    def _parse_write_single_coil_response(self, pdu: bytes) -> Dict:
        """
        解析写单个线圈响应
        """
        if len(pdu) < 5:
            return {"error": "Invalid response length"}
        
        address = struct.unpack(">H", pdu[1:3])[0]
        value = struct.unpack(">H", pdu[3:5])[0]
        
        return {"address": address, "value": 1 if value == 0xFF00 else 0}
    
    def _parse_write_single_register_response(self, pdu: bytes) -> Dict:
        """
        解析写单个寄存器响应
        """
        if len(pdu) < 5:
            return {"error": "Invalid response length"}
        
        address = struct.unpack(">H", pdu[1:3])[0]
        value = struct.unpack(">H", pdu[3:5])[0]
        
        return {"address": address, "value": value}
    
    def _parse_write_multiple_coils_response(self, pdu: bytes) -> Dict:
        """
        解析写多个线圈响应
        """
        if len(pdu) < 5:
            return {"error": "Invalid response length"}
        
        start_address = struct.unpack(">H", pdu[1:3])[0]
        quantity = struct.unpack(">H", pdu[3:5])[0]
        
        return {"start_address": start_address, "quantity": quantity}
    
    def _parse_write_multiple_registers_response(self, pdu: bytes) -> Dict:
        """
        解析写多个寄存器响应
        """
        if len(pdu) < 5:
            return {"error": "Invalid response length"}
        
        start_address = struct.unpack(">H", pdu[1:3])[0]
        quantity = struct.unpack(">H", pdu[3:5])[0]
        
        return {"start_address": start_address, "quantity": quantity}


# 保持向后兼容
ModbusTCPClientImpl = ModbusTCPClient
