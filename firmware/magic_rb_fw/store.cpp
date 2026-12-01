#include "store.h"
#include <LittleFS.h>
#include <Preferences.h>

#define G_MAGIC  0x4D524731u   // 'MRG1'
#define IR_MAGIC 0x4D524931u   // 'MRI1'

static bool s_ok = false;
static bool s_fault = false;   // 已初始化过的分区挂载失败：不自动格式化，等 factory_reset 确认（DR-01）

static String gPath(uint8_t id) { char b[16]; snprintf(b, sizeof(b), "/g/%02u.bin", id); return b; }
static String irPath(uint8_t id) { char b[16]; snprintf(b, sizeof(b), "/ir/%02u.bin", id); return b; }

// 先写临时文件再改名（F-37 原子替换）。LittleFS 的 rename 会原子覆盖已有目标，
// 不能先 remove 旧文件：删除与改名之间掉电会丢掉旧数据（DR-01）
static bool atomicWrite(const String &path, const uint8_t *a, size_t na, const uint8_t *b, size_t nb) {
  String tmp = path + ".tmp";
  File f = LittleFS.open(tmp, "w");
  if (!f) return false;
  bool ok = f.write(a, na) == na && (nb == 0 || f.write(b, nb) == nb);
  f.close();
  if (!ok) { LittleFS.remove(tmp); return false; }
  return LittleFS.rename(tmp, path);
}

// 临时文件是否完整（magic + 长度），用于启动时恢复
static bool tmpValid(const String &tmp, bool isIr) {
  File f = LittleFS.open(tmp, "r");
  if (!f) return false;
  uint32_t hdr[2] = {0, 0};
  size_t size = f.size();
  bool ok = f.read((uint8_t *)hdr, isIr ? 8 : 4) == (isIr ? 8u : 4u);
  f.close();
  if (!ok) return false;
  if (isIr) {
    uint16_t n = hdr[1] >> 16;
    return hdr[0] == IR_MAGIC && n > 0 && n <= IR_MAX_EDGES && size == 12 + n * 2u;
  }
  return hdr[0] == G_MAGIC && size == 4 + sizeof(GestureRec);
}

// 清理异常中断留下的 .tmp：正式文件在就删 .tmp；正式文件不在且 .tmp 完整就改名恢复
static void recoverTmp(const String &path, bool isIr) {
  String tmp = path + ".tmp";
  if (!LittleFS.exists(tmp)) return;
  if (!LittleFS.exists(path) && tmpValid(tmp, isIr) && LittleFS.rename(tmp, path)) {
    Serial.printf("[store] recovered %s\n", path.c_str());
    return;
  }
  LittleFS.remove(tmp);
}

static void mountOk(Preferences &p) {
  s_ok = true; s_fault = false;
  if (!p.getBool("init", false)) p.putBool("init", true);
  LittleFS.mkdir("/g"); LittleFS.mkdir("/ir");
  for (uint8_t i = 0; i < MAX_GESTURES; i++) recoverTmp(gPath(i), false);
  for (uint8_t i = 0; i < MAX_IR_CODES; i++) recoverTmp(irPath(i), true);
}

namespace store {

bool begin() {
  Preferences p;
  p.begin("store", false);
  if (LittleFS.begin(false)) mountOk(p);
  else if (!p.getBool("init", false)) {         // 首次使用：分区还没格式化过
    if (LittleFS.format() && LittleFS.begin(false)) mountOk(p);
  } else {
    s_ok = false; s_fault = true;               // 用过的分区挂载失败：保留现场，不自动格式化
  }
  p.end();
  Serial.printf("[store] LittleFS %s, gestures=%u\n", s_ok ? "ok" : (s_fault ? "FAULT" : "FAIL"), s_ok ? gCount() : 0);
  return s_ok;
}

bool fault() { return s_fault; }

bool irSave(uint8_t id, const IrCode &c, uint8_t repeat) {
  if (!s_ok || id >= MAX_IR_CODES || c.n == 0) return false;
  uint8_t hdr[12];
  uint32_t h[2] = {IR_MAGIC, (uint32_t)c.freq_khz | ((uint32_t)c.n << 16)};
  memcpy(hdr, h, 8);
  hdr[8] = repeat ? repeat : 1; hdr[9] = hdr[10] = hdr[11] = 0;
  return atomicWrite(irPath(id), hdr, sizeof(hdr), (const uint8_t *)c.us, c.n * 2u);
}

bool irLoad(uint8_t id, IrCode &c, uint8_t &repeat) {
  if (!s_ok) return false;
  File f = LittleFS.open(irPath(id), "r");
  if (!f) return false;
  uint32_t hdr[2]; uint8_t rep[4];
  bool ok = f.read((uint8_t *)hdr, 8) == 8 && hdr[0] == IR_MAGIC && f.read(rep, 4) == 4;
  if (ok) {
    c.freq_khz = hdr[1] & 0xFFFF; c.n = hdr[1] >> 16; repeat = rep[0];
    ok = c.n > 0 && c.n <= IR_MAX_EDGES && f.read((uint8_t *)c.us, c.n * 2) == c.n * 2u;
  }
  f.close();
  return ok;
}

bool irDelete(uint8_t id) { return s_ok && LittleFS.remove(irPath(id)); }
bool irExists(uint8_t id) { return s_ok && LittleFS.exists(irPath(id)); }

bool gSave(const GestureRec &g) {
  if (!s_ok || g.id >= MAX_GESTURES) return false;
  uint32_t magic = G_MAGIC;
  return atomicWrite(gPath(g.id), (uint8_t *)&magic, 4, (const uint8_t *)&g, sizeof(GestureRec));
}

bool gLoad(uint8_t id, GestureRec &g) {
  if (!s_ok) return false;
  File f = LittleFS.open(gPath(id), "r");
  if (!f) return false;
  uint32_t magic = 0;
  bool ok = f.read((uint8_t *)&magic, 4) == 4 && magic == G_MAGIC && f.read((uint8_t *)&g, sizeof(GestureRec)) == sizeof(GestureRec);
  f.close();
  return ok && g.id == id && g.ntpl <= MAX_TEMPLATES;
}

bool gDelete(uint8_t id) { return s_ok && LittleFS.remove(gPath(id)); }
bool gExists(uint8_t id) { return s_ok && LittleFS.exists(gPath(id)); }

uint8_t gList(uint8_t *ids, uint8_t max) {
  uint8_t n = 0;
  for (uint8_t i = 0; i < MAX_GESTURES && n < max; i++) if (gExists(i)) ids[n++] = i;
  return n;
}

uint8_t gCount() { uint8_t ids[MAX_GESTURES]; return gList(ids, MAX_GESTURES); }

void formatAll() {
  if (s_fault) {                                // 挂载失败的分区：用户确认 factory_reset 后才格式化
    Preferences p;
    p.begin("store", false);
    if (LittleFS.format() && LittleFS.begin(false)) mountOk(p);
    p.end();
    Serial.printf("[store] reformat %s\n", s_ok ? "ok" : "FAIL");
    return;
  }
  for (uint8_t i = 0; i < MAX_GESTURES; i++) gDelete(i);
  for (uint8_t i = 0; i < MAX_IR_CODES; i++) irDelete(i);
}

}  // namespace store
