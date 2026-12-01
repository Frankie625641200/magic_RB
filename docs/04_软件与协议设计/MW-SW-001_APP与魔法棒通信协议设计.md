# MW-SW-001 APP 与魔法棒通信协议设计

| 项目 | 内容 |
|---|---|
| 文档编号 | MW-SW-001 |
| 版本 | v0.1（草案） |
| 依据 | 产品评审 PPT v0.4（P10–P14、P18、P19、P22、P44–P49）；IMU 模块串口协议摘要（`99_参考资料/IMU模块/通信协议/通信协议.xlsx`） |
| 关联需求 | MW-PRD-001 FR-001~FR-106、NFR-004、NFR-010、NFR-011 |
| 状态 | 草案。PPT P48 标题为"协议提案"：首轮前台 APP 匹配，后续可换成端侧匹配 |

> 标注约定：**来源: Pxx** 为 PPT 依据；**【建议草案】** 为本文为落地开发给出的建议，PPT 中没有，需评审确认；**【待确认】** 为 PPT 标为待定的内容。

---

## 1. 系统分工（来源: P9、P14、P22、P48）

```mermaid
flowchart LR
    IMU[六轴 IMU 模块<br/>UART 115200] -->|0x04 原始数据帧| MCU[魔法棒 ESP32-S3 候选<br/>帧校验/时间戳/按键/反馈]
    MCU <-->|BLE 首轮| APP[手机 APP<br/>预处理/匹配/拒识/配置管理]
    APP -->|执行事件| GW[模拟网关<br/>去重/TTL/回执]
    GW -.->|二期| HA[红外 / 米家 / Wi-Fi 网关]
```

| 侧 | 首轮职责 | 来源 |
|---|---|---|
| 魔法棒 | IMU 采样与帧校验、到达时间记录、采集键区间声明、工作模式与状态确认、配置原子替换、LED/振动反馈 | P9、P10、P19、P40、P44 |
| APP | 状态/指令/示范管理、预处理、KNN 匹配与拒识、验证、配置生成与同步、事件生成与结果展示 | P14、P15、P48 |
| 执行端（模拟网关） | 校验状态/版本、事件去重、过期丢弃、返回回执 | P19、P38、P45 |

后续可将匹配迁移至端侧（TFLite Micro 候选），需目标硬件测试（来源: P13、P14、P28）。

---

## 2. 设备工作模式（来源: P18、P48）

| 模式 | 含义 | 允许 | 禁止 | 来源 |
|---|---|---|---|---|
| IDLE | 已连接、未进入学习/执行；或切换、断线恢复中 | 读取能力、查询版本、同步配置 | 执行事件 | P18、P48 |
| LEARN | 采样并保存示范 | 采样流、示范保存 | 执行事件 | P18、P39、P48 |
| VALIDATE | 试识别 | 采样流、只显示识别结果 | 执行事件 | P15、P18、P48 |
| EXECUTE | 当前状态已确认 | 采集有效、匹配通过后发送事件 | 未确认状态 / 版本不符时执行 | P18、P48 |

```mermaid
stateDiagram-v2
    [*] --> IDLE: 连接 + 实体确认 + 模块就绪
    IDLE --> LEARN: APP 开始学习
    LEARN --> IDLE: 完成 / 取消草稿
    IDLE --> VALIDATE: APP 开始验证
    VALIDATE --> IDLE: 验证结束
    IDLE --> EXECUTE: 状态确认回执 (state_id + config_version 一致)
    EXECUTE --> IDLE: 切换状态请求 / 同步新配置 / 进入学习
    EXECUTE --> IDLE: APP 后台 / 锁屏
    LEARN --> DISCONNECTED: 断线
    VALIDATE --> DISCONNECTED: 断线
    EXECUTE --> DISCONNECTED: 断线
    IDLE --> DISCONNECTED: 断线
    DISCONNECTED --> IDLE: 重连 + 读取固件/配置版本 + 确认状态
```

规则：
1. 学习与验证模式禁止执行事件（P48）。
2. 切换、断线：停止执行并取消未完成采集；同步确认后恢复（P18）。
3. `DISCONNECTED` 为 APP 侧视图状态，设备侧断线后进入 IDLE 并关闭执行开关（P46）。设备侧断线后的具体行为细节【建议草案】。

---

## 3. 消息类型与字段（来源: P48）

### 3.1 PPT 定义的消息（必要字段与处理规则）

| 消息 | 必要字段 | 处理规则 | 来源 |
|---|---|---|---|
| 能力 / 就绪 | 硬件、固件、采样率、轴系、就绪 | 实际检查后允许采集 | P48、P37 |
| 采样流 | 会话、状态、序号、到达时间、6 通道 | 分片排序，漏包报警，单位统一 | P48 |
| 工作模式 | IDLE / LEARN / VALIDATE / EXECUTE | 学习与验证禁执行事件 | P48 |
| 状态确认 | state_id、config_version、model_version | 版本与状态相符才允许执行 | P48 |
| 执行事件 | event_id、指令、状态/配置版、TTL | 去重，过期丢弃，无自动补发 | P48 |

有效载荷约 1.8 kB/s（100 Hz、16 位六通道 + 时间/序号），实际吞吐与延迟另测（来源: P48）。

### 3.2 完整消息清单【建议草案】

在 P48 五类消息基础上，按 P37、P40、P44、P45、P47、P49 的流程补充。

| msg_type | 名称 | 方向 | 字段 | 依据 |
|---|---|---|---|---|
| 0x01 | CAP_REQ | APP→棒 | — | P37 |
| 0x02 | CAP_RSP | 棒→APP | sensor_type, hw_ver, fw_ver, sample_rate_hz, axis_map, imu_mount_ver, state_id, config_version, model_version, battery_pct, ready | P37、P48、P22 |
| 0x03 | READY_IND | 棒→APP | ready(0/1), reason（启动中 / 帧异常 / 掉线 / 饱和） | P10、P41 |
| 0x10 | MODE_SET | APP→棒 | mode, session_id | P48 |
| 0x11 | MODE_ACK | 棒→APP | mode, result | P48 |
| 0x20 | CAPTURE_BEGIN | 棒→APP | session_id, capture_seq, t_start | P40（按下采集键） |
| 0x21 | SAMPLE_CHUNK | 棒→APP | session_id, state_id, capture_seq, chunk_seq, first_sample_seq, n, [arrive_ts_ms, ax, ay, az, gx, gy, gz] × n | P48 |
| 0x22 | CAPTURE_END | 棒→APP | session_id, capture_seq, t_end, total_samples, lost_frames, crc_err_frames, end_reason（正常松开 / 超长 / 异常） | P40、P41 |
| 0x30 | STATE_SWITCH_REQ | APP→棒 | state_id, config_version | P19 |
| 0x31 | STATE_CONFIRM | 棒→APP | state_id, config_version, model_version, result | P19、P48 |
| 0x40 | CFG_BEGIN | APP→棒 | state_id, config_version, model_version, total_len, sample_checksum, cfg_crc32 | P44 |
| 0x41 | CFG_CHUNK | APP→棒 | offset, data | P44 |
| 0x42 | CFG_COMMIT | APP→棒 | config_version | P44 |
| 0x43 | CFG_RESULT | 棒→APP | active_state_id, active_config_version, result / 错误码 | P19、P44 |
| 0x44 | VERSION_QUERY | APP→棒 | — | P44、P49 |
| 0x50 | EXEC_EVENT | APP→网关 | event_id, command_id, state_id, config_version, ttl_ms, created_ts | P45、P48 |
| 0x51 | EXEC_ACCEPT | 网关→APP | event_id, accepted / 拒绝原因 | P45 |
| 0x52 | EXEC_RECEIPT | 网关→APP | event_id, device_result | P45 |
| 0x60 | DATA_ERASE_REQ | APP→棒 | scope（全部 / 状态） | P47 |
| 0x61 | DATA_ERASE_RSP | 棒→APP | result | P47 |
| 0x7F | ERROR_IND | 双向 | err_code, detail | P49 |

### 3.3 通用帧格式【建议草案】

BLE 应用层帧（小端）：

| 偏移 | 长度 | 字段 | 说明 |
|---|---|---|---|
| 0 | 1 | ver | 协议版本，初值 0x01 |
| 1 | 1 | msg_type | 见 3.2 |
| 2 | 2 | seq | 消息序号，用于应答配对与漏包检测 |
| 4 | 2 | len | payload 长度 |
| 6 | len | payload | — |
| 6+len | 2 | crc16 | CRC-16/CCITT-FALSE，覆盖 ver..payload |

SAMPLE_CHUNK 单样本 16 字节【建议草案】：arrive_ts_ms(uint32) + 6 × int16 原始值，单位换算在 APP 侧统一完成（见第 8 章）。100 Hz 时约 1.6 kB/s + 帧头开销，与 P48 的约 1.8 kB/s 量级一致。

---

## 4. 配置同步与原子替换（来源: P19、P43、P44、P49）

### 4.1 规则

| 编号 | 规则 | 来源 |
|---|---|---|
| SYNC-01 | 切换请求：APP 下发 state_id 与 config_version；状态未确认期间禁用执行 | P19 |
| SYNC-02 | 候选配置含 state_id、config_version、模型版本、样本校验值与指令映射 | P44 |
| SYNC-03 | 设备完整接收并校验后一次替换；不能边上传边执行 | P19、P44 |
| SYNC-04 | 设备返回实际生效版本；收到版本与状态回执后 APP 才显示"已启用" | P19、P44 |
| SYNC-05 | 超时：保留旧配置，新版本不生效；查询实际版本后原子重传，禁止猜测 | P44、P49 |
| SYNC-06 | 删除指令后原子更新整份状态配置；设备收到完整新版前不允许局部生效 | P11、P43 |
| SYNC-07 | 重连后核对当前配置版本，确认状态后再允许同步启用 | P19、P46 |

### 4.2 时序

```mermaid
sequenceDiagram
    participant A as APP
    participant W as 魔法棒
    A->>W: MODE_SET(IDLE)  执行关闭
    A->>W: CFG_BEGIN(state_id, config_version, model_version, sample_checksum, cfg_crc32)
    loop 分片
        A->>W: CFG_CHUNK(offset, data)
    end
    A->>W: CFG_COMMIT(config_version)
    Note over W: 写入备用区 → 整体 CRC 校验 → 一次性切换指针<br/>（旧配置在切换前始终有效）
    alt 校验通过
        W-->>A: CFG_RESULT(active_state_id, active_config_version, OK)
        A->>A: 显示"已启用"
    else 校验失败 / 超时
        W-->>A: CFG_RESULT(旧版本, ERR) 或无回应
        A->>W: VERSION_QUERY
        W-->>A: CAP_RSP(当前实际版本)
        A->>W: 从 CFG_BEGIN 起原子重传
    end
```

"备用区 + 指针切换"为实现建议【建议草案】；同步超时数值 PPT 未给出【待确认】。

### 4.3 配置内容【建议草案】

| 字段 | 说明 |
|---|---|
| state_id | 状态编号 |
| config_version | 单调递增 |
| model_version / preprocess_version / encoder_version / imu_mount_version | 各自独立版本（P22） |
| commands[] | command_id（动作 ID，改名不变，P43）、name、target_id、action、params |
| sample_checksum | 示范样本校验值（P44） |
| reject_threshold | 拒识阈值（P11） |

首轮匹配在 APP 侧，设备端主要需要 state_id / config_version / model_version 与 commands 映射以完成状态确认；端侧匹配时再下发模板/特征。

---

## 5. 执行事件、去重与 TTL（来源: P19、P45、P48、P49）

| 编号 | 规则 | 来源 |
|---|---|---|
| EVT-01 | 事件内容：状态、版本、指令及事件编号（event_id 唯一） | P19、P48 |
| EVT-02 | 每个事件有过期时间（TTL），过期丢弃 | P45、P48 |
| EVT-03 | 执行端拒绝旧版本事件和重复事件；对重复事件只执行一次 | P19、P45 |
| EVT-04 | 无自动补发；断线期间的动作重连后不补发 | P46、P48 |
| EVT-05 | 未知动作 / 拒识不发送事件，不用最高票强制执行 | P45 |
| EVT-06 | 识别结果、网关受理、设备回执分别展示；无回执显示"未知" | P45 |
| EVT-07 | 网关未授权 / 无回执：不盲目重发增量动作 | P49 |

执行端去重算法【建议草案】：

```
on EXEC_EVENT(e):
    if e.state_id != active_state_id or e.config_version != active_config_version: reject(E_VER_MISMATCH)
    if now - e.created_ts > e.ttl_ms: drop(E_EVT_EXPIRED)
    if e.event_id in dedup_cache: return cached_result      # 只执行一次
    dedup_cache.put(e.event_id, ttl = e.ttl_ms)               # 缓存保留至少一个 TTL
    result = execute(e); return result
```

event_id 建议 128 位随机值或 (device_id, boot_counter, counter) 组合【建议草案】；TTL 数值【待确认】，应与 NFR-004 延迟目标一同标定。

---

## 6. 错误码表（来源: P41、P49）

P49 要求"开发时按同一错误码映射 UI、日志和重试动作"，PPT 给出情况、APP 显示与恢复操作，未给出数值编码；下表的编码为【建议草案】。

| 错误码 | 情况 | APP 显示 | 恢复操作 | 来源 |
|---|---|---|---|---|
| E1001 | 蓝牙权限拒绝 | 蓝牙不可用 | 系统权限设置 | P36、P49 |
| E1002 | 设备已被绑定 | 需要解除原绑定 | 持有人确认解绑 | P49 |
| E1003 | 扫描超时（建议 10 s） | 未发现设备 | 重试 / 检查设备是否开机 | P36 |
| E1004 | 实体确认超时（30 s） | 未确认设备 | 重新发起确认 | P37 |
| E2001 | 模块未就绪（启动约 5 s 内） | 等待传感器 | 等待稳定 | P37、P49 |
| E2002 | 帧损坏（校验失败） | 本次示范无效 | 重新录入，计数不变 | P41、P49 |
| E2003 | 帧间隔异常 / 丢帧 | 本次示范无效 | 重新录入 | P41 |
| E2004 | 传感器饱和 | 采集停止 | 停止采集，不启用配置 | P41 |
| E2005 | 传感器掉线 | 采集停止 | 停止采集，不启用配置 | P41 |
| E3001 | 动作过短 | 示范无效 | 保留旧草稿，重录 | P41 |
| E3002 | 超过采集上限 | 示范无效 | 保留旧草稿，重录 | P41 |
| E3003 | 中途松开异常 | 示范无效 | 保留旧草稿，重录 | P41 |
| E3004 | 静止基线不合格 | 请保持静止 | 重新开始基线 | P40 |
| E3101 | 指令相似（同状态冲突） | 显示候选冲突 | 换动作、补录、调整库后重测 | P41、P49 |
| E3102 | 未知动作（拒识） | 拒识，请重试 | 重做动作；不强制执行 | P45、P49 |
| E4001 | 同步超时 | 未启用新版本 | 查询设备版本，原子重传 | P44、P49 |
| E4002 | 版本错配 | 未启用新版本 | 查询设备版本，原子重传 | P49 |
| E4003 | 配置校验失败 | 未启用新版本 | 原子重传 | P44 |
| E4004 | 状态未确认 | 等待设备确认 | 等待回执 | P19、P38 |
| E5001 | APP 后台 / 锁屏 | 执行关闭，当前动作取消 | 回前台、重连与确认 | P46、P49 |
| E5002 | 断线 | 执行关闭，当前动作取消 | 重连与确认 | P46、P49 |
| E6001 | 网关未授权 | 未发送 | 重新授权 | P49 |
| E6002 | 无回执 | 结果未知 | 不盲目重发增量动作 | P45、P49 |
| E6003 | 事件过期（TTL） | 未执行 | 重新做动作 | P45 |
| E6004 | 事件重复 | （仅日志） | 无 | P45 |

---

## 7. BLE GATT 划分【建议草案】

PPT 仅规定"首轮 BLE 配对、状态配置及学习，样本传输"与"BLE 加密/绑定配合实体确认"（P22、P37），未定义 GATT。以下划分为开发建议，UUID 待分配。

| 服务 | UUID | 特征 | 属性 | 用途 | 对应消息 |
|---|---|---|---|---|---|
| Device Information | 0x180A（标准） | Manufacturer / Model / HW Rev / FW Rev | Read | 硬件版、固件版 | CAP_RSP 部分字段 |
| Battery | 0x180F（标准） | Battery Level 0x2A19 | Read / Notify | 电量 | P37 |
| MW Control | 128 位自定义（待分配） | **Control Point** | Write（带应答）/ Indicate | MODE_SET、STATE_SWITCH_REQ、VERSION_QUERY、CAP_REQ 等命令及应答 | 0x01、0x10、0x30、0x44 |
| | | **Status** | Read / Notify | 当前模式、state_id、config_version、model_version、ready、错误码 | 0x02、0x03、0x31、0x7F |
| | | **Config Transfer** | Write / Write Without Response | CFG_BEGIN / CFG_CHUNK / CFG_COMMIT 分片 | 0x40–0x42 |
| | | **Config Result** | Indicate | CFG_RESULT | 0x43 |
| MW Sensor | 128 位自定义（待分配） | **Sample Stream** | Notify | CAPTURE_BEGIN / SAMPLE_CHUNK / CAPTURE_END | 0x20–0x22 |
| | | **Capture Control** | Write | 采集参数（采样率、最大时长） | — |

建议：
- 自定义服务特征全部要求加密（Encrypted / Authenticated），未完成实体确认前拒绝写入（P37）。
- 申请 MTU ≥ 185，以每 100 ms 一个 SAMPLE_CHUNK（10 样本 × 16 B）为起点，实测吞吐与延迟（P48）。
- 网关事件（0x50–0x52）首轮在 APP 与模拟网关之间传递，不经过魔法棒 GATT。

---

## 8. IMU 模块串口协议解析（来源: IMU 协议摘要；P5、P10、P55）

### 8.1 接口与模块参数

| 项 | 值 | 备注 |
|---|---|---|
| UART | 115200 bps | 首轮使用；MCU TX → 模块 RX，GND 共地（P55） |
| IIC | 地址 0x23，100 kHz | 备选 |
| 引脚（串口侧） | RX / TX / GND / 5V | — |
| 引脚（IIC 侧） | SDA / SCL / GND / 3V3 | — |
| 供电 | 5 V 或 3.3 V，工作电流 11 mA | 引脚、逻辑电平须查实物【待确认】（P6） |
| 启动时间 | 5000 ms | 就绪前不允许采集（P10、P37） |
| 尺寸 | 24.6 × 31 mm，带针高 13 mm | P5、P62 |
| 输出频率 | 默认 25 Hz，可设 10–100 Hz | 首轮试 100 Hz（P5、P10） |

### 8.2 帧格式（小端）

| 字段 | 长度 | 说明 |
|---|---|---|
| 帧头 | 2 | 0x7E 0x23 |
| 长度 | 1 | 长度字段的计算范围（整帧 / 数据段）以 `通信协议.xlsx` 为准【待确认】 |
| 功能字 | 1 | 例如 0x04 原始数据、0x60 设置输出频率 |
| 数据 | N | 小端 |
| 校验 | 1 | 从包头开始逐字节累加，取低 8 位 |

### 8.3 关键功能字

| 功能字 | 方向 | 内容 | 说明 |
|---|---|---|---|
| 0x60 | MCU→模块 | 设置输出频率：参数 1 为频率（10–100 Hz），参数 2 = 0x5F | 参数 2 的含义（固定校验键 / 保存标志）以协议文档为准【待确认】 |
| 0x04 | 模块→MCU（自动返回） | 原始数据：ACCEL x/y/z、GYRO x/y/z、MAG x/y/z，均为 int16 | 本项目为六轴版本，MAG 字段是否有效需实物确认，算法只使用前 6 通道（P5） |

0x04 数据段 9 × int16 = 18 字节；若长度字段不含额外字节，整帧约 2+1+1+18+1 = 23 字节。100 Hz 下约 2.3 kB/s，占 115200 bps（约 11.5 kB/s 有效字节率）约 20%，链路余量充足。具体帧长以实测为准。

### 8.4 单位换算

```
accel_g      = raw_accel * 16.0 / 32767
gyro_rad_s   = raw_gyro  * (2000.0 / 32767) * (PI / 180)
```

与 P10 "加速度 g、角速度 rad/s，共 6 通道"一致。

### 8.5 解析状态机（固件）【建议草案】

```mermaid
stateDiagram-v2
    [*] --> WAIT_H1
    WAIT_H1 --> WAIT_H2: 0x7E
    WAIT_H1 --> WAIT_H1: 其他
    WAIT_H2 --> READ_LEN: 0x23
    WAIT_H2 --> WAIT_H1: 其他
    READ_LEN --> READ_FUNC: 长度合法
    READ_LEN --> WAIT_H1: 长度非法 (crc_err++)
    READ_FUNC --> READ_DATA
    READ_DATA --> CHECK: 收满
    CHECK --> EMIT: 累加和低字节匹配
    CHECK --> WAIT_H1: 不匹配 (crc_err++)
    EMIT --> WAIT_H1: 打到达时间戳 / 计算间隔 / 序号++
```

完整性要求（P10、P41）：
- 每帧记录 MCU 侧到达时间（ms 或 µs），计算到达间隔；间隔超过 1.5 × 标称周期计为"间隔异常"【阈值为建议草案】。
- 统计 crc_err、长度错误、间隔异常，随 CAPTURE_END 上报。
- 启动 5 s 内、或连续若干帧无数据（掉线）时上报未就绪 / 掉线；任一轴达到 ±32767 视为饱和（P41）。
- 配置 0x60 = 100 Hz 后，实测实际到达间隔（P5）。

---

## 9. 数据预处理（来源: P10、P40）

| 步骤 | 内容 | 来源 | 状态 |
|---|---|---|---|
| 1 就绪检查 | 模块启动约 5 s，数据就绪后才允许采集 | P10、P37 | 提议 |
| 2 静止基线 | 按住采集键后先检查就绪、帧率和基线，再做动作 | P40 | 提议 |
| 3 完整性 | 帧头、长度、累加校验；到达时间、间隔与异常 | P10 | 提议 |
| 4 单位 | 加速度 g、角速度 rad/s，共 6 通道 | P10 | 提议 |
| 5 有效段 | 约 0.3–2 秒；过短 / 超上限判为不完整 | P10、P40、P41 | 暂试【待确认】 |
| 6 重采样 | 统一重采样为 128 × 6 | P10、P13 | 提议 |
| 7 时长 | 保留原始时长作为额外特征 | P10、P13 | 提议 |
| 8 轴向 | 统一轴方向（与 IMU 安装版本关联） | P10、P22、P33 | 提议 |
| 9 标签 | 状态、指令、用户、会话 | P10 | 提议 |

重采样方法（线性插值）为【建议草案】。

---

## 10. 算法路线（来源: P11–P14、P28）

| 路线 | 新增一条指令 | 当前审核问题 | 参考工具 | 来源 |
|---|---|---|---|---|
| 特征 KNN（基线） | 保存个人样本及统计特征 | 少样本、拒识、状态隔离 | scikit-learn | P11、P14、P28 |
| DTW-KNN | 保存时序模板及标签 | 速度变化与比较耗时 | tslearn | P12、P14、P28 |
| 神经网络特征 + KNN | 固定编码器，新增示范特征 | 泛化、未知动作、版本兼容 | TFLite Micro（端侧候选） | P13、P14、P28 |

### 10.1 特征 KNN（P11）
- 每条指令先试 8–12 次自然动作，质量通过后保存【待确认】。
- 只取当前状态的样本，比较统计特征，先试 k = 3。
- 拒识：距离过大或候选接近则重试；单指令状态也必须有负样本阈值。
- 新指令新增标签与样本；删除后原子更新整份状态配置。

### 10.2 DTW-KNN（P12）
- 比较多通道随时间的变化，适合评估自然速度差异。
- 限制对齐窗口与序列长度；模板增多后测延迟和内存。
- 同状态新动作与旧动作近似时提示换动作或重新示范。
- 选用依据：同一测试集比较误识和误拒，确认收益后再增加复杂度。

### 10.3 神经网络特征（P13）【候选】
- 输入 128 × 6 惯性时序，时长作为额外特征另行比较。
- 小型 1D CNN 输出例如 32 维特征，不固定指令数量；个人示范编码后交给当前状态 KNN / 距离匹配层。
- 多用户数据训练并测未知动作拒识，验证后再做端侧量化。
- 网络更新后重新编码原始样本或补录；新增指令无需重新训练整个网络；新旧嵌入不混用（P14、P47）。

### 10.4 部署位置
第一轮在 APP 侧匹配，结构稳定后再验证端侧（P14、P48）。注意 NFR-004 的指标名为"端侧判定延迟 p95 ≤ 200 ms"，首轮 APP 侧匹配时该延迟的起止点需在测试计划中定义【待确认】。

---

## 11. 待确认事项

| 编号 | 事项 | 来源 |
|---|---|---|
| SW-TBD-01 | IMU 帧长度字段范围、0x60 参数 2（0x5F）含义 | 协议摘要 |
| SW-TBD-02 | 六轴版本 0x04 帧中 MAG 字段是否有效 / 是否占位 | P5、协议摘要 |
| SW-TBD-03 | 模块串口侧 5V 引脚能否直接接 3.3 V；UART 逻辑电平 | P6、P55 |
| SW-TBD-04 | 事件 TTL、同步超时、帧间隔异常阈值 | P44、P45 |
| SW-TBD-05 | GATT UUID 分配与 MTU | — |
| SW-TBD-06 | 拒识阈值标定方法、k 值、DTW 窗口 | P11、P12 |
| SW-TBD-07 | 判定延迟测量起止点（APP 侧匹配时） | P17 |
