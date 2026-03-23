"""协议类型定义"""

from enum import Enum


class ProtocolType(Enum):
    """协议类型"""
    TCP_SERVER = "tcp_server"
    TCP_CLIENT = "tcp_client"
    UDP = "udp"

    @classmethod
    def get_display_name(cls, protocol: 'ProtocolType') -> str:
        """获取显示名称"""
        names = {
            cls.TCP_SERVER: "TCP 服务器",
            cls.TCP_CLIENT: "TCP 客户端",
            cls.UDP: "UDP",
        }
        return names.get(protocol, str(protocol))

    @classmethod
    def from_string(cls, s: str) -> 'ProtocolType':
        """从字符串创建"""
        for p in cls:
            if p.value == s or p.name == s:
                return p
        return cls.TCP_SERVER
