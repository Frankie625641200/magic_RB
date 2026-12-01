#include "imu.h"
#include "config.h"

// 协议（G:/IMU/通信协议/通信协议.xlsx）：
//   帧 = 0x7E 0x23 LEN FUNC DATA... CSUM；LEN = 整帧字节数；CSUM = 前面所有字节累加的低 8 位；小端
//   0x04 原始数据：acc/gyro/mag int16 ×9，acc×16/32767 g，gyro×2000/32767 °/s
//   0x60 设置输出频率：7E 23 07 60 Hz 5F CSUM

static HardwareSerial &IMU = Serial1;
static ImuState s_state = IMU_OFF;
static uint32_t s_powerOnMs = 0, s_lastFrameMs = 0, s_rateWinMs = 0, s_rateWinFrames = 0;
static uint32_t s_goodRun = 0, s_lastCfgMs = 0;
static uint16_t s_seq = 0;
static ImuSample s_last;
static bool s_hasLast = false;
static ImuStats s_stats;
static void (*s_cb)(const ImuSample &) = nullptr;

static uint8_t s_buf[64];
static uint8_t s_len = 0;

static void sendCmd(uint8_t func, uint8_t p1, uint8_t p2) {
  uint8_t f[7] = {0x7E, 0x23, 0x07, func, p1, p2, 0};
  uint16_t sum = 0;
  for (int i = 0; i < 6; i++) sum += f[i];
  f[6] = sum & 0xFF;
  IMU.write(f, 7);
}

static inline int16_t rd16(const uint8_t *p) { return (int16_t)(p[0] | (p[1] << 8)); }

static void handleFrame(const uint8_t *f, uint8_t len) {
  uint32_t now = millis();
  if (f[3] != 0x04 || len != 0x17) return;          // 只用原始数据帧；四元数/欧拉角帧忽略
  ImuSample s;
  s.t_ms = now;
  s.seq = s_seq++;
  const float A = 16.0f / 32767.0f, G = 2000.0f / 32767.0f;
  s.ax = rd16(f + 4) * A;  s.ay = rd16(f + 6) * A;  s.az = rd16(f + 8) * A;
  s.gx = rd16(f + 10) * G; s.gy = rd16(f + 12) * G; s.gz = rd16(f + 14) * G;

  if (s_stats.frames > 0) {
    uint32_t gap = now - s_lastFrameMs;
    if (gap > s_stats.max_gap_ms) s_stats.max_gap_ms = gap;
    if (gap * IMU_RATE_HZ > 1500) s_stats.gaps++;     // 间隔 > 1.5 个周期
  }
  s_lastFrameMs = now;
  s_stats.frames++;
  s_rateWinFrames++;
  s_last = s; s_hasLast = true;

  if (s_state == IMU_BOOTING && now - s_powerOnMs >= IMU_BOOT_MS) {
    if (++s_goodRun >= IMU_READY_FRAMES && s_stats.rate_hz >= IMU_RATE_HZ * 0.8f) s_state = IMU_READY;
  }
  if (s_state == IMU_READY && s_cb) s_cb(s);
}

namespace imu {

void begin() {
  pinMode(PIN_IMU_EN, OUTPUT);
  digitalWrite(PIN_IMU_EN, LOW);
  pinMode(PIN_IMU_TX, INPUT);
  pinMode(PIN_IMU_RX, INPUT);
  s_state = IMU_OFF;
}

void powerOn() {
  if (s_state != IMU_OFF) return;
  IMU.begin(IMU_BAUD, SERIAL_8N1, PIN_IMU_RX, PIN_IMU_TX);
  digitalWrite(PIN_IMU_EN, HIGH);
  s_powerOnMs = millis();
  s_lastCfgMs = 0;
  s_goodRun = 0;
  s_len = 0;
  resetStats();
  s_state = IMU_BOOTING;
}

void powerOff() {
  IMU.end();
  pinMode(PIN_IMU_TX, INPUT);           // 高阻，防止串口线倒灌供电
  pinMode(PIN_IMU_RX, INPUT);
  digitalWrite(PIN_IMU_EN, LOW);
  s_state = IMU_OFF;
  s_hasLast = false;
}

void poll() {
  if (s_state == IMU_OFF) return;
  uint32_t now = millis();

  // 启动后每 500 ms 发一次频率配置，直到帧率达标（模块无回执）
  if (s_state == IMU_BOOTING && now - s_powerOnMs > 1500 && now - s_lastCfgMs > 500 && s_stats.rate_hz < IMU_RATE_HZ * 0.8f) {
    sendCmd(0x60, IMU_RATE_HZ, 0x5F);
    s_lastCfgMs = now;
  }

  while (IMU.available()) {
    uint8_t b = IMU.read();
    if (s_len == 0 && b != 0x7E) { continue; }
    if (s_len == 1 && b != 0x23) { s_len = (b == 0x7E) ? 1 : 0; s_stats.sync_lost++; continue; }
    s_buf[s_len++] = b;
    if (s_len >= 3) {
      uint8_t L = s_buf[2];
      if (L < 5 || L > sizeof(s_buf)) { s_len = 0; s_stats.sync_lost++; continue; }
      if (s_len == L) {
        uint16_t sum = 0;
        for (int i = 0; i < L - 1; i++) sum += s_buf[i];
        if ((sum & 0xFF) == s_buf[L - 1]) handleFrame(s_buf, L);
        else s_stats.csum_err++;
        s_len = 0;
      }
    }
  }

  if (now - s_rateWinMs >= 1000) {
    s_stats.rate_hz = s_rateWinFrames * 1000.0f / (now - s_rateWinMs);
    s_rateWinFrames = 0;
    s_rateWinMs = now;
  }
  // 掉线检测（FR-048）
  if (s_state == IMU_READY && now - s_lastFrameMs > IMU_TIMEOUT_MS) { s_state = IMU_FAULT; }
  if (s_state == IMU_FAULT && now - s_lastFrameMs < IMU_TIMEOUT_MS) { s_state = IMU_READY; }
  if (s_state == IMU_BOOTING && now - s_powerOnMs > IMU_BOOT_MS + 5000 && s_stats.frames == 0) { s_state = IMU_FAULT; }
  // 有数据但帧率一直达不到 100 Hz（模块不接受配置）：按实际帧率进入就绪并告警，避免整机不可用
  if (s_state == IMU_BOOTING && now - s_powerOnMs > IMU_BOOT_MS + 5000 && s_stats.frames > 0 && s_goodRun >= IMU_READY_FRAMES) {
    s_state = IMU_READY;
    Serial.printf("[imu] WARN rate %.1f Hz < %d Hz, continue\n", s_stats.rate_hz, IMU_RATE_HZ);
  }
}

ImuState state() { return s_state; }
bool ready() { return s_state == IMU_READY; }
const char *stateName() {
  switch (s_state) { case IMU_OFF: return "off"; case IMU_BOOTING: return "booting"; case IMU_READY: return "ready"; default: return "fault"; }
}
bool latest(ImuSample &s) { if (!s_hasLast) return false; s = s_last; return true; }
bool saturated(const ImuSample &s) {
  return fabsf(s.ax) > IMU_ACC_SAT_G || fabsf(s.ay) > IMU_ACC_SAT_G || fabsf(s.az) > IMU_ACC_SAT_G ||
         fabsf(s.gx) > IMU_GYR_SAT_DPS || fabsf(s.gy) > IMU_GYR_SAT_DPS || fabsf(s.gz) > IMU_GYR_SAT_DPS;
}
const ImuStats &stats() { return s_stats; }
void resetStats() { memset(&s_stats, 0, sizeof(s_stats)); s_rateWinMs = millis(); s_rateWinFrames = 0; }
void onSample(void (*cb)(const ImuSample &)) { s_cb = cb; }

}  // namespace imu
