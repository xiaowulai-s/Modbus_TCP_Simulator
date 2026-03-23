"""Modbus TCP/UDP 服务器"""

import socket
import struct
import logging
import threading
from typing import Dict, Callable, Optional, List
from datetime import datetime
from enum import Enum

from .protocol import ProtocolType

logger = logging.getLogger(__name__)


class NetworkServer:
    """
    网络服务器基类
    """

    def __init__(self, protocol: ProtocolType = ProtocolType.TCP_SERVER):
        self.protocol = protocol
        self.running = False

    def start(self, host: str, port: int):
        """启动服务器 - 子类实现"""
        raise NotImplementedError

    def stop(self):
        """停止服务器"""
        self.running = False

    def process_request(self, unit_id: int, pdu: bytes) -> Optional[bytes]:
        """处理请求 - 子类实现"""
        raise NotImplementedError

    def get_status(self) -> dict:
        """获取状态"""
        return {
            "running": self.running,
            "protocol": self.protocol.value,
        }


class ModbusTCPServer(NetworkServer):
    """
    Modbus TCP 服务器

    负责监听连接、接收请求、路由到从机模拟器
    """

    # Modbus TCP 报文头长度
    MBAP_HEADER_LENGTH = 7

    def __init__(self, host: str = "0.0.0.0", port: int = 502, protocol: ProtocolType = ProtocolType.TCP_SERVER):
        super().__init__(protocol)
        self.host = host
        self.port = port
        self.socket: Optional[socket.socket] = None
        self.slaves: Dict[int, 'SlaveSimulator'] = {}  # unit_id -> slave
        self.clients: List['TCPConnection'] = []
        self._lock = threading.Lock()
        self.request_callback: Optional[Callable] = None
        self.response_callback: Optional[Callable] = None

        # TCP 客户端模式专用
        self._target_host: Optional[str] = None
        self._target_port: Optional[int] = None
        self._client_socket: Optional[socket.socket] = None
        self._reconnect_timer: Optional[threading.Timer] = None
        self._reconnect_interval = 5.0  # 重连间隔（秒）

    def register_slave(self, unit_id: int, slave: 'SlaveSimulator'):
        """注册从机模拟器"""
        if unit_id < 1 or unit_id > 247:
            raise ValueError(f"Unit ID must be 1-247, got {unit_id}")
        self.slaves[unit_id] = slave
        logger.info(f"Registered slave with unit_id={unit_id}")

    def unregister_slave(self, unit_id: int):
        """注销从机"""
        if unit_id in self.slaves:
            del self.slaves[unit_id]
            logger.info(f"Unregistered slave with unit_id={unit_id}")

    def set_request_callback(self, callback: Callable):
        """设置请求回调"""
        self.request_callback = callback

    def set_response_callback(self, callback: Callable):
        """设置响应回调"""
        self.response_callback = callback

    def set_target(self, host: str, port: int):
        """设置 TCP 客户端模式的目标地址"""
        self._target_host = host
        self._target_port = port

    def start(self, host: str = None, port: int = None):
        """启动服务器"""
        if host is not None:
            self.host = host
        if port is not None:
            self.port = port

        if self.running:
            logger.warning("Server already running")
            return

        if self.protocol == ProtocolType.TCP_SERVER:
            self._start_tcp_server()
        elif self.protocol == ProtocolType.TCP_CLIENT:
            self._start_tcp_client()
        elif self.protocol == ProtocolType.UDP:
            self._start_udp_server()

    def _start_tcp_server(self):
        """启动 TCP 服务器模式"""
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket.settimeout(1.0)

        try:
            self.socket.bind((self.host, self.port))
            self.socket.listen(10)
            self.running = True
            logger.info(f"TCP Server started on {self.host}:{self.port}")
            self._accept_loop()
        except Exception as e:
            logger.error(f"TCP Server error: {e}")
            self.stop()
            raise

    def _start_tcp_client(self):
        """启动 TCP 客户端模式"""
        if not self._target_host or not self._target_port:
            logger.error("TCP Client mode requires target host and port")
            return

        self.running = True
        logger.info(f"TCP Client starting, target: {self._target_host}:{self._target_port}")
        self._tcp_client_loop()

    def _start_udp_server(self):
        """启动 UDP 服务器模式"""
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        try:
            self.socket.bind((self.host, self.port))
            self.running = True
            logger.info(f"UDP Server started on {self.host}:{self.port}")
            self._udp_loop()
        except Exception as e:
            logger.error(f"UDP Server error: {e}")
            self.stop()
            raise

    def _accept_loop(self):
        """接受连接循环 (TCP Server 模式)"""
        while self.running:
            try:
                client_socket, address = self.socket.accept()
                logger.info(f"Client connected from {address}")

                with self._lock:
                    connection = TCPConnection(client_socket, address, self)
                    self.clients.append(connection)

                threading.Thread(target=connection.handle, daemon=True).start()

            except socket.timeout:
                continue
            except Exception as e:
                if self.running:
                    logger.error(f"Accept error: {e}")

    def _tcp_client_loop(self):
        """TCP 客户端循环"""
        while self.running:
            # 关闭旧的 socket
            if self._client_socket:
                try:
                    self._client_socket.close()
                except Exception:
                    pass
                self._client_socket = None

            if not self.running:
                break

            try:
                self._client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self._client_socket.settimeout(5.0)
                self._client_socket.connect((self._target_host, self._target_port))
                logger.info(f"Connected to server {self._target_host}:{self._target_port}")

                # 连接成功，开始接收数据
                while self.running:
                    try:
                        # 读取 Modbus TCP 报文
                        header = self._recv_exact(self._client_socket, 7)
                        if not header:
                            break

                        transaction_id, protocol_id, length = struct.unpack(">HHH", header)
                        unit_id = self._recv_exact(self._client_socket, 1)[0]
                        pdu = self._recv_exact(self._client_socket, length - 1)

                        logger.debug(f"Received: transaction_id={transaction_id}, unit_id={unit_id}, pdu={pdu.hex()}")

                        response_pdu = self.process_request(unit_id, pdu)

                        if response_pdu:
                            response = struct.pack(">HHHBB", transaction_id, protocol_id, len(response_pdu) + 1, unit_id, response_pdu[0]) + response_pdu[1:]
                            self._client_socket.sendall(response)

                    except socket.timeout:
                        continue
                    except Exception as e:
                        if self.running:
                            logger.error(f"Connection error: {e}")
                        break

            except Exception as e:
                if self.running:
                    logger.error(f"TCP Client error: {e}")

            # 重连
            if self.running:
                logger.info(f"Reconnecting in {self._reconnect_interval} seconds...")
                event = threading.Event()
                self._reconnect_timer = threading.Timer(self._reconnect_interval, event.set)
                self._reconnect_timer.start()
                event.wait()

        # 清理 socket
        if self._client_socket:
            try:
                self._client_socket.close()
            except Exception:
                pass
            self._client_socket = None

        logger.info("TCP Client stopped")

    def _udp_loop(self):
        """UDP 循环"""
        while self.running:
            try:
                self.socket.settimeout(1.0)
                data, address = self.socket.recvfrom(1024)

                if len(data) < 7:
                    continue

                transaction_id, protocol_id, length = struct.unpack(">HHH", data[:6])
                unit_id = data[6]
                pdu = data[7:]

                logger.debug(f"UDP Received from {address}: transaction_id={transaction_id}, unit_id={unit_id}")

                response_pdu = self.process_request(unit_id, pdu)

                if response_pdu:
                    response = struct.pack(">HHHBB", transaction_id, protocol_id, len(response_pdu) + 1, unit_id, response_pdu[0]) + response_pdu[1:]
                    self.socket.sendto(response, address)

            except socket.timeout:
                continue
            except Exception as e:
                if self.running:
                    logger.error(f"UDP error: {e}")

    def _recv_exact(self, sock: socket.socket, length: int) -> bytes:
        """接收指定长度数据"""
        data = b''
        while len(data) < length:
            chunk = sock.recv(length - len(data))
            if not chunk:
                return b''
            data += chunk
        return data

    def stop(self):
        """停止服务器"""
        self.running = False

        if self._reconnect_timer:
            self._reconnect_timer.cancel()

        if self._client_socket:
            try:
                self._client_socket.close()
            except Exception:
                pass

        with self._lock:
            for client in self.clients:
                client.close()
            self.clients.clear()

        if self.socket:
            try:
                self.socket.close()
            except Exception:
                pass
            self.socket = None

        logger.info("Server stopped")

    def process_request(self, unit_id: int, pdu: bytes) -> Optional[bytes]:
        """处理 Modbus 请求"""
        if unit_id not in self.slaves:
            logger.warning(f"No slave registered for unit_id={unit_id}")
            return None

        slave = self.slaves[unit_id]
        response = slave.process_request(pdu)
        return response

    def remove_connection(self, connection: 'TCPConnection'):
        """移除连接"""
        with self._lock:
            if connection in self.clients:
                self.clients.remove(connection)

    def get_status(self) -> dict:
        """获取服务器状态"""
        return {
            "running": self.running,
            "protocol": self.protocol.value,
            "host": self.host,
            "port": self.port,
            "slaves_count": len(self.slaves),
            "clients_count": len(self.clients),
        }


class TCPConnection:
    """TCP 连接处理"""

    def __init__(self, socket: socket.socket, address: tuple, server: ModbusTCPServer):
        self.socket = socket
        self.address = address
        self.server = server
        self.running = True
        self.last_activity = datetime.now()

    def handle(self):
        """处理连接"""
        try:
            while self.running:
                try:
                    header = self._recv_exact(7)
                    if not header:
                        break

                    self.last_activity = datetime.now()

                    transaction_id, protocol_id, length = struct.unpack(">HHH", header)
                    unit_id = self._recv_exact(1)[0]
                    pdu = self._recv_exact(length - 1)

                    logger.debug(f"Request: transaction_id={transaction_id}, unit_id={unit_id}, pdu={pdu.hex()}")

                    response_pdu = self.server.process_request(unit_id, pdu)

                    if response_pdu:
                        response = struct.pack(">HHHBB", transaction_id, protocol_id, len(response_pdu) + 1, unit_id, response_pdu[0]) + response_pdu[1:]
                        self.socket.sendall(response)

                except socket.timeout:
                    continue
                except ConnectionResetError:
                    break
                except Exception as e:
                    logger.error(f"Connection error: {e}")
                    break

        finally:
            self.close()
            self.server.remove_connection(self)
            logger.info(f"Client disconnected from {self.address}")

    def _recv_exact(self, length: int) -> bytes:
        """接收指定长度数据"""
        data = b''
        while len(data) < length:
            chunk = self.socket.recv(length - len(data))
            if not chunk:
                return b''
            data += chunk
        return data

    def close(self):
        """关闭连接"""
        self.running = False
        try:
            self.socket.close()
        except Exception:
            pass


# 保持向后兼容
ModbusTCPConnection = TCPConnection
