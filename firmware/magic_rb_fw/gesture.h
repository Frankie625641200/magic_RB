// 手势识别（M3：F-30 ~ F-37，MW-PRD-003 §3.4a 手势容差）
// 轨迹：角速度积分 → 2D（按起手重力方向去横滚）；归一化：弧长重采样 32 点 + 平移缩放
// 比对：DTW（Sakoe 带）；闭合形状做起点循环对齐（起笔点无关），不做方向翻转（顺 / 逆时针不同）
// 训练：示范 + 旋转增强 + APP 画图模板；阈值由示范间离散度自动确定；冲突检查
#pragma once
#include <Arduino.h>
#include "imu.h"
#include "store.h"

struct Traj { float x[TPL_POINTS], y[TPL_POINTS]; bool closed; float path_deg; };

enum DemoReason : uint8_t { DEMO_OK, DEMO_TOO_SMALL, DEMO_NOT_LIKE, DEMO_REVERSED, DEMO_NO_SESSION, DEMO_FULL };
enum RecoReason : uint8_t { RECO_OK, RECO_EMPTY, RECO_TOO_FAR, RECO_AMBIGUOUS, RECO_TOO_SMALL };

struct RecoResult { int16_t id; float dist; float thr; RecoReason reason; uint32_t us; };
struct TrainResult { bool ok; uint8_t n; float thr; uint8_t nconf; uint8_t conflicts[MAX_GESTURES]; const char *err; };

namespace gesture {
  void begin();                                       // 载入手势库到内存
  bool trajectory(const ImuSample *s, uint16_t n, Traj &t);   // 采集 → 归一化轨迹
  float distance(const Traj &a, const Traj &b);       // 平均点距离（归一化单位）

  // 学习会话（APP：gesture_begin → 示范 ×5 → train → 验证 → enable）
  bool sessionBegin(uint8_t id, const char *name, uint8_t ir_id, const int8_t *tpl /*TPL_POINTS*2, 可为 nullptr*/);
  bool sessionSetTemplate(const int8_t *tpl);         // 单独下发画图模板（避免一条命令超过 BLE 包长）
  bool sessionActive();
  uint8_t sessionId();
  DemoReason addDemo(const Traj &t, float &distToTpl, uint8_t &count);
  bool undoDemo(uint8_t &count);
  TrainResult train();
  bool sessionTrained();
  bool enable();                                      // 保存到 Flash 并加入手势库
  void sessionCancel();

  // 识别（执行 / 验证）
  RecoResult recognize(const Traj &t, bool includeSession);
  void countHit(uint8_t id);

  // 手势库管理
  uint8_t count();
  const GestureRec *get(uint8_t id);                  // 内存中的记录，不存在返回 nullptr
  bool remove(uint8_t id);
  bool bind(uint8_t id, uint8_t ir_id);
  bool rename(uint8_t id, const char *name);
  void reload();

  uint32_t benchmark();                               // 最坏情况识别耗时（16 手势 × 24 模板，一半闭合），返回 µs
  const char *demoReasonName(DemoReason r);
  const char *recoReasonName(RecoReason r);
  // APP 模板的 hex 编码（64 字节 int8：x0 y0 x1 y1 …，×100）
  bool parseTemplateHex(const String &hex, int8_t *out);
  void trajToInt8(const Traj &t, int8_t *out);
}
