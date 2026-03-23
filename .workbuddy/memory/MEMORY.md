# Modbus TCP Simulator 项目记忆

## 项目结构
```
e:\下载\app\Modbus_TCP_Simulator\
├── core/          # Modbus PDU编解码核心
├── network/       # 网络层，支持TCP Server/Client/UDP
├── simulator/     # 从机模拟器
├── ui/            # PySide6主窗口
├── config/        # 配置管理
├── utils/         # 工具
└── main.py        # 程序入口
```

## 支持的协议模式
- TCP Server: 监听连接，模拟从机
- TCP Client: 主动连接主站，模拟实体设备
- UDP: 无连接模式

## 已知问题与修复
### 2026-03-23
- 修复 `QLayout.setVisible()` 错误：用 QWidget 容器包装布局
- 修复 `threading.Timer.join()` 错误：Timer 需先 start()，改用 Event.wait()
- 修复 TCP Client `WinError 10038` 错误：重连前关闭旧 socket，操作前检查 running 状态
- 修复从机列表表格不显示：_init_server 中添加 _update_slave_table() 调用
