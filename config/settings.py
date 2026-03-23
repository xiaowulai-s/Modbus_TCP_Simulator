"""配置管理"""

import json
import os
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass, asdict


@dataclass
class ServerConfig:
    """服务器配置"""
    host: str = "0.0.0.0"  # 使用0.0.0.0绑定所有可用接口
    port: int = 15020
    protocol: str = "tcp_server"  # tcp_server, tcp_client, udp
    max_connections: int = 10


@dataclass
class SlaveConfig:
    """从机配置"""
    unit_id: int = 1
    name: str = "Slave-1"
    enabled: bool = True


@dataclass
class SimulatorConfig:
    """模拟器配置"""
    fixed_delay: float = 0.0
    min_random_delay: float = 0.0
    max_random_delay: float = 0.0
    error_probability: float = 0.0
    error_type: str = "none"


class Settings:
    """
    应用设置管理

    支持从文件加载/保存配置
    """
    DEFAULT_CONFIG_FILE = "config.json"

    def __init__(self, config_file: str = None):
        self.config_file = config_file or self.DEFAULT_CONFIG_FILE
        self.server = ServerConfig()
        self.slaves: Dict[int, SlaveConfig] = {1: SlaveConfig()}
        self.simulator = SimulatorConfig()
        self._load()

    def _get_default_config_path(self) -> Path:
        """获取默认配置路径"""
        return Path(__file__).parent.parent / self.config_file

    def _load(self):
        """从文件加载配置"""
        config_path = Path(self.config_file)
        if not config_path.is_absolute():
            config_path = self._get_default_config_path()

        if not config_path.exists():
            return

        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # 加载服务器配置
            if "server" in data:
                server_data = data["server"]
                self.server = ServerConfig(
                    host=server_data.get("host", "192.168.31.140"),
                    port=server_data.get("port", 15020),
                    protocol=server_data.get("protocol", "tcp_server"),
                    max_connections=server_data.get("max_connections", 10)
                )

            # 加载从机配置
            if "slaves" in data:
                self.slaves.clear()
                for unit_id, slave_data in data["slaves"].items():
                    self.slaves[int(unit_id)] = SlaveConfig(
                        unit_id=int(unit_id),
                        name=slave_data.get("name", f"Slave-{unit_id}"),
                        enabled=slave_data.get("enabled", True)
                    )

            # 加载模拟器配置
            if "simulator" in data:
                sim_data = data["simulator"]
                self.simulator = SimulatorConfig(
                    fixed_delay=sim_data.get("fixed_delay", 0.0),
                    min_random_delay=sim_data.get("min_random_delay", 0.0),
                    max_random_delay=sim_data.get("max_random_delay", 0.0),
                    error_probability=sim_data.get("error_probability", 0.0),
                    error_type=sim_data.get("error_type", "none")
                )

        except Exception as e:
            print(f"Failed to load config: {e}")

    def save(self, config_file: str = None):
        """
        保存配置到文件

        Args:
            config_file: 配置文件路径，None 则使用默认路径
        """
        if config_file:
            self.config_file = config_file

        config_path = Path(self.config_file)
        if not config_path.is_absolute():
            config_path = self._get_default_config_path()

        config_path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "server": asdict(self.server),
            "slaves": {str(k): asdict(v) for k, v in self.slaves.items()},
            "simulator": asdict(self.simulator)
        }

        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "server": asdict(self.server),
            "slaves": {str(k): asdict(v) for k, v in self.slaves.items()},
            "simulator": asdict(self.simulator)
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Settings':
        """从字典创建"""
        settings = cls()
        if "server" in data:
            settings.server = ServerConfig(**data["server"])
        if "slaves" in data:
            settings.slaves = {int(k): SlaveConfig(**v) for k, v in data["slaves"].items()}
        if "simulator" in data:
            settings.simulator = SimulatorConfig(**data["simulator"])
        return settings
