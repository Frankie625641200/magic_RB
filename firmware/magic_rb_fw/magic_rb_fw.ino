// magic_RB 魔法棒固件 v1.0（M1 底座 + M2 红外 + M3 手势识别）
// Arduino IDE：开发板 "ESP32S3 Dev Module"，Flash 8MB、PSRAM OPI、Partition "8M with spiffs (3MB APP/1.5MB SPIFFS)"、
//              USB Mode "Hardware CDC and JTAG"、USB CDC On Boot "Enabled"（串口日志走 USB-C）
// 需求：MW-PRD-003 v1.0；BLE 协议：docs/MW-FW-002_固件BLE协议.md
#include "config.h"
#include "imu.h"
#include "keys.h"
#include "feedback.h"
#include "power.h"
#include "capture.h"
#include "ble_link.h"
#include "ir.h"
#include "store.h"
#include "gesture.h"

enum Mode : uint8_t { MODE_IDLE, MODE_LEARN, MODE_VALIDATE, MODE_EXECUTE };
static const char *MODE_NAME[] = {"idle", "learn", "validate", "execute"};

static Mode g_mode = MODE_EXECUTE;            // 日常默认执行模式（不需手机，FR2-041）
static uint32_t g_lastActive = 0;
static uint32_t g_capId = 0;
static bool g_dumpCsv = false;                // 串口：每次采集输出 CSV
static bool g_serialStream = false;           // 串口：连续输出 100 Hz 原始数据
static bool g_printTraj = false;              // 串口：每次采集输出归一化轨迹（装配后验证轴向）
static String g_label = "unlabeled";
static bool g_clearPending = false;
static bool g_irReported = true;              // 红外学习结果是否已上报

// ---------------- 小工具 ----------------
static String jsonEsc(const char *s) {        // 名称里的引号、反斜杠转义
  String o;
  for (const char *p = s; *p; p++) { if (*p == '"' || *p == '\\') o += '\\'; o += *p; }
  return o;
}

static String infoJson() {
  const BattInfo &b = power::batt();
  const ImuStats &st = imu::stats();
  char s[360];
  snprintf(s, sizeof(s),
           "{\"ev\":\"info\",\"fw\":\"%s\",\"hw\":\"%s\",\"mode\":\"%s\",\"imu\":\"%s\",\"imu_hz\":%.1f,"
           "\"batt_mv\":%u,\"batt_pct\":%u,\"charging\":%d,\"ext_power\":%d,\"low\":%d,\"gestures\":%u,\"capacity\":%u,\"paired\":%d,\"store\":\"%s\"}",
           FW_VERSION, HW_VERSION, MODE_NAME[g_mode], imu::stateName(), st.rate_hz,
           b.mv, b.percent, b.charging, b.ext_power, b.low, gesture::count(), MAX_GESTURES, ble::paired(), store::fault() ? "fault" : "ok");
  return String(s);
}

static void updateLed() {
  if (ble::pairing() || ble::awaitingConfirm()) { fb::setMode(LED_PAIRING); return; }
  const BattInfo &b = power::batt();
  if (imu::state() == IMU_FAULT) { fb::setMode(LED_FAULT); return; }
  if (b.low) { fb::setMode(LED_LOW_BATT); return; }
  if (b.charging && !keys::pressed()) { fb::setMode(LED_CHARGING); return; }   // KEY-15
  if (g_mode == MODE_LEARN || g_mode == MODE_VALIDATE || ir::busy()) { fb::setMode(LED_LEARN); return; }
  fb::setMode(imu::ready() ? LED_READY : LED_BOOT);                           // KEY-01
}

static void setMode(Mode m) {
  if (capture::active()) capture::abort();
  g_mode = m;
  ble::sendEvent(String("{\"ev\":\"mode\",\"v\":\"") + MODE_NAME[m] + "\"}");
  Serial.printf("[app] mode=%s\n", MODE_NAME[m]);
}

static void goSleep() {
  Serial.println("[app] going to sleep");
  ble::sendEvent("{\"ev\":\"sleep\"}");
  delay(50);
  capture::abort();
  ir::learnCancel();
  imu::powerOff();
  ble::stop();
  fb::allOff();
  power::deepSleep();
}

static void sendTraj(uint8_t kind, uint8_t idx, const Traj &t) {
  // DATA 类型 2：[2][序号][闭合][32 点 × (int8 x, int8 y)]，APP 用来画出用户实际比划的轨迹
  uint8_t pkt[3 + TPL_POINTS * 2];
  pkt[0] = kind; pkt[1] = idx; pkt[2] = t.closed;
  gesture::trajToInt8(t, (int8_t *)(pkt + 3));
  ble::sendData(pkt, sizeof(pkt));
}

// ---------------- 一次有效采集之后：按模式处理 ----------------
static void handleCapture(const CapResult &r) {
  char ev[260];
  if (!r.valid) {
    snprintf(ev, sizeof(ev), "{\"ev\":\"capture\",\"id\":%lu,\"mode\":\"%s\",\"valid\":0,\"reason\":\"%s\",\"dur\":%lu,\"n\":%u}",
             (unsigned long)g_capId, MODE_NAME[g_mode], capture::reasonName(r.reason), (unsigned long)r.dur_ms, r.samples);
    ble::sendEvent(ev); Serial.println(ev);
    fb::flash(FLASH_REJECT);
    return;
  }
  Traj t;
  bool okTraj = gesture::trajectory(capture::data(), capture::count(), t);
  if (g_printTraj && okTraj) {
    Serial.printf("# TRAJ closed=%d path=%.0fdeg\n", t.closed, t.path_deg);
    for (int k = 0; k < TPL_POINTS; k++) Serial.printf("%.2f,%.2f\n", t.x[k], t.y[k]);
  }
  if (!okTraj) {
    snprintf(ev, sizeof(ev), "{\"ev\":\"capture\",\"id\":%lu,\"mode\":\"%s\",\"valid\":0,\"reason\":\"too_small\",\"dur\":%lu,\"n\":%u}",
             (unsigned long)g_capId, MODE_NAME[g_mode], (unsigned long)r.dur_ms, r.samples);
    ble::sendEvent(ev); Serial.println(ev);
    fb::flash(FLASH_REJECT);
    return;
  }

  switch (g_mode) {
    case MODE_LEARN: {                                         // 示范（FR2-021~026）
      if (!gesture::sessionActive()) {                         // 没有学习会话：只报告采集（录数据 / 测试用）
        snprintf(ev, sizeof(ev), "{\"ev\":\"capture\",\"id\":%lu,\"mode\":\"learn\",\"valid\":1,\"reason\":\"ok\",\"dur\":%lu,\"n\":%u}",
                 (unsigned long)g_capId, (unsigned long)r.dur_ms, r.samples);
        ble::sendEvent(ev); Serial.println(ev);
        fb::flash(FLASH_OK); fb::vibrate();
        break;
      }
      float d; uint8_t cnt;
      DemoReason dr = gesture::addDemo(t, d, cnt);
      snprintf(ev, sizeof(ev), "{\"ev\":\"demo\",\"gid\":%u,\"ok\":%d,\"reason\":\"%s\",\"count\":%u,\"need\":%u,\"min\":%u,\"dist_tpl\":%.3f,\"closed\":%d}",
               gesture::sessionId(), dr == DEMO_OK, gesture::demoReasonName(dr), cnt, 5, DEMO_MIN, d, t.closed);
      ble::sendEvent(ev); Serial.println(ev);
      sendTraj(2, cnt, t);
      if (dr == DEMO_OK) { fb::flash(FLASH_OK); fb::vibrate(); } else fb::flash(FLASH_REJECT);
      break;
    }
    case MODE_VALIDATE: {                                      // 验证：只显示结果，不发红外（FR2-034、F-02）
      RecoResult rr = gesture::recognize(t, true);
      int expect = gesture::sessionActive() ? gesture::sessionId() : -1;
      bool ok = rr.reason == RECO_OK && (expect < 0 || rr.id == expect);
      snprintf(ev, sizeof(ev), "{\"ev\":\"validate\",\"match\":%d,\"expect\":%d,\"ok\":%d,\"reason\":\"%s\",\"dist\":%.3f,\"thr\":%.3f,\"us\":%lu}",
               rr.reason == RECO_OK ? rr.id : -1, expect, ok, gesture::recoReasonName(rr.reason), rr.dist, rr.thr, (unsigned long)rr.us);
      ble::sendEvent(ev); Serial.println(ev);
      sendTraj(2, 0, t);
      if (ok) fb::flash(FLASH_OK); else fb::flash(FLASH_REJECT);
      break;
    }
    case MODE_EXECUTE: {                                       // 日常执行：识别 → 发红外（FR2-040~045）
      RecoResult rr = gesture::recognize(t, false);
      const char *why = gesture::recoReasonName(rr.reason);
      bool sent = false;
      const GestureRec *g = rr.reason == RECO_OK ? gesture::get(rr.id) : nullptr;
      if (g) {
        if (power::batt().low) why = "low_battery";            // KEY-16：照常识别但不发射
        else if (g->ir_id == 0xFF) why = "no_ir";
        else {
          static IrCode code; uint8_t rep = 1;
          if (store::irLoad(g->ir_id, code, rep)) { sent = ir::send(code, rep); why = sent ? "sent" : "ir_error"; }
          else why = "ir_missing";
        }
        gesture::countHit(rr.id);
      }
      snprintf(ev, sizeof(ev), "{\"ev\":\"exec\",\"gid\":%d,\"name\":\"%s\",\"dist\":%.3f,\"thr\":%.3f,\"sent\":%d,\"reason\":\"%s\",\"us\":%lu}",
               g ? rr.id : -1, g ? jsonEsc(g->name).c_str() : "", rr.dist, rr.thr, sent, why, (unsigned long)rr.us);
      ble::sendEvent(ev); Serial.println(ev);                  // 手机在线时记录日志（FR2-044）
      if (sent) { fb::flash(FLASH_OK); fb::vibrate(); }        // 成功：绿闪 + 短振（FR2-042）
      else fb::flash(FLASH_REJECT);                            // 不认识 / 不发射：红闪
      break;
    }
    default: {
      snprintf(ev, sizeof(ev), "{\"ev\":\"capture\",\"id\":%lu,\"mode\":\"idle\",\"valid\":1,\"reason\":\"ok\",\"dur\":%lu,\"n\":%u}",
               (unsigned long)g_capId, (unsigned long)r.dur_ms, r.samples);
      ble::sendEvent(ev); Serial.println(ev);
      fb::flash(FLASH_OK);
    }
  }
}

// ---------------- IMU 采样回调 ----------------
static void onImuSample(const ImuSample &s) {
  capture::feed(s);
  ble::sendRaw(s);
  if (g_serialStream)
    Serial.printf("S,%lu,%.4f,%.4f,%.4f,%.2f,%.2f,%.2f\n", (unsigned long)s.t_ms, s.ax, s.ay, s.az, s.gx, s.gy, s.gz);
}

// ---------------- 按键事件 ----------------
static void onKey(KeyEvent e) {
  g_lastActive = millis();
  switch (e) {
    case KEY_HOLD_START:
      if (ble::awaitingConfirm() || ir::busy()) break;         // 配对确认 / 红外学习中：不采集
      if (!imu::ready()) break;                                // IMU 未就绪（KEY-01）
      fb::inhibitVibration(true);                              // 采集期间禁振（F-22）
      capture::start(g_mode == MODE_LEARN || g_mode == MODE_VALIDATE);
      break;

    case KEY_SHORT:
      fb::inhibitVibration(false);
      if (capture::active()) capture::abort();
      if (ble::awaitingConfirm()) { ble::confirmPairing(); fb::flash(FLASH_PAIRED); fb::vibrate(); }   // KEY-08
      break;

    case KEY_HOLD_END: {
      fb::inhibitVibration(false);
      if (ble::awaitingConfirm()) { ble::confirmPairing(); fb::flash(FLASH_PAIRED); fb::vibrate(); break; }
      if (ir::busy()) break;
      if (!capture::active()) {
        fb::flash(FLASH_REJECT);
        ble::sendEvent("{\"ev\":\"capture\",\"valid\":0,\"reason\":\"imu_not_ready\"}");
        break;
      }
      CapResult r = capture::finish(keys::lastDuration());
      g_capId++;
      if (g_dumpCsv) capture::dumpCsv(Serial, g_capId, g_label.c_str());
      handleCapture(r);
      break;
    }

    case KEY_HOLD_INVALID:
      fb::inhibitVibration(false);
      if (capture::active()) capture::abort();
      break;

    case KEY_CAPTURE_TIMEOUT:                                  // 按住超过 2 s：本次作废（KEY-05）
      if (capture::active()) { capture::abort(); fb::flash(FLASH_CANCEL); ble::sendEvent("{\"ev\":\"capture\",\"valid\":0,\"reason\":\"too_long\"}"); }
      fb::inhibitVibration(false);
      break;

    case KEY_LONG:                                             // 长按 5 s：进入配对（KEY-07）
      ble::enterPairing();
      fb::vibrate();
      break;

    case KEY_XLONG:                                            // 长按 15 s：清除配对（KEY-12）
#if KEY_CLEAR_TWO_STEP
      g_clearPending = true; fb::flash(FLASH_CLEAR_ASK);
#else
      ble::clearPairing(); fb::flash(FLASH_CLEARED); fb::vibrate(200);
#endif
      break;

    case KEY_CLEAR_CONFIRMED:
      if (g_clearPending) { g_clearPending = false; ble::clearPairing(); fb::flash(FLASH_CLEARED); fb::vibrate(200); }
      break;

    case KEY_STUCK:                                            // 连续按住 20 s：误触，深睡（KEY-17）
      Serial.println("[app] key stuck, sleep");
      goSleep();
      break;

    default: break;
  }
}

// ---------------- 红外学习结果上报 ----------------
static void pollIrLearn() {
  ir::poll();
  if (g_irReported) return;
  IrLearnState st = ir::learnState();
  if (st == IRL_WAITING) return;
  g_irReported = true;
  char ev[200];
  if (st == IRL_DONE) {
    const IrCode &c = ir::learned();
    uint32_t tot = 0; for (uint16_t i = 0; i < c.n; i++) tot += c.us[i];
    snprintf(ev, sizeof(ev), "{\"ev\":\"ir_learn\",\"ok\":1,\"reason\":\"ok\",\"n\":%u,\"freq\":%u,\"dur_ms\":%lu}", c.n, c.freq_khz, (unsigned long)(tot / 1000));
    fb::flash(FLASH_OK); fb::vibrate();                        // KEY-09：学到绿闪 + 短振
  } else {
    snprintf(ev, sizeof(ev), "{\"ev\":\"ir_learn\",\"ok\":0,\"reason\":\"%s\"}", ir::failName(ir::learnFail()));
    fb::flash(FLASH_REJECT);                                   // 超时 / 失败红闪
  }
  ble::sendEvent(ev); Serial.println(ev);
}

// ---------------- APP 命令（JSON，见 MW-FW-002）----------------
static int argInt(const String &j, const char *k, int def) { String v = ble::jsonGet(j, k); return v.length() ? v.toInt() : def; }

static void sendGestureList() {
  uint8_t n = 0;
  for (uint8_t i = 0; i < MAX_GESTURES; i++) {
    const GestureRec *g = gesture::get(i);
    if (!g) continue;
    n++;
    char ev[220];
    snprintf(ev, sizeof(ev), "{\"ev\":\"gesture\",\"gid\":%u,\"name\":\"%s\",\"ir\":%d,\"closed\":%d,\"thr\":%.3f,\"hits\":%u,\"ntpl\":%u}",
             g->id, jsonEsc(g->name).c_str(), g->ir_id == 0xFF ? -1 : g->ir_id, g->closed, g->thr, g->hits, g->ntpl);
    ble::sendEvent(ev); delay(15);
  }
  ble::sendEvent(String("{\"ev\":\"gesture_list_end\",\"count\":") + n + "}");
}

static void sendIrList() {
  uint8_t n = 0;
  for (uint8_t i = 0; i < MAX_IR_CODES; i++) {
    static IrCode c; uint8_t rep;
    if (!store::irLoad(i, c, rep)) continue;
    n++;
    char ev[120];
    snprintf(ev, sizeof(ev), "{\"ev\":\"ir_code\",\"ir\":%u,\"n\":%u,\"freq\":%u,\"repeat\":%u}", i, c.n, c.freq_khz, rep);
    ble::sendEvent(ev); delay(15);
  }
  ble::sendEvent(String("{\"ev\":\"ir_list_end\",\"count\":") + n + "}");
}

static void ack(const String &op, bool ok, const char *err = nullptr) {
  String s = String("{\"ev\":\"ack\",\"op\":\"") + op + "\",\"ok\":" + (ok ? 1 : 0);
  if (err) s += String(",\"err\":\"") + err + "\"";
  ble::sendEvent(s + "}");
}

static void onBleCommand(const String &op, const String &j) {
  g_lastActive = millis();
  // --- 设备 ---
  if (op == "info" || op == "ping") ble::sendEvent(infoJson());
  else if (op == "mode") {
    String v = ble::jsonGet(j, "v");
    bool ok = false;
    for (int i = 0; i < 4; i++) if (v == MODE_NAME[i]) { setMode((Mode)i); ok = true; break; }
    if (!ok) ack(op, false, "E_ARG");
  }
  else if (op == "vibrate") fb::vibrate(argInt(j, "ms", 0));
  else if (op == "led") {
    String v = ble::jsonGet(j, "v");
    if (v == "ok") fb::flash(FLASH_OK); else if (v == "reject") fb::flash(FLASH_REJECT); else if (v == "paired") fb::flash(FLASH_PAIRED);
  }
  else if (op == "imu_stats") {
    const ImuStats &st = imu::stats();
    char s[200];
    snprintf(s, sizeof(s), "{\"ev\":\"imu_stats\",\"frames\":%lu,\"csum_err\":%lu,\"sync_lost\":%lu,\"gaps\":%lu,\"max_gap_ms\":%lu,\"hz\":%.1f}",
             (unsigned long)st.frames, (unsigned long)st.csum_err, (unsigned long)st.sync_lost, (unsigned long)st.gaps, (unsigned long)st.max_gap_ms, st.rate_hz);
    ble::sendEvent(s);
  }
  else if (op == "unbind") { ble::sendEvent("{\"ev\":\"unbound\"}"); delay(50); ble::clearPairing(); }
  else if (op == "sleep") goSleep();
  else if (op == "factory_reset") {                            // 清空手势与红外库（FR-094，需 confirm=1）
    if (argInt(j, "confirm", 0) != 1) { ack(op, false, "E_CONFIRM"); return; }
    gesture::sessionCancel(); store::formatAll(); gesture::reload(); ack(op, true);
  }
  // --- 红外（M2）---
  else if (op == "ir_learn") {                                 // FR2-010
    if (capture::active()) capture::abort();
    if (ir::learnStart(argInt(j, "timeout", 5000))) { g_irReported = false; ble::sendEvent("{\"ev\":\"ir_learn_wait\",\"timeout\":5}"); }
    else ack(op, false, "E_IR");
  }
  else if (op == "ir_cancel") { ir::learnCancel(); g_irReported = true; ack(op, true); }
  else if (op == "ir_test") {                                  // 试发（FR2-012）：用户主动操作，学习模式下也允许
    if (power::batt().low) { ack(op, false, "E_LOW_BATTERY"); return; }
    static IrCode c; uint8_t rep = 1;
    int id = argInt(j, "ir", -1);
    bool have = id >= 0 ? store::irLoad(id, c, rep) : (ir::learnState() == IRL_DONE);
    if (!have) { ack(op, false, "E_NO_CODE"); return; }
    bool ok = ir::send(id >= 0 ? c : ir::learned(), id >= 0 ? rep : 1);
    ble::sendEvent(String("{\"ev\":\"ir_sent\",\"ok\":") + (ok ? 1 : 0) + "}");
  }
  else if (op == "ir_save") {                                  // 保存刚学到的码
    int id = argInt(j, "ir", -1);
    if (id < 0 || id >= MAX_IR_CODES || ir::learnState() != IRL_DONE) { ack(op, false, "E_ARG"); return; }
    bool ok = store::irSave(id, ir::learned(), constrain(argInt(j, "repeat", 1), 1, 10));
    ble::sendEvent(String("{\"ev\":\"ir_saved\",\"ir\":") + id + ",\"ok\":" + (ok ? 1 : 0) + "}");
  }
  else if (op == "ir_repeat") {                                // 修改重复次数（FR2-043）
    int id = argInt(j, "ir", -1); static IrCode c; uint8_t rep;
    bool ok = id >= 0 && store::irLoad(id, c, rep) && store::irSave(id, c, constrain(argInt(j, "repeat", 1), 1, 10));
    ack(op, ok, ok ? nullptr : "E_ARG");
  }
  else if (op == "ir_delete") { int id = argInt(j, "ir", -1); ack(op, id >= 0 && store::irDelete(id)); }
  else if (op == "ir_list") sendIrList();
  // --- 手势（M3）---
  else if (op == "gesture_begin") {                            // 开始学一个手势：下发名称、绑定码、画图模板（FR2-020）
    int id = argInt(j, "gid", -1);
    String tplHex = ble::jsonGet(j, "tpl");
    int8_t tpl[TPL_POINTS * 2];
    bool hasTpl = tplHex.length() && gesture::parseTemplateHex(tplHex, tpl);
    if (tplHex.length() && !hasTpl) { ack(op, false, "E_TPL"); return; }
    if (id < 0 || !gesture::sessionBegin(id, ble::jsonGet(j, "name").c_str(), argInt(j, "ir", 255), hasTpl ? tpl : nullptr)) { ack(op, false, "E_ARG"); return; }
    setMode(MODE_LEARN);
    ble::sendEvent(String("{\"ev\":\"gesture_begun\",\"gid\":") + id + ",\"tpl\":" + (hasTpl ? 1 : 0) + "}");
  }
  else if (op == "gesture_tpl") {                              // 单独下发画图模板（64 字节 hex）
    int8_t tpl[TPL_POINTS * 2];
    bool ok = gesture::parseTemplateHex(ble::jsonGet(j, "tpl"), tpl) && gesture::sessionSetTemplate(tpl);
    ack(op, ok, ok ? nullptr : "E_TPL");
  }
  else if (op == "demo_undo") {                                // 撤销最近一次示范（FR2-025）
    uint8_t cnt; bool ok = gesture::undoDemo(cnt);
    ble::sendEvent(String("{\"ev\":\"demo_undone\",\"ok\":") + (ok ? 1 : 0) + ",\"count\":" + cnt + "}");
  }
  else if (op == "train") {                                    // 本地训练（FR2-030~033）
    TrainResult tr = gesture::train();
    String conf;
    for (uint8_t i = 0; i < tr.nconf; i++) { if (i) conf += ","; conf += tr.conflicts[i]; }
    char ev[200];
    snprintf(ev, sizeof(ev), "{\"ev\":\"train\",\"ok\":%d,\"n\":%u,\"thr\":%.3f,\"conflicts\":[%s],\"err\":\"%s\"}",
             tr.ok, tr.n, tr.thr, conf.c_str(), tr.err ? tr.err : "");
    ble::sendEvent(ev); Serial.println(ev);
    if (tr.ok) setMode(MODE_VALIDATE);                         // 训练完进入验证（FR2-034）
  }
  else if (op == "gesture_enable") {                           // 验证通过：保存启用（FR2-035）
    bool ok = gesture::enable();
    ble::sendEvent(String("{\"ev\":\"gesture_enabled\",\"ok\":") + (ok ? 1 : 0) + "}");
    if (ok) setMode(MODE_EXECUTE);
  }
  else if (op == "gesture_cancel") { gesture::sessionCancel(); setMode(MODE_EXECUTE); ack(op, true); }
  else if (op == "gesture_list") sendGestureList();
  else if (op == "gesture_delete") {                           // 删除（FR2-051）
    int id = argInt(j, "gid", -1);
    bool ok = id >= 0 && gesture::get(id) && gesture::remove(id);
    ble::sendEvent(String("{\"ev\":\"gesture_deleted\",\"gid\":") + id + ",\"ok\":" + (ok ? 1 : 0) + "}");
  }
  else if (op == "gesture_bind") { int id = argInt(j, "gid", -1); ack(op, id >= 0 && gesture::bind(id, argInt(j, "ir", 255))); }   // 改绑定（FR2-050）
  else if (op == "gesture_rename") { int id = argInt(j, "gid", -1); ack(op, id >= 0 && gesture::rename(id, ble::jsonGet(j, "name").c_str())); }
  else if (op != "stream") ble::sendEvent(String("{\"ev\":\"err\",\"code\":\"E_UNKNOWN_OP\",\"op\":\"") + op + "\"}");
}

// ---------------- 串口控制台（调试 / 录数据）----------------
static void printHelp() {
  Serial.println(F("命令: help | info | stat | imu on|off | stream on|off | dump on|off | traj on|off | label <名字>"));
  Serial.println(F("      mode idle|learn|validate|execute | pair | unpair | led ok|reject|paired | vib [ms] | sleep"));
  Serial.println(F("      ir learn | ir test | ir blink | ir mon [秒] | ir monstop | ir txcheck | ir save <n> | ir send <n> | bench | glist | gdel <n> | gbegin <n> <名字> | train | genable | gcancel | gbind <手势> <红外>"));
}

static void console() {
  static String line;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c != '\n') { if (line.length() < 120) line += c; continue; }
    String cmd = line; line = ""; cmd.trim();
    if (!cmd.length()) continue;
    g_lastActive = millis();
    if (cmd == "help") printHelp();
    else if (cmd == "info") Serial.println(infoJson());
    else if (cmd == "stat") {
      const ImuStats &st = imu::stats();
      Serial.printf("imu=%s hz=%.1f frames=%lu csum_err=%lu sync_lost=%lu gaps=%lu max_gap=%lums\n", imu::stateName(), st.rate_hz,
                    (unsigned long)st.frames, (unsigned long)st.csum_err, (unsigned long)st.sync_lost, (unsigned long)st.gaps, (unsigned long)st.max_gap_ms);
    }
    else if (cmd == "imu on") imu::powerOn();
    else if (cmd == "imu off") imu::powerOff();
    else if (cmd == "stream on") g_serialStream = true;
    else if (cmd == "stream off") g_serialStream = false;
    else if (cmd == "dump on") g_dumpCsv = true;
    else if (cmd == "dump off") g_dumpCsv = false;
    else if (cmd == "traj on") g_printTraj = true;
    else if (cmd == "traj off") g_printTraj = false;
    else if (cmd.startsWith("label ")) { g_label = cmd.substring(6); g_label.trim(); Serial.printf("label=%s\n", g_label.c_str()); }
    else if (cmd.startsWith("mode ")) { String v = cmd.substring(5); for (int i = 0; i < 4; i++) if (v == MODE_NAME[i]) setMode((Mode)i); }
    else if (cmd == "pair") ble::enterPairing();
    else if (cmd == "unpair") ble::clearPairing();
    else if (cmd == "led ok") fb::flash(FLASH_OK);
    else if (cmd == "led reject") fb::flash(FLASH_REJECT);
    else if (cmd == "led paired") fb::flash(FLASH_PAIRED);
    else if (cmd.startsWith("vib")) fb::vibrate(cmd.length() > 4 ? cmd.substring(4).toInt() : 0);
    else if (cmd == "sleep") goSleep();
    else if (cmd == "ir learn") { ir::learnStart(5000); g_irReported = false; Serial.println("原遥控器对准星头按一下（5 s）"); }
    else if (cmd == "ir test") { if (ir::learnState() == IRL_DONE) Serial.printf("send %d\n", ir::send(ir::learned(), 1)); }
    else if (cmd.startsWith("ir save ")) Serial.printf("save %d\n", store::irSave(cmd.substring(8).toInt(), ir::learned(), 1));
    else if (cmd == "ir monstop") ir::monStop();
    else if (cmd == "ir txcheck") ir::txCheck();
    else if (cmd.startsWith("ir swaptest")) ir::swapTest(cmd.length() > 12 ? constrain(cmd.substring(12).toInt(), 8, 30) : 15);
    else if (cmd.startsWith("ir mon")) { int sec = cmd.length() > 7 ? cmd.substring(7).toInt() : 20; ir::monStart((uint32_t)constrain(sec, 1, 120) * 1000); }   // 调试：原始电平监听
    else if (cmd == "ir blink") {                                // 调试：发射管 38 kHz 约 1.8 s（600 µs 亮 / 1800 µs 灭），手机前置摄像头可见
      static IrCode c; c.freq_khz = 38; c.n = 300;               // 150 个符号 × 2.4 ms = 360 ms/帧，小于 rmtWrite 的 500 ms 超时
      for (uint16_t i = 0; i < c.n; i++) c.us[i] = (i % 2 == 0) ? 600 : 1800;   // 600 µs 发射 / 1800 µs 间隔（25%，接近真实遥控码），避免发热
      Serial.printf("blink %d\n", ir::send(c, 5));
    }
    else if (cmd.startsWith("ir send ")) { static IrCode c; uint8_t rep; int id = cmd.substring(8).toInt(); if (store::irLoad(id, c, rep)) Serial.printf("send %d\n", ir::send(c, rep)); }
    else if (cmd == "bench") gesture::benchmark();
    else if (cmd == "glist") {
      for (uint8_t i = 0; i < MAX_GESTURES; i++) { const GestureRec *g = gesture::get(i); if (g) Serial.printf("%u %s ir=%d closed=%d thr=%.3f hits=%u\n", g->id, g->name, g->ir_id == 0xFF ? -1 : g->ir_id, g->closed, g->thr, g->hits); }
    }
    else if (cmd.startsWith("gdel ")) Serial.printf("del %d\n", gesture::remove(cmd.substring(5).toInt()));
    else if (cmd.startsWith("gbegin ")) {                      // gbegin <id> <名字>：不带画图模板的学习会话
      String rest = cmd.substring(7); int sp = rest.indexOf(' ');
      int id = rest.substring(0, sp < 0 ? rest.length() : sp).toInt();
      String nm = sp < 0 ? String("g") + id : rest.substring(sp + 1);
      if (gesture::sessionBegin(id, nm.c_str(), 255, nullptr)) { setMode(MODE_LEARN); Serial.println("开始示范：按住比划 → 松开，至少 4 次，然后 train"); }
    }
    else if (cmd == "train") { TrainResult tr = gesture::train(); Serial.printf("train ok=%d n=%u thr=%.3f conflicts=%u %s\n", tr.ok, tr.n, tr.thr, tr.nconf, tr.err ? tr.err : ""); if (tr.ok) setMode(MODE_VALIDATE); }
    else if (cmd == "genable") { Serial.printf("enable %d\n", gesture::enable()); setMode(MODE_EXECUTE); }
    else if (cmd == "gcancel") { gesture::sessionCancel(); setMode(MODE_EXECUTE); }
    else if (cmd.startsWith("gbind ")) { String r = cmd.substring(6); int sp = r.indexOf(' '); Serial.printf("bind %d\n", gesture::bind(r.substring(0, sp).toInt(), r.substring(sp + 1).toInt())); }
    else Serial.println("? 输入 help 查看命令");
  }
}

// ---------------- setup / loop ----------------
void setup() {
  Serial.begin(115200);
  uint32_t t0 = millis();
  while (!Serial && millis() - t0 < 300) delay(10);           // USB CDC 未连接时不等待
  ir::begin();                                                 // 红外接收头断电、发射脚低电平
  power::begin();
  fb::begin();
  keys::begin();
  imu::begin();
  imu::onSample(onImuSample);
  Serial.printf("\nmagic_RB fw %s (%s), wake=%s, batt=%umV\n", FW_VERSION, HW_VERSION, power::wokeByKey() ? "key" : "reset", power::batt().mv);

  if (power::batt().cutoff) { Serial.println("[app] battery cutoff"); fb::flash(FLASH_REJECT); delay(800); power::deepSleep(); }

  imu::powerOn();                                              // 唤醒后即给 IMU 上电，约 5 s 后就绪（KEY-01）
  store::begin();
  gesture::begin();
  ble::begin();
  ble::onCommand(onBleCommand);
  g_lastActive = millis();
  updateLed();
  printHelp();
}

static void onDisconnectCheck() {
  // 断线（F-07 / FR-080）：取消当前采集与学习会话，半截示范不保存，回到日常执行
  static bool wasConn = false;
  bool c = ble::connected();
  if (wasConn && !c) {
    if (capture::active()) capture::abort();
    if (ir::busy()) { ir::learnCancel(); g_irReported = true; }
    if (g_mode == MODE_LEARN || g_mode == MODE_VALIDATE) { gesture::sessionCancel(); setMode(MODE_EXECUTE); Serial.println("[app] disconnected: learning cancelled"); }
  }
  wasConn = c;
}

void loop() {
  imu::poll();
  onDisconnectCheck();
  power::poll();
  ble::poll();
  pollIrLearn();
  KeyEvent e = keys::poll();
  if (e != KEY_NONE) { onKey(e); Serial.printf("[key] %s %lums\n", keys::name(e), (unsigned long)keys::lastDuration()); }
  console();
  updateLed();
  fb::poll();

  // 低电关机（F-05）
  static uint32_t lowSince = 0;
  if (power::batt().cutoff) { if (!lowSince) lowSince = millis(); else if (millis() - lowSince > 5000) goSleep(); }
  else lowSince = 0;

  // 无操作 60 s 深睡（KEY-10）：连接 APP、录数据、配对中、学红外、充电中都不睡
  bool busy = keys::pressed() || ble::connected() || ble::pairing() || g_serialStream || ir::busy() || power::batt().ext_power;
  if (busy) g_lastActive = millis();
  if (millis() - g_lastActive > IDLE_SLEEP_MS) goSleep();
}
