"""Modbus PDU 编解码核心"""

import struct
from typing import Tuple, Optional
from .function_codes import FunctionCode
from .exceptions import (
    IllegalFunctionException,
    IllegalDataAddressException,
    IllegalDataValueException,
    ErrorResponse
)


class ModbusCore:
    """Modbus PDU 编解码器"""

    @staticmethod
    def decode_request(pdu: bytes) -> Tuple[int, dict]:
        """
        解码 Modbus 请求 PDU

        Args:
            pdu: 原始 PDU 字节

        Returns:
            (function_code, params) 元组
        """
        if len(pdu) < 2:
            raise IllegalFunctionException("PDU too short")

        function_code = pdu[0]

        if not FunctionCode.is_valid(function_code):
            raise IllegalFunctionException(f"Invalid function code: 0x{function_code:02X}")

        params = {}

        if function_code == FunctionCode.READ_COILS:
            # Read Coils: [function_code, start_addr_hi, start_addr_lo, quantity_hi, quantity_lo]
            params = ModbusCore._decode_read_bits(pdu)
        elif function_code == FunctionCode.READ_DISCRETE_INPUTS:
            params = ModbusCore._decode_read_bits(pdu)
        elif function_code == FunctionCode.READ_HOLDING_REGISTERS:
            params = ModbusCore._decode_read_registers(pdu)
        elif function_code == FunctionCode.READ_INPUT_REGISTERS:
            params = ModbusCore._decode_read_registers(pdu)
        elif function_code == FunctionCode.WRITE_SINGLE_COIL:
            # Write Single Coil: [function_code, addr_hi, addr_lo, value_hi, value_lo]
            params = ModbusCore._decode_write_single_coil(pdu)
        elif function_code == FunctionCode.WRITE_SINGLE_REGISTER:
            params = ModbusCore._decode_write_single_register(pdu)
        elif function_code == FunctionCode.WRITE_MULTIPLE_COILS:
            params = ModbusCore._decode_write_multiple_coils(pdu)
        elif function_code == FunctionCode.WRITE_MULTIPLE_REGISTERS:
            params = ModbusCore._decode_write_multiple_registers(pdu)

        return function_code, params

    @staticmethod
    def _decode_read_bits(pdu: bytes) -> dict:
        """解码读位操作"""
        if len(pdu) != 5:
            raise IllegalDataAddressException("Invalid PDU length for read bits")
        start_address = struct.unpack(">H", pdu[1:3])[0]
        quantity = struct.unpack(">H", pdu[3:5])[0]
        if quantity < 1 or quantity > 2000:
            raise IllegalDataValueException("Quantity must be 1-2000")
        return {"start_address": start_address, "quantity": quantity}

    @staticmethod
    def _decode_read_registers(pdu: bytes) -> dict:
        """解码读寄存器操作"""
        if len(pdu) != 5:
            raise IllegalDataAddressException("Invalid PDU length for read registers")
        start_address = struct.unpack(">H", pdu[1:3])[0]
        quantity = struct.unpack(">H", pdu[3:5])[0]
        if quantity < 1 or quantity > 125:
            raise IllegalDataValueException("Quantity must be 1-125")
        return {"start_address": start_address, "quantity": quantity}

    @staticmethod
    def _decode_write_single_coil(pdu: bytes) -> dict:
        """解码写单个线圈"""
        if len(pdu) != 6:
            raise IllegalDataAddressException("Invalid PDU length for write single coil")
        address = struct.unpack(">H", pdu[1:3])[0]
        value = struct.unpack(">H", pdu[3:5])[0]
        # 0xFF00 = ON, 0x0000 = OFF
        if value not in (0x0000, 0xFF00):
            raise IllegalDataValueException(f"Invalid coil value: 0x{value:04X}")
        return {"address": address, "value": 1 if value == 0xFF00 else 0}

    @staticmethod
    def _decode_write_single_register(pdu: bytes) -> dict:
        """解码写单个寄存器"""
        if len(pdu) != 6:
            raise IllegalDataAddressException("Invalid PDU length for write single register")
        address = struct.unpack(">H", pdu[1:3])[0]
        value = struct.unpack(">H", pdu[3:5])[0]
        return {"address": address, "value": value}

    @staticmethod
    def _decode_write_multiple_coils(pdu: bytes) -> dict:
        """解码写多个线圈"""
        if len(pdu) < 7:
            raise IllegalDataAddressException("Invalid PDU length for write multiple coils")
        start_address = struct.unpack(">H", pdu[1:3])[0]
        quantity = struct.unpack(">H", pdu[3:5])[0]
        byte_count = pdu[5]
        if quantity < 1 or quantity > 1968:
            raise IllegalDataValueException("Quantity must be 1-1968")
        expected_len = int((quantity + 7) // 8)
        if byte_count != expected_len or len(pdu) < 6 + byte_count:
            raise IllegalDataValueException("Byte count mismatch")
        values = []
        for i in range(quantity):
            byte_index = 6 + i // 8
            bit_index = i % 8
            if byte_index < len(pdu):
                values.append((pdu[byte_index] >> bit_index) & 1)
        return {"start_address": start_address, "quantity": quantity, "values": values}

    @staticmethod
    def _decode_write_multiple_registers(pdu: bytes) -> dict:
        """解码写多个寄存器"""
        if len(pdu) < 7:
            raise IllegalDataAddressException("Invalid PDU length for write multiple registers")
        start_address = struct.unpack(">H", pdu[1:3])[0]
        quantity = struct.unpack(">H", pdu[3:5])[0]
        byte_count = pdu[5]
        if quantity < 1 or quantity > 123:
            raise IllegalDataValueException("Quantity must be 1-123")
        expected_len = quantity * 2
        if byte_count != expected_len or len(pdu) < 6 + byte_count:
            raise IllegalDataValueException("Byte count mismatch")
        values = []
        for i in range(quantity):
            offset = 6 + i * 2
            values.append(struct.unpack(">H", pdu[offset:offset+2])[0])
        return {"start_address": start_address, "quantity": quantity, "values": values}

    @staticmethod
    def encode_read_coils_response(values: list) -> bytes:
        """编码读线圈响应"""
        byte_count = (len(values) + 7) // 8
        response = bytes([byte_count])
        for i in range(byte_count):
            byte_val = 0
            for j in range(8):
                idx = i * 8 + j
                if idx < len(values) and values[idx]:
                    byte_val |= (1 << j)
            response += bytes([byte_val])
        return response

    @staticmethod
    def encode_read_discrete_inputs_response(values: list) -> bytes:
        """编码读离散输入响应"""
        return ModbusCore.encode_read_coils_response(values)

    @staticmethod
    def encode_read_holding_registers_response(values: list) -> bytes:
        """编码读保持寄存器响应"""
        byte_count = len(values) * 2
        response = bytes([byte_count])
        for value in values:
            response += struct.pack(">H", value)
        return response

    @staticmethod
    def encode_read_input_registers_response(values: list) -> bytes:
        """编码读输入寄存器响应"""
        return ModbusCore.encode_read_holding_registers_response(values)

    @staticmethod
    def encode_write_single_coil_response(address: int, value: int) -> bytes:
        """编码写单个线圈响应"""
        coil_value = 0xFF00 if value else 0x0000
        return struct.pack(">BHBH", FunctionCode.WRITE_SINGLE_COIL, address >> 8, address & 0xFF, coil_value)

    @staticmethod
    def encode_write_single_register_response(address: int, value: int) -> bytes:
        """编码写单个寄存器响应"""
        return struct.pack(">BHBH", FunctionCode.WRITE_SINGLE_REGISTER, address >> 8, address & 0xFF, value)

    @staticmethod
    def encode_write_multiple_coils_response(start_address: int, quantity: int) -> bytes:
        """编码写多个线圈响应"""
        return struct.pack(">BHH", FunctionCode.WRITE_MULTIPLE_COILS, start_address >> 8, start_address & 0xFF, quantity)

    @staticmethod
    def encode_write_multiple_registers_response(start_address: int, quantity: int) -> bytes:
        """编码写多个寄存器响应"""
        return struct.pack(">BHH", FunctionCode.WRITE_MULTIPLE_REGISTERS, start_address >> 8, start_address & 0xFF, quantity)

    @staticmethod
    def create_error_response(function_code: int, exception: ModbusException) -> bytes:
        """创建错误响应"""
        return ErrorResponse.create_error_response(function_code, exception.code)
