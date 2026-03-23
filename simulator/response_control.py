"""响应控制模块 - 模拟响应延迟和错误注入"""

import random
import time
import threading
from typing import Optional
from dataclasses import dataclass, field
from enum import Enum


class ErrorType(Enum):
    """错误类型"""
    NONE = "none"
    TIMEOUT = "timeout"
    ILLEGAL_FUNCTION = "illegal_function"
    ILLEGAL_DATA_ADDRESS = "illegal_data_address"
    ILLEGAL_DATA_VALUE = "illegal_data_value"
    SERVER_FAILURE = "server_failure"
    RANDOM_ERROR = "random_error"


@dataclass
class ResponseControl:
    """
    响应控制器

    用于模拟:
    - 响应延迟
    - 随机错误
    - 连接断开
    """
    # 固定延迟 (秒)
    fixed_delay: float = 0.0
    # 随机延迟范围 (秒)
    min_random_delay: float = 0.0
    max_random_delay: float = 0.0
    # 错误注入概率 (0.0 - 1.0)
    error_probability: float = 0.0
    # 错误类型
    error_type: ErrorType = ErrorType.NONE
    # 是否启用
    enabled: bool = True
    # 随机错误池
    _random_error_pool: list = field(default_factory=lambda: [
        ErrorType.ILLEGAL_FUNCTION,
        ErrorType.ILLEGAL_DATA_ADDRESS,
        ErrorType.ILLEGAL_DATA_VALUE,
        ErrorType.SERVER_FAILURE,
    ])
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def apply_delay(self):
        """应用延迟"""
        if not self.enabled:
            return

        if self.fixed_delay > 0:
            time.sleep(self.fixed_delay)

        if self.max_random_delay > self.min_random_delay > 0:
            delay = random.uniform(self.min_random_delay, self.max_random_delay)
            time.sleep(delay)

    def should_inject_error(self) -> bool:
        """判断是否注入错误"""
        if not self.enabled or self.error_probability <= 0:
            return False
        return random.random() < self.error_probability

    def get_error_type(self) -> ErrorType:
        """获取错误类型"""
        if self.error_type == ErrorType.RANDOM_ERROR:
            return random.choice(self._random_error_pool)
        return self.error_type

    def set_fixed_delay(self, delay: float):
        """设置固定延迟"""
        with self._lock:
            self.fixed_delay = max(0, delay)

    def set_random_delay_range(self, min_delay: float, max_delay: float):
        """设置随机延迟范围"""
        with self._lock:
            self.min_random_delay = max(0, min_delay)
            self.max_random_delay = max(0, max_delay)

    def set_error_probability(self, probability: float):
        """设置错误概率"""
        with self._lock:
            self.error_probability = max(0.0, min(1.0, probability))

    def set_error_type(self, error_type: ErrorType):
        """设置错误类型"""
        with self._lock:
            self.error_type = error_type

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "fixed_delay": self.fixed_delay,
            "min_random_delay": self.min_random_delay,
            "max_random_delay": self.max_random_delay,
            "error_probability": self.error_probability,
            "error_type": self.error_type.value,
            "enabled": self.enabled,
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'ResponseControl':
        """从字典创建"""
        error_type_str = data.get("error_type", "none")
        error_type = ErrorType(error_type_str) if error_type_str else ErrorType.NONE
        return cls(
            fixed_delay=data.get("fixed_delay", 0.0),
            min_random_delay=data.get("min_random_delay", 0.0),
            max_random_delay=data.get("max_random_delay", 0.0),
            error_probability=data.get("error_probability", 0.0),
            error_type=error_type,
            enabled=data.get("enabled", True),
        )
