"""Modbus 功能码定义"""


class FunctionCode:
    # Bit Access
    READ_COILS = 0x01
    READ_DISCRETE_INPUTS = 0x02
    WRITE_SINGLE_COIL = 0x05
    WRITE_MULTIPLE_COILS = 0x0F

    # 16-bit Access
    READ_HOLDING_REGISTERS = 0x03
    READ_INPUT_REGISTERS = 0x04
    WRITE_SINGLE_REGISTER = 0x06
    WRITE_MULTIPLE_REGISTERS = 0x10

    # Diagnostics
    READ_EXCEPTION_STATUS = 0x07
    DIAGNOSTICS = 0x08
    GET_COM_EVENT_LOG = 0x0C
    GET_COM_EVENT_COUNTER = 0x0B
    REPORT_SERVER_ID = 0x11

    # Other
    READ_FILE_RECORD = 0x14
    WRITE_FILE_RECORD = 0x15
    MASK_WRITE_REGISTER = 0x16
    READ_WRITE_MULTIPLE_REGISTERS = 0x17
    READ_FIFO_QUEUE = 0x18
    ENCAPTED_INTERFACE_TRANSPORT = 0x2B

    @classmethod
    def is_valid(cls, code: int) -> bool:
        """检查功能码是否有效"""
        return code in [
            cls.READ_COILS,
            cls.READ_DISCRETE_INPUTS,
            cls.READ_HOLDING_REGISTERS,
            cls.READ_INPUT_REGISTERS,
            cls.WRITE_SINGLE_COIL,
            cls.WRITE_SINGLE_REGISTER,
            cls.WRITE_MULTIPLE_COILS,
            cls.WRITE_MULTIPLE_REGISTERS,
        ]

    @classmethod
    def get_name(cls, code: int) -> str:
        """获取功能码名称"""
        names = {
            cls.READ_COILS: "Read Coils",
            cls.READ_DISCRETE_INPUTS: "Read Discrete Inputs",
            cls.READ_HOLDING_REGISTERS: "Read Holding Registers",
            cls.READ_INPUT_REGISTERS: "Read Input Registers",
            cls.WRITE_SINGLE_COIL: "Write Single Coil",
            cls.WRITE_SINGLE_REGISTER: "Write Single Register",
            cls.WRITE_MULTIPLE_COILS: "Write Multiple Coils",
            cls.WRITE_MULTIPLE_REGISTERS: "Write Multiple Registers",
        }
        return names.get(code, f"Unknown (0x{code:02X})")
