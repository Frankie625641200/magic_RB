# magic_RB 魔法棒固件（Arduino）

| 项 | 内容 |
|---|---|
| 当前版本 | `1.0.1`（2026-11-23）：前端板 v0.3 U4 封装镜像的临时绕过——`config.h` `FRONT_U4_SWAPPED=1`，IO21 给接收头供电、IO16 读输出；需拆 C21/C22。另修红外载波极性/占空比（38 kHz、33%），新增 `ir txcheck` / `ir mon` 调试命令。上一版 `1.0.0`（M1+M2+M3），2026-10-13 |
| 硬件 | 主板 v0.4（ESP32-S3-WROOM-1-N8R8） |
| 需求 | `01_需求/02_需求规格/MW-PRD-003_APP与固件开发需求基线_v1.0.md` |
| BLE 协议 | `docs/MW-FW-002_固件BLE协议.md`（APP 开发依据） |
| 编译验证 | arduino-cli 1.5.1 + esp32 内核 3.3.10：0 错误 0 警告；程序 719 KB（21%），RAM 81 KB（24%） |
| 算法验证 | `tools/gesture_lab.py synth`：§3.4a 全部容差 1116/1116 = 100%；顺 / 逆时针互认 0；库外形状误触发 0/216；随手乱写误触发 0.25%（1200 条） |

## 1. 用 Arduino IDE 打开与烧录

1. 用 Arduino IDE 打开本文件夹里的 `magic_rb_fw.ino`（其他 `.cpp / .h` 会自动作为标签页打开）。
2. **工具** 菜单设置：

| 选项 | 值 |
|---|---|
| 开发板 | ESP32S3 Dev Module |
| Flash Size | 8MB (64Mb) |
| PSRAM | OPI PSRAM |
| Partition Scheme | 8M with spiffs (3MB APP/1.5MB SPIFFS) |
| USB Mode | Hardware CDC and JTAG |
| USB CDC On Boot | Enabled（串口日志从 USB-C 输出） |
| Upload Mode | UART0 / Hardware CDC |

3. 不需要额外安装库（只用 ESP32 内核自带的 BLE、Preferences、LittleFS；红外用内核 RMT 接口）。
4. 用调试版外壳侧面的 USB-C 连接电脑，选择对应 COM 口，点上传。连不上时：按住 BOOT → 按一下 RST → 松开 BOOT，再上传（详见 `../MW-FW-001_烧写指南.md`）。
5. 打开串口监视器（115200），输入 `help` 查看命令。

## 2. 文件结构

| 文件 | 内容 | 需求 |
|---|---|---|
| `magic_rb_fw.ino` | 主程序：工作模式、按键事件、各模式下采集后的处理、APP 命令、自动深睡、断线处理、串口控制台 | F-01、F-02、F-05~F-07、F-45、F-46 |
| `config.h` | 引脚与全部参数（时长、电压、IMU 安装方向、识别参数） | — |
| `imu.*` | IMU 电源开关（IO11）、串口协议解析、100 Hz 配置、帧统计、掉线检测 | F-03、F-10~F-13 |
| `keys.*` | 采集键状态机（KEY-01~17） | F-20、F-21 |
| `capture.*` | 采集窗口与质量检查 | F-12、F-30 |
| `feedback.*` | RGB 灯效、振动 | F-22、F-23 |
| `power.*` | 电量、充电、低电、深睡唤醒 | F-04~F-06 |
| `ble_link.*` | BLE 服务、配对确认、令牌认证、命令事件、数据流 | F-50、F-51 |
| `ir.*` | 红外学习（RMT 接收，通用脉宽记录）与发射（38 kHz 载波） | F-40~F-44 |
| `store.*` | LittleFS：手势库、红外码库（先写临时文件再改名，掉电不坏） | F-36、F-37 |
| `gesture.*` | 轨迹提取、归一化、DTW、起点对齐、训练（增强 + 自动阈值 + 冲突）、识别、学习会话 | F-31~F-35、§3.4a |
| `tools/record_gestures.py` | 电脑端录真实手势数据 | F-14 |
| `tools/gesture_lab.py` | 与固件逐步对应的 Python 识别实验台：模拟验证 / 真实数据评估 / 调参 | N-01、N-02、N-10 |

## 3. 功能完成情况

| 需求 | 状态 |
|---|---|
| M1：IMU、按键 KEY-01~17、灯效、振动、电量、深睡、BLE 配对与数据流 | ✅ |
| M2：红外学习（5 s 超时，通用脉宽，≤ 384 段，覆盖空调整帧）、试发、保存、重复次数、发射 38 kHz | ✅ |
| M3：示范质量检查（宽松，只拦明显画错 / 方向反）、训练（示范 + 旋转 ±12° + 压扁 0.8 + 截尾 15% + 画图模板，最多 24 模板）、自动阈值、冲突检查、验证、启用、执行发射、手势库管理（≥ 16 个） | ✅ |
| 安全规则：学习 / 验证不发射、低电不发射、拒识不发射、断线取消学习 | ✅ |
| BLE OTA（P2） | 未做 |
| 导出 / 恢复手势配置（P3） | 未做 |
| KEY-12 清除配对两步确认 | 已实现，开关 `KEY_CLEAR_TWO_STEP` 默认关（待产品负责人确认） |

## 4. 串口命令

| 命令 | 作用 |
|---|---|
| `info` | 设备信息（版本、电量、IMU 状态等） |
| `stat` | IMU 帧率、校验错误、丢帧统计 |
| `imu on` / `imu off` | 手动开关 IMU 电源 |
| `stream on` / `off` | 连续输出 100 Hz 原始数据（`S,t,ax,ay,az,gx,gy,gz`） |
| `dump on` / `off` | 每次采集后输出该次 CSV |
| `label <名字>` | 设置录数据的手势标签 |
| `mode idle|learn|validate|execute` | 切换模式 |
| `pair` / `unpair` | 进入配对 / 清除配对 |
| `led ok|reject|paired`、`vib [ms]` | 测试灯效与振动 |
| `traj on` / `off` | 每次采集后打印归一化轨迹（装配后验证 IMU 方向） |
| `ir learn` / `ir test` / `ir save <n>` / `ir send <n>` | 红外学习、试发、保存、按编号发射 |
| `gbegin <n> <名字>` → 比划 ≥ 4 次 → `train` → 比划验证 → `genable` | 不用 APP 学一个手势 |
| `gbind <手势> <红外>` / `glist` / `gdel <n>` / `gcancel` | 手势管理 |
| `bench` | 最坏情况识别耗时（16 手势 × 24 模板） |
| `sleep` | 立即深睡（按采集键唤醒） |

## 5. 板子到手后的上电测试清单

| # | 测试 | 方法 | 通过标准 |
|---|---|---|---|
| 1 | 烧录 | 侧面 USB-C 上传 | 串口打印 `magic_RB fw 0.1.0-m1` |
| 2 | 电池电压 | `info` 看 `batt_mv`，同时用万用表量电池 | 误差 ≤ 50 mV |
| 3 | 充电检测 | 尾部插充电器 | `charging=1`，黄灯 |
| 4 | IMU 上电 | 上电后约 5 s 看 `stat` | `imu=ready hz≈100`，`csum_err` 不增长 |
| 5 | IMU 丢帧 | 运行 5 分钟后 `stat` | `gaps` 很少，`max_gap` < 30 ms |
| 6 | 灯效 | 观察就绪绿灯呼吸；`led ok` / `led reject` | 颜色正确（不对就是 R/G/B 引脚顺序问题） |
| 7 | 振动 | `vib 300` | 马达振动 |
| 8 | 按键 | 短按、按住 1 s、按住 3 s、长按 5 s | 串口打印 `[key] short / hold_end / capture_timeout / long5s` |
| 9 | 采集 | 按住比划一个圈、松开 | 绿闪 + 短振，打印 `capture ... valid:1` |
| 10 | 深睡 | `sleep`，万用表串在电池上量电流 | **< 0.3 mA**（N-09），按采集键能唤醒 |
| 11 | BLE | 手机装 nRF Connect，扫描 `magic_RB-XXXX`；长按 5 s 进配对 → 连接 → 订阅 EVT → 30 s 内短按 | 收到 `pair_req`、`paired` |
| 12 | 录数据 | `python tools/record_gestures.py COMx circle_cw 20` | 生成 20 个 CSV |
| 13 | IMU 方向 | `traj on`，按住向右画一横、向上画一竖 | 打印的轨迹 x 增大 / y 增大；不对就改 `config.h` 的 `AXIS_*` |
| 14 | 识别速度 | `bench` | **≤ 100 ms**（NFR2-006）；超了把结果发给我 |
| 15 | 红外学习 | `ir learn`，原遥控器对准星头按一下 | 打印 `ir_learn ok:1`，绿闪 |
| 16 | 红外发射 | `ir test`，对准电视 | 电视有反应；量 5 m 正对、3 m ±30°（NFR2-004） |
| 17 | 发射电压 | 示波器看 +3V3，连续 `ir test` | 不复位（NFR2-007） |
| 18 | 学手势 | `ir save 0` → `gbegin 0 开电视` → 比划 5 次 → `train` → 比划 3 次验证 → `genable` → `gbind 0 0` | 之后按住比划电视有反应 |
| 19 | 真实识别率 | 录 3–5 个手势各 25 次 → `python tools/gesture_lab.py eval tools/data` | ≥ 95%（N-01） |

第 4、5、10、14、16、17、19 项结果记到 `04_测试/03_测试记录/`。
