// 电池、充电状态、深睡（MW-PRD-003 F-04 ~ F-06）
#pragma once
#include <Arduino.h>

struct BattInfo {
  uint16_t mv;        // 电池电压（滤波后）
  uint8_t  percent;   // 估算电量
  bool     charging;  // CHG# 低 = 正在充电
  bool     ext_power; // PGOOD# 低 = 有外部 5 V
  bool     low;       // 低于 3.4 V（带回差）：禁止红外发射
  bool     cutoff;    // 低于 3.3 V：应关机
};

namespace power {
  void begin();
  void poll();
  const BattInfo &batt();
  bool wokeByKey();           // 本次启动是否由采集键唤醒
  void deepSleep();           // 关闭外设后进入深睡，按 SW1 唤醒
}
