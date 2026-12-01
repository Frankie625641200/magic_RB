# 固件

ESP32-S3（Arduino 框架）固件源码，驱动主板的全部功能：按键状态机、灯效/振动反馈、电量与充电监测、BLE 配对与协议、IMU 采集、手势识别、红外学习与发射。

- `magic_rb_fw/` —— 固件源码（`.ino` + 各子系统 `.cpp/.h`），用 Arduino IDE 打开编译烧录，详见其中的 `README.md`
- `magic_rb_fw/docs/MW-FW-002_固件BLE协议.md` —— BLE GATT 协议，APP 对接依据
- `tools/` —— 上位机调试工具（红外收发调试窗口、手势算法离线仿真脚本等）
- `releases/` —— 按版本归档的已编译固件 bin
- `烧写指南.md` —— 怎么把固件刷进板子

子系统划分：

| 文件 | 功能 |
|---|---|
| `ir.cpp` | 红外收发（ESP32 RMT 外设），任意脉宽编码的学习 / 发射，载波参数与占空比自检 |
| `gesture.cpp` | 手势轨迹积分归一化、DTW 识别、示范训练、阈值自动计算、手势库持久化 |
| `imu.cpp` / `capture.cpp` | IMU 读数解析、按键触发的采集窗口 |
| `ble_link.cpp` | BLE 配对、加密令牌、JSON 事件/命令协议 |
| `keys.cpp` / `feedback.cpp` / `power.cpp` | 按键状态机、灯效振动、电量/充电 |
| `store.cpp` | 手势库 Flash 存储（LittleFS） |

固件自带一个串口调试控制台，`help` 能看到全部命令（`info`、`stat`、`ir learn`、`ir mon`、`traj on`、`glist` 等），不用接 APP 也能单独测每个子系统。
