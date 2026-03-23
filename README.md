# Modbus TCP Simulator - 从机模拟器

版本: 0.0.1

Modbus TCP 从机模拟器，用于测试 Modbus TCP 协议通信，专为设备监控平台的通信功能测试设计。

## 功能特性

- 支持标准 Modbus TCP 协议
- 模拟多个从机设备
- 支持读写线圈、离散输入、保持寄存器、输入寄存器
- 可配置响应延迟
- 实时数据监控
- 支持错误注入测试

## 支持的功能码

| 功能码 | 名称 | 描述 |
|--------|------|------|
| 0x01 | Read Coils | 读线圈 |
| 0x02 | Read Discrete Inputs | 读离散输入 |
| 0x03 | Read Holding Registers | 读保持寄存器 |
| 0x04 | Read Input Registers | 读输入寄存器 |
| 0x05 | Write Single Coil | 写单个线圈 |
| 0x06 | Write Single Register | 写单个寄存器 |
| 0x0F | Write Multiple Coils | 写多个线圈 |
| 0x10 | Write Multiple Registers | 写多个寄存器 |

## 安装依赖

```bash
pip install -r requirements.txt
```

## 运行

```bash
python main.py
```

## 项目结构

```
Modbus_TCP_Simulator/
├── ui/                 # UI界面组件
│   └── main_window.py  # 主窗口界面
├── network/           # 网络通信层
│   ├── server.py      # Modbus TCP服务器
│   ├── modbus_client.py # Modbus TCP客户端
│   └── protocol.py    # 协议类型定义
├── simulator/         # 模拟器核心
│   ├── slave.py       # 从机模拟器
│   └── response_control.py # 响应控制
├── config/            # 配置管理
│   └── settings.py    # 设置管理
├── core/              # 核心功能
│   └── function_codes.py # 功能码处理
├── utils/             # 工具函数
│   └── logger.py      # 日志管理
├── main.py            # 主入口
├── README.md          # 项目文档
└── requirements.txt   # 依赖列表
```

## 配置

默认配置：
- IP: 0.0.0.0 (监听所有接口)
- 端口: 502
- 单元ID: 1-247

可通过界面或配置文件修改。

## 使用示例

1. 启动模拟器：
   ```bash
   python main.py
   ```

2. 在界面中配置服务器参数：
   - 选择协议类型 (TCP服务器)
   - 设置监听地址和端口
   - 添加从机设备

3. 启动服务器，开始接收Modbus TCP请求

4. 使用Modbus客户端软件（如QModMaster）连接到模拟器

5. 发送各种Modbus请求进行测试

## 更新日志

### 版本 0.0.1 (2026-03-23)
- 初始版本发布
- 支持所有标准Modbus TCP功能码
- 实现单界面操作布局
- 支持多从机模拟
- 支持实时数据监控和编辑
- 支持响应延迟和错误注入

## 许可证

MIT License
