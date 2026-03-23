"""Modbus TCP 从机模拟器 - 主入口"""

import sys
import os

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication
from ui.main_window import MainWindow
from utils.logger import setup_logger


def main():
    """主函数"""
    # 设置日志
    logger = setup_logger("modbus_simulator")
    logger.info("Starting Modbus TCP Simulator...")

    # 创建应用
    app = QApplication(sys.argv)
    app.setApplicationName("Modbus TCP 从机模拟器")
    app.setOrganizationName("ModbusSimulator")

    # 创建主窗口
    window = MainWindow()
    window.show()

    # 运行应用
    logger.info("Application started")
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
