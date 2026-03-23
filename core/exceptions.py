"""Modbus 异常定义"""


class ModbusException(Exception):
    """Modbus 基础异常"""
    def __init__(self, message: str, code: int = 0xFF):
        self.message = message
        self.code = code
        super().__init__(self.message)


class IllegalFunctionException(ModbusException):
    """非法功能码异常"""
    def __init__(self, message: str = "Illegal Function"):
        super().__init__(message, 0x01)


class IllegalDataAddressException(ModbusException):
    """非法数据地址异常"""
    def __init__(self, message: str = "Illegal Data Address"):
        super().__init__(message, 0x02)


class IllegalDataValueException(ModbusException):
    """非法数据值异常"""
    def __init__(self, message: str = "Illegal Data Value"):
        super().__init__(message, 0x03)


class ServerDeviceFailureException(ModbusException):
    """服务器设备故障异常"""
    def __init__(self, message: str = "Server Device Failure"):
        super().__init__(message, 0x04)


class AcknowledgeException(ModbusException):
    """确认异常"""
    def __init__(self, message: str = "Acknowledge"):
        super().__init__(message, 0x05)


class ServerBusyException(ModbusException):
    """服务器忙异常"""
    def __init__(self, message: str = "Server Busy"):
        super().__init__(message, 0x06)


class MemoryParityErrorException(ModbusException):
    """内存奇偶校验错误异常"""
    def __init__(self, message: str = "Memory Parity Error"):
        super().__init__(message, 0x08)


class GatewayPathUnavailableException(ModbusException):
    """网关路径不可用异常"""
    def __init__(self, message: str = "Gateway Path Unavailable"):
        super().__init__(message, 0x0A)


class GatewayTargetDeviceFailedToRespondException(ModbusException):
    """网关目标设备无响应异常"""
    def __init__(self, message: str = "Gateway Target Device Failed to Respond"):
        super().__init__(message, 0x0B)


class ErrorResponse:
    """错误响应构建器"""
    EXCEPTION_OFFSET = 0x80

    @staticmethod
    def create_error_response(function_code: int, exception_code: int) -> bytes:
        """
        创建错误响应

        Args:
            function_code: 功能码
            exception_code: 异常码

        Returns:
            错误响应字节串
        """
        return bytes([function_code | 0x80, exception_code])
