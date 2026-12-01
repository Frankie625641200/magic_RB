// 手势采集窗口：按住 → 缓存 IMU 采样；松开 → 质量检查（F-12、F-13、F-30、FR2-023）
#pragma once
#include <Arduino.h>
#include "imu.h"

enum CapReason : uint8_t {
  CAP_OK,
  CAP_TOO_SHORT,      // < 0.3 s
  CAP_TOO_LONG,       // > 2 s
  CAP_NO_BASELINE,    // 起手没有静止（仅学习 / 验证模式检查）
  CAP_SATURATED,      // 加速度或角速度超量程
  CAP_FRAME_GAP,      // 采集中丢帧
  CAP_IMU_NOT_READY,  // IMU 未就绪
  CAP_TOO_FEW,        // 采样数太少
};

struct CapResult {
  bool valid;
  CapReason reason;
  uint16_t samples;
  uint32_t dur_ms;
  float max_gyr_dps;
};

namespace capture {
  void start(bool checkBaseline);   // 按下时调用
  void feed(const ImuSample &s);    // IMU 采样回调中调用
  CapResult finish(uint32_t keyDurMs);  // 松开时调用
  void abort();
  bool active();
  uint16_t count();
  const ImuSample *data();
  const char *reasonName(CapReason r);
  void dumpCsv(Stream &out, uint32_t id, const char *label);   // 输出本次采集（算法开发录数据）
}
