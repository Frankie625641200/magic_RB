// IMU 模块（亚博 YB-MRA02 六轴）：电源控制 + 串口协议解析
#pragma once
#include <Arduino.h>

struct ImuSample {
  uint32_t t_ms;      // 到达时间
  uint16_t seq;       // 帧序号（本地计数）
  float ax, ay, az;   // g
  float gx, gy, gz;   // °/s
};

struct ImuStats {
  uint32_t frames;        // 有效原始数据帧
  uint32_t csum_err;      // 校验错误
  uint32_t sync_lost;     // 帧头丢失/长度异常
  uint32_t gaps;          // 间隔 > 1.5 倍周期的次数（疑似丢帧）
  uint32_t max_gap_ms;
  float    rate_hz;       // 最近 1 s 实测帧率
};

enum ImuState : uint8_t { IMU_OFF, IMU_BOOTING, IMU_READY, IMU_FAULT };

namespace imu {
  void begin();
  void powerOn();             // 上电 → 等启动 → 配置 100 Hz
  void powerOff();            // 断电，串口脚设高阻（MW-CR-003）
  void poll();                // loop 中调用
  ImuState state();
  bool ready();
  const char *stateName();
  bool latest(ImuSample &s);
  bool saturated(const ImuSample &s);
  const ImuStats &stats();
  void resetStats();
  // 采样回调：每收到一帧原始数据调用（用于采集缓冲、原始数据流）
  void onSample(void (*cb)(const ImuSample &));
}
