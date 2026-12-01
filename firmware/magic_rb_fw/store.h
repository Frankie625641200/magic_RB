// 掉电保存：红外码库、手势库（LittleFS，分区 "spiffs" 1.5 MB）（FR2-035、F-36）
#pragma once
#include <Arduino.h>
#include "ir.h"

#define MAX_GESTURES   16          // FR2-053：≥ 16 个
#define MAX_IR_CODES   32
#define TPL_POINTS     32          // 轨迹重采样点数
#define MAX_TEMPLATES  24          // 每个手势保存的模板数（示范 + 增强 + 画图模板）
#define G_NAME_MAX       64          // UTF-8 字节（约 20 个汉字）

struct GestureRec {
  uint8_t  id;
  uint8_t  ir_id;                  // 绑定的红外码，0xFF = 未绑定
  uint8_t  closed;                 // 闭合形状（圈、三角）：比对时起笔点无关（T-06）
  uint8_t  ntpl;
  uint16_t hits;                   // 识别次数（A-23 统计）
  float    thr;                    // 自动拒识阈值（F-34）
  char     name[G_NAME_MAX];
  int8_t   tpl[MAX_TEMPLATES][TPL_POINTS][2];   // 归一化坐标 ×100
};

namespace store {
  bool begin();
  bool fault();                                  // 分区挂载失败且未自动格式化（info 报 store=fault）
  // 红外码（repeat：重复发送次数，FR2-043）
  bool irSave(uint8_t id, const IrCode &c, uint8_t repeat);
  bool irLoad(uint8_t id, IrCode &c, uint8_t &repeat);
  bool irDelete(uint8_t id);
  bool irExists(uint8_t id);
  // 手势
  bool gSave(const GestureRec &g);
  bool gLoad(uint8_t id, GestureRec &g);
  bool gDelete(uint8_t id);
  bool gExists(uint8_t id);
  uint8_t gCount();
  uint8_t gList(uint8_t *ids, uint8_t max);      // 返回已存手势 id
  void formatAll();                              // 清空手势与红外库
}
