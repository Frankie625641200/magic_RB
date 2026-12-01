// BLE 链路：GATT 服务 + 应用层配对确认 / 令牌认证 + JSON 命令事件 + 原始数据流
// 协议说明见 docs/MW-FW-002_固件M1_BLE协议.md
#pragma once
#include <Arduino.h>
#include "imu.h"

namespace ble {
  void begin();
  void poll();                                // loop 中调用：处理收到的命令、超时
  bool connected();
  bool authed();                              // 已通过令牌认证（或刚完成配对确认）
  bool paired();                              // 本机已保存过配对令牌
  // 配对（KEY-07 / KEY-08 / KEY-12）
  void enterPairing();                        // 长按 5 s：广播 60 s，等待手机连接
  bool pairing();
  bool awaitingConfirm();                     // 手机已连上，等用户短按确认（30 s）
  void confirmPairing();                      // 用户短按：生成令牌、通知 APP
  void clearPairing();                        // 清除配对令牌并断开
  // 事件上报（只在已认证时发送）
  void sendEvent(const String &json);
  void sendRaw(const ImuSample &s);           // 原始数据流（需 APP 打开 stream）
  void sendData(const uint8_t *d, size_t n);  // DATA 特征发送任意二进制包（如类型 2 = 示范轨迹）
  bool streamOn();
  void stop();                                // 深睡前关闭
  // 命令回调：由主程序处理 op（json 为原始字符串）
  void onCommand(void (*cb)(const String &op, const String &json));
  String jsonGet(const String &json, const char *key);   // 简易取值（字符串或数字）
}
