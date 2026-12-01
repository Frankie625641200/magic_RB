// RGB 灯效 + 振动马达（MW-PRD-003 F-22、F-23）
#pragma once
#include <Arduino.h>

// 背景灯效：表示当前状态，持续显示
enum LedMode : uint8_t {
  LED_OFF,
  LED_BOOT,         // 唤醒后、IMU 未就绪：绿灯常亮
  LED_READY,        // 就绪：绿灯慢呼吸
  LED_LEARN,        // 学习 / 验证中：蓝灯常亮
  LED_PAIRING,      // 配对中：蓝灯快闪
  LED_CHARGING,     // 充电中：黄灯
  LED_LOW_BATT,     // 低电：红灯慢闪
  LED_FAULT,        // 故障（IMU 掉线等）：红灯常亮
};

// 事件灯效：短暂覆盖背景，结束后恢复
enum LedFlash : uint8_t {
  FLASH_OK,         // 绿闪 1 次（示范合格 / 识别成功）
  FLASH_REJECT,     // 红闪 2 次（不认识 / 不合格）
  FLASH_CANCEL,     // 红灯快闪 1 次（采集作废）
  FLASH_PAIRED,     // 蓝灯常亮 2 s（配对成功）
  FLASH_CLEARED,    // 红蓝交替 3 次（清除配对）
  FLASH_CLEAR_ASK,  // 红蓝交替（等待确认清除，两步模式）
};

namespace fb {
  void begin();
  void setMode(LedMode m);
  LedMode mode();
  void flash(LedFlash f);
  void vibrate(uint16_t ms = 0);     // 0 = 默认短振
  void inhibitVibration(bool on);   // 采集期间禁振（F-22）
  void poll();
  void allOff();
}
