// 红外学习与发射（M2：F-40 ~ F-44）
// 通用"学到什么发什么"：只记录脉宽序列，不解码协议（产品负责人 2026-10-13 确认）
#pragma once
#include <Arduino.h>

#define IR_MAX_EDGES  384           // 最多 384 个脉宽（192 个 RMT 符号），覆盖常见空调整帧

struct IrCode {
  uint16_t freq_khz;                // 载波 kHz（接收头只收 38 kHz，学到的码记为 38）
  uint16_t n;                       // 脉宽个数（偶数位 = 发射 mark，奇数位 = 间隔 space）
  uint16_t us[IR_MAX_EDGES];        // 每段时长（µs）
};

enum IrLearnState : uint8_t { IRL_IDLE, IRL_WAITING, IRL_DONE, IRL_FAILED };
enum IrLearnFail : uint8_t { IRF_NONE, IRF_TIMEOUT, IRF_TOO_SHORT, IRF_TOO_LONG, IRF_NOISE };

namespace ir {
  void begin();
  // 学习：打开接收头电源，等待原遥控器按一下（超时 ms）
  bool learnStart(uint32_t timeout_ms = 5000);
  void learnCancel();
  void poll();                                  // loop 中调用
  IrLearnState learnState();
  IrLearnFail learnFail();
  const IrCode &learned();                      // 最近学到的码
  const char *failName(IrLearnFail f);
  // 发射
  bool send(const IrCode &c, uint8_t repeat = 1);
  bool busy();
  bool txCheck();
  void swapTest(uint32_t secs);                 // 调试：验证接收头 VS/OUT 是否对调                               // 调试：回读发射脚波形，验证载波与占空比
  // 调试：原始电平监听（不经 RMT）。打开接收头电源，统计 IO21 边沿，按秒和按帧打印
  void monStart(uint32_t ms);
  void monStop();
  bool monActive();
}
