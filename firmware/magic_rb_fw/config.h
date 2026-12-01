// magic_RB 魔法棒固件 —— 引脚与参数配置
// 硬件基线：主板 v0.4（MW-HW-001 §5）；需求基线：MW-PRD-003 v1.0
#pragma once
#include <Arduino.h>

#define FW_VERSION      "1.0.1"
#define HW_VERSION      "MainBoard v0.4"
#define DEVICE_NAME     "magic_RB"

// ---------------- 引脚（ESP32-S3-WROOM-1-N8R8）----------------
#define PIN_KEY         4     // SW1 采集键，低有效，可从深睡唤醒（KEY_CAP）
#define PIN_LED_R       5     // RGB 共阳，阴极低有效（经 1 kΩ）
#define PIN_LED_G       6
#define PIN_LED_B       7
#define PIN_MOTOR       15    // 马达 PWM，高 = 振动（Q1 AO3400A）
// 前端板 v0.3 的 U4 封装做成了镜像：设计上的 IR_RX 网络实际接到 TSOP 的 VS，RX_VCC 网络（R21→IO16）实际接到 OUT。
// 置 1 = 固件对换两脚角色（IO21 供电、IO16 读输出）作为临时绕过；改版修正封装后改回 0。
// 注意：RX_VCC 上的 C21/C22 此时挂在 OUT 上，会把信号滤掉，必须拆掉 C21、C22 才能正常学习。
#define FRONT_U4_SWAPPED 1
#if FRONT_U4_SWAPPED
#define PIN_IR_RX_PWR   21    // 红外接收头供电（实际接 U4 VS）
#define PIN_IR_RX       16    // 红外接收（经 R21 接 U4 OUT）
#else
#define PIN_IR_RX_PWR   16    // 红外接收头供电（M2 使用）
#define PIN_IR_RX       21    // 红外接收（M2 使用）
#endif
#define PIN_IMU_TX     17    // UART1 TX → IMU 模块 RX
#define PIN_IMU_RX      18    // UART1 RX ← IMU 模块 TX
#define PIN_CHG_N       9     // 充电中（低有效，开漏）
#define PIN_PGOOD_N     10    // 外部电源正常（低有效，开漏）
#define PIN_IMU_EN      11    // IMU 电源开关，高 = 上电（MW-CR-003）
#define PIN_IR_TX      2     // 红外发射（M2 使用）
#define PIN_VBAT_ADC    1     // 电池电压，分压 1/2

// ---------------- IMU ----------------
#define IMU_BAUD            115200
#define IMU_RATE_HZ         100     // FR-100
#define IMU_BOOT_MS         5000    // 模块启动约 5 s（FR-009）
#define IMU_READY_FRAMES    20      // 连续有效帧数达到后才算就绪
#define IMU_TIMEOUT_MS      200     // 超过此时间无帧判为掉线（FR-048）
#define IMU_ACC_SAT_G       15.5f   // 饱和判定（量程 ±16 g）
#define IMU_GYR_SAT_DPS     1950.0f // 饱和判定（量程 ±2000 °/s）

// ---------------- 按键（MW-REV-006 / MW-PRD-003 KEY-01~17）----------------
#define KEY_DEBOUNCE_MS     25
#define KEY_SHORT_MAX_MS    500     // 短按 < 0.5 s
#define KEY_CAPTURE_MIN_MS  300     // 采集有效 0.3–2 s
#define KEY_CAPTURE_MAX_MS  2000
#define KEY_LONG_MS         5000    // 长按 5 s：进入配对
#define KEY_XLONG_MS        15000   // 超长按 15 s：清除配对
#define KEY_STUCK_MS        20000   // 连续按住 20 s：判误触，忽略并深睡
// KEY-12 两步确认（防包里压住误清配对）：评审建议补充，产品负责人未确认，默认关闭
#define KEY_CLEAR_TWO_STEP  0
#define KEY_CLEAR_CONFIRM_MS 5000

// ---------------- 电源 ----------------
#define VBAT_DIVIDER        2.0f
#define VBAT_LOW_MV         3400    // 低电：禁止发射（FR2-045）
#define VBAT_CUTOFF_MV      3300    // 关机进深睡
#define VBAT_HYST_MV        80
#define IDLE_SLEEP_MS       60000   // 无操作 60 s 深睡（KEY-10）

// ---------------- 反馈 ----------------
#define MOTOR_PULSE_MS      80      // 短振（F-22）
#define MOTOR_DUTY          200     // 0–255

// ---------------- 采集缓冲 ----------------
#define CAPTURE_MAX_SAMPLES 256     // 2 s × 100 Hz + 余量
#define BASELINE_SAMPLES    20      // 起手静止基线 0.2 s（F-12）
#define BASELINE_GYR_DPS    25.0f   // 基线期间角速度阈值

// ---------------- 手势识别（M3）----------------
// IMU 安装方向（外壳 v0.2：模块 +Y 指向棒尖，+Z 朝上，+X 朝右）。装配后用 "traj" 命令验证：
// 向右画一横 → 轨迹 x 应为正；向上画一竖 → y 应为正。不对就改下面的轴号和符号。
#define AXIS_RIGHT        0       // 0 = 模块 X，1 = Y，2 = Z
#define AXIS_RIGHT_SIGN   (+1)
#define AXIS_UP           2
#define AXIS_UP_SIGN      (+1)
#define GRAVITY_SAMPLES   5       // 起手前几个采样估计重力方向（去横滚）
#define MIN_PATH_DEG      12.0f   // 轨迹总长小于 12° 视为没有动作
#define CLOSED_RATIO      0.30f   // 首尾距离 < 0.3 × 尺寸 → 闭合形状（起笔点无关）
#define DTW_BAND          6       // DTW Sakoe 带宽（点）
#define SHIFT_FINE        1       // 闭合形状：欧氏距离选最佳起点后，左右各 1 个位置再做 DTW
#define AUG_ROT_DEG       12.0f   // 训练旋转增强 ±12°（T-03）
#define AUG_ASPECT        0.80f   // 训练压扁增强：横向 / 纵向 ×0.8（圈画成椭圆，T-04）
#define AUG_ASPECT_DEMOS  2       // 前 2 个示范做压扁增强
#define AUG_TRIM          0.15f   // 闭合形状截掉末尾 15%（圈没闭合 / 有缺口，T-04）
#define AUG_TRIM_DEMOS    3       // 前 3 个示范做截尾增强
#define DEMO_MIN          4       // 最少示范次数（FR2-024）
#define DEMO_MAX          8       // 最多示范（含补录，Q5）
#define SHAPE_TOL         0.55f   // 示范与画图模板差异容忍度（只拦明显画错，F-32）
#define THR_SCALE         1.6f    // 阈值 = 示范间最大留一距离 × 1.6
#define THR_MIN           0.12f
#define THR_MAX           0.45f
#define RECO_MARGIN       0.85f   // 最佳 / 次佳（不同手势）距离比超过 0.85 判为"太接近"拒识（FR-072）
