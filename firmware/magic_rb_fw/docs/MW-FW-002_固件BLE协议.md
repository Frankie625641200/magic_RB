# MW-FW-002 魔法棒固件 BLE 协议 v1.0

| 项 | 内容 |
|---|---|
| 固件版本 | `1.0.0`（M1 底座 + M2 红外 + M3 手势识别），2026-10-13 |
| 读者 | APP 开发（Flutter，flutter_blue_plus） |
| 需求 | MW-PRD-003 v1.0（A-xx 为 APP 需求编号，F-xx 为固件需求编号） |
| 原则 | 魔法棒学完后**不依赖手机**：识别与发红外都在魔法棒本地完成。APP 负责配对、画手势、学红外、引导示范、管理手势库、显示记录 |

## 1. 广播与服务

| 项 | 值 |
|---|---|
| 设备名 | `magic_RB-XXXX`（XXXX = 蓝牙 MAC 后 4 位，区分多台，A-02） |
| 服务 UUID | `7f4a0001-3c2e-4b8a-9d1e-6d616769635f`（广播中携带，扫描时按它过滤） |
| CMD | `7f4a0002-3c2e-4b8a-9d1e-6d616769635f`：APP → 棒，write（带响应），UTF-8 JSON，一条命令一次写入 |
| EVT | `7f4a0003-3c2e-4b8a-9d1e-6d616769635f`：棒 → APP，notify，UTF-8 JSON，一个事件一次通知 |
| DATA | `7f4a0004-3c2e-4b8a-9d1e-6d616769635f`：棒 → APP，notify，二进制（见 §6） |
| 加密 | 绑定 + LE 安全连接（Just Works），系统可能弹配对确认 |
| **MTU** | **连接后第一件事请求 MTU 247**（Android：`requestMtu(247)`），否则 JSON 被截断到 20 字节；命令长度不要超过 240 字节 |

**连接顺序**：连接 → `requestMtu(247)` → 发现服务 → 订阅 EVT、DATA → （配对模式）等 `pair_req` /（已配对）5 s 内发 `auth`。

## 2. 配对与认证（KEY-07、KEY-08、A-04）

```mermaid
sequenceDiagram
  participant U as 用户
  participant W as 魔法棒
  participant A as APP
  U->>W: 长按采集键 5 s
  W-->>U: 蓝灯快闪（配对广播 60 s）
  A->>W: 连接、MTU 247、订阅 EVT / DATA
  W->>A: {"ev":"pair_req","timeout":30}
  A-->>U: 醒目提示"请在 30 秒内按一下魔法棒"+ 倒计时
  U->>W: 短按采集键
  W->>A: {"ev":"paired","token":"<32 位十六进制>"}
  W-->>U: 蓝灯常亮 2 s + 短振
  A-->>U: "配对成功"
  Note over A: 保存 token（与该设备 remoteId 绑定）
```

- 30 s 没按 → `{"ev":"pair_timeout"}` 并断开 → APP 提示"超时，请重试"。
- 以后每次连接：5 s 内发 `{"op":"auth","token":"…"}` → `auth_ok`；错误 / 超时 → `auth_fail`（`reason`: `token` / `timeout`）并断开 → APP 提示"需要重新配对（长按魔法棒 5 秒）"。
- 未认证时其他命令都回 `{"ev":"err","code":"E_AUTH"}`。
- 解除配对：APP 发 `unbind`，或用户长按 15 s。

## 3. 工作模式

| 模式 | 进入方式 | 按住采集键比划后 | 发红外 |
|---|---|---|---|
| `execute`（默认） | 开机 / `gesture_enable` / `gesture_cancel` / 断线 | 本地识别 → 命中就发绑定的红外码 → `exec` 事件 | ✅ |
| `learn` | `gesture_begin` | 作为示范，检查质量 → `demo` 事件 | ❌ |
| `validate` | `train` 成功后自动进入 | 识别但不发射 → `validate` 事件 | ❌ |
| `idle` | `mode` 命令 | 只报告采集质量 → `capture` 事件 | ❌ |

学习 / 验证中**手机断开**：魔法棒取消学习会话（半截不保存），回到 `execute`（F-07）。

## 4. 命令（APP → 棒，CMD）

所有 id 由 APP 分配：手势 `gid` 0–15，红外码 `ir` 0–31（先用 `gesture_list` / `ir_list` 查空位）。

### 4.1 设备

| op | 参数 | 回复事件 | 说明 |
|---|---|---|---|
| `auth` | `token` | `auth_ok` / `auth_fail` | 每次连接必须 |
| `info` | — | `info` | 设备页（A-06） |
| `mode` | `v`: execute / learn / validate / idle | `mode` | 一般不用直接调 |
| `imu_stats` | — | `imu_stats` | 调试 |
| `stream` | `on`: 1 / 0 | — | DATA 类型 1 原始数据流（调试 / 录数据） |
| `vibrate` | `ms`（可选） | — | 测试 |
| `led` | `v`: ok / reject / paired | — | 测试 |
| `unbind` | — | `unbound` 后断开 | 解除配对 |
| `factory_reset` | `confirm`: 1 | `ack` | 清空手势库与红外库（A-24、FR-094） |
| `sleep` | — | `sleep` | 立即深睡 |

### 4.2 红外（A-13 ~ A-16）

| op | 参数 | 回复事件 | 说明 |
|---|---|---|---|
| `ir_learn` | `timeout`（ms，默认 5000） | `ir_learn_wait`，然后 `ir_learn` | 打开接收头，等用户用原遥控器对准星头按一下 |
| `ir_cancel` | — | `ack` | 取消学习 |
| `ir_test` | `ir`（可选：不带 = 试发刚学到的码） | `ir_sent` | 试发（学习模式下也允许，是用户主动操作）；低电量回 `ack` `E_LOW_BATTERY` |
| `ir_save` | `ir`、`repeat`（1–10，默认 1） | `ir_saved` | 把刚学到的码存到编号 `ir` |
| `ir_repeat` | `ir`、`repeat` | `ack` | 改重复发送次数（FR2-043） |
| `ir_delete` | `ir` | `ack` | |
| `ir_list` | — | 若干 `ir_code` + `ir_list_end` | |

### 4.3 手势（A-08 ~ A-24）

| op | 参数 | 回复事件 | 说明 |
|---|---|---|---|
| `gesture_begin` | `gid`、`name`（≤ 20 字，不含 `"`）、`ir`（绑定的红外码编号，可后绑，未绑填 255） | `gesture_begun` + `mode` | 开始学一个手势，魔法棒进入 learn |
| `gesture_tpl` | `tpl`（128 个十六进制字符，见 §7） | `ack` | 下发 APP 画的形状模板（紧接 begin 发送） |
| `demo_undo` | — | `demo_undone` | 撤销最近一次示范（A-19） |
| `train` | — | `train` (+ `mode` validate) | 合格示范 ≥ 4 次后训练；成功后自动进入验证 |
| `gesture_enable` | — | `gesture_enabled` (+ `mode` execute) | 验证通过后保存启用（A-21） |
| `gesture_cancel` | — | `ack` + `mode` | 放弃本次学习 |
| `gesture_list` | — | 若干 `gesture` + `gesture_list_end` | 手势列表（A-23） |
| `gesture_delete` | `gid` | `gesture_deleted` | 删除（魔法棒同步删除，A-24） |
| `gesture_bind` | `gid`、`ir` | `ack` | 改绑定，不需重录（A-23） |
| `gesture_rename` | `gid`、`name` | `ack` | 改名 |

## 5. 事件（棒 → APP，EVT）

| ev | 字段 | 何时 |
|---|---|---|
| `info` | `fw` `hw` `mode` `imu`(off/booting/ready/fault) `imu_hz` `batt_mv` `batt_pct` `charging` `ext_power` `low` `gestures` `capacity` `paired` | 回复 `info` |
| `pair_req` / `paired` / `pair_timeout` | `timeout` / `token` | 配对 |
| `auth_ok` / `auth_fail` | `reason` | 认证 |
| `mode` | `v` | 模式切换 |
| `capture` | `id` `mode` `valid` `reason` `dur` `n` | 采集不合格（任何模式）或 idle 模式下每次采集 |
| `demo` | `gid` `ok` `reason` `count` `need`(5) `min`(4) `dist_tpl` `closed` | learn 模式每次合格采集（同时 DATA 类型 2 发轨迹） |
| `demo_undone` | `ok` `count` | |
| `train` | `ok` `n` `thr` `conflicts`（数组，冲突手势 gid）`err`（too_few_demos / no_session） | |
| `validate` | `match`（识别到的 gid，-1 = 没认出）`expect` `ok` `reason` `dist` `thr` `us` | validate 模式每次采集（同时 DATA 类型 2） |
| `gesture_begun` / `gesture_enabled` / `gesture_deleted` | `gid` `ok` | |
| `gesture` | `gid` `name` `ir`(-1 未绑) `closed` `thr` `hits` `ntpl` | 列表项 |
| `gesture_list_end` / `ir_list_end` | `count` | 列表结束 |
| `exec` | `gid`(-1 没认出) `name` `dist` `thr` `sent` `reason` `us` | execute 模式每次采集（手机在线时，A-25 记录） |
| `ir_learn_wait` | `timeout`（s） | 开始等遥控器 |
| `ir_learn` | `ok` `reason` `n` `freq` `dur_ms` | 红外学习结果 |
| `ir_sent` / `ir_saved` | `ok` / `ir` `ok` | |
| `ir_code` | `ir` `n` `freq` `repeat` | 列表项 |
| `ack` | `op` `ok` `err` | 无专门回复事件的命令 |
| `err` | `code`（E_AUTH / E_UNKNOWN_OP）`op` | |
| `sleep` / `unbound` | — | |

## 6. DATA 二进制包（小端）

| 类型（字节 0） | 结构 | 用途 |
|---|---|---|
| 1 原始数据 | `[1][N]` + N × `{u16 seq, u32 t_ms, i16 ax,ay,az (mg), i16 gx,gy,gz (0.1°/s)}`（每条 16 字节，N ≤ 6） | `stream on` 时 100 Hz |
| 2 轨迹 | `[2][序号][闭合][32 × {i8 x, i8 y}]`，坐标 ÷100 = 归一化坐标（约 −1…1，**y 向上**） | 每次示范 / 验证后，APP 把用户实际画出的轨迹和模板叠在一起显示 |

## 7. 画图模板编码（APP 必须与固件一致）

1. 画板记录单笔点序列（屏幕坐标，y 向下）。**先把 y 取反**（y = −y），使 y 向上。
2. 按**弧长**等距重采样为 **32 个点**（与快慢无关）。
3. 减去 32 点的平均值（居中）。
4. 除以 `max(宽, 高) / 2`（等比缩放，最大边 = 2，坐标约 −1…1）。
5. 每个坐标 ×100 四舍五入，限制在 −127…127，按 `x0 y0 x1 y1 … x31 y31` 排成 64 个有符号字节。
6. 每个字节转成两位十六进制（补码，如 −5 → `fb`），拼成 128 个字符。

参考实现（Dart）：`03_开发/02_APP/magic_rb_app/lib/gesture/template.dart`（与固件 `gesture.cpp` 逐步对应）。

**"太像了"检查（A-10）**：用同一 DTW 距离（Sakoe 带宽 6，平均点距离）。闭合形状（首尾距离 < 0.6）比较时起笔点无关（试所有起点），**不翻转方向**（顺 / 逆时针是不同手势）。建议距离 < 0.25 提示"太像了"。

## 8. 原因码 → APP 文案

| 来源 | reason | 文案 |
|---|---|---|
| capture | too_short | 太快了，慢一点（至少 0.3 秒） |
| | too_long | 太久了，2 秒内画完 |
| | no_still | 按下后先停一下再画 |
| | saturated | 动作太猛了，轻一点 |
| | frame_gap / too_few | 数据不完整，请再来一次 |
| | imu_not_ready | 传感器准备中，请稍等几秒 |
| | too_small | 动作太小了，画大一点 |
| demo | not_like | 和画的形状不太像，再试一次 |
| | reversed | 方向画反了，按画板上的方向画 |
| | full | 示范已够，请点"完成" |
| train.err | too_few_demos | 至少需要 4 次合格示范 |
| validate / exec | unknown | 没认出来 |
| | ambiguous | 和另一个手势太像，认不准 |
| | empty | 还没有学会任何手势 |
| exec | sent | 已发送 |
| | low_battery | 电量低，已识别但没有发射，请充电 |
| | no_ir | 这个手势还没绑定遥控命令 |
| | ir_missing / ir_error | 遥控码丢失或发射失败，请重新学习 |
| ir_learn | timeout | 没收到信号：遥控器对准星星，距离 5–10 cm，再按一次 |
| | too_short | 信号太短，按住遥控器按键久一点 |
| | too_long | 信号太长（可能是特殊遥控器），换一个按键试试 |
| ack.err | E_LOW_BATTERY | 电量低，不能发射 |
| | E_NO_CODE | 还没有学到遥控码 |
| | E_TPL / E_ARG | 参数错误（APP 内部错误） |

## 9. 一次完整的学手势流程

```mermaid
sequenceDiagram
  participant A as APP
  participant W as 魔法棒
  A->>W: ir_learn
  W-->>A: ir_learn_wait
  Note over W: 用户用原遥控器对准星头按一下
  W-->>A: ir_learn {ok:1,n:67}
  A->>W: ir_test
  W-->>A: ir_sent {ok:1}
  Note over A: 用户确认家电有反应
  A->>W: ir_save {ir:3}
  W-->>A: ir_saved
  A->>W: gesture_begin {gid:2,name:"开电视",ir:3}
  A->>W: gesture_tpl {tpl:"..."}
  loop 5 次（最少 4 次）
    Note over W: 用户按住采集键比划 → 松开
    W-->>A: demo {ok, reason, count} + DATA 轨迹
  end
  A->>W: train
  W-->>A: train {ok:1, conflicts:[]} + mode validate
  loop 2–3 次
    W-->>A: validate {ok}
  end
  A->>W: gesture_enable
  W-->>A: gesture_enabled + mode execute
```
