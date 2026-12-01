// 采集键 SW1 状态机（MW-PRD-003 KEY-01 ~ KEY-17）
#pragma once
#include <Arduino.h>

enum KeyEvent : uint8_t {
  KEY_NONE,
  KEY_SHORT,          // 短按 < 0.5 s：唤醒 / 确认配对（KEY-01、KEY-08）
  KEY_HOLD_START,     // 按下（可能是采集开始，由上层决定）
  KEY_HOLD_END,       // 松开且 0.3–2 s：一次有效采集（KEY-02~04），duration 有效
  KEY_HOLD_INVALID,   // 松开但 < 0.3 s 或 > 2 s：采集作废（KEY-05）
  KEY_CAPTURE_TIMEOUT,// 按住超过 2 s 的瞬间：提示作废（KEY-05）
  KEY_LONG,           // 按住满 5 s：进入配对（KEY-07）
  KEY_XLONG,          // 按住满 15 s：清除配对（KEY-12）；两步模式下表示"待确认"
  KEY_CLEAR_CONFIRMED,// 两步模式：松手后 5 s 内短按确认
  KEY_STUCK,          // 连续按住 20 s：误触，忽略并深睡（KEY-17）
};

namespace keys {
  void begin();
  KeyEvent poll();            // loop 中调用，每次最多返回一个事件
  bool pressed();
  uint32_t lastDuration();    // 最近一次按住时长（ms）
  uint32_t lastActivityMs();
  const char *name(KeyEvent e);
}
