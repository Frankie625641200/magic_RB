#include "ir.h"
#include "config.h"
#include "driver/gpio.h"
#include "soc/gpio_reg.h"

// 接收：TSOP75438 输出低电平 = 收到 38 kHz 载波（mark）。RMT 1 MHz（1 tick = 1 µs）
// 发射：RMT 1 MHz + 38 kHz 载波（占空比 33%），高电平 = Q2 导通 = 发射管亮
#define RX_SYMBOLS      (IR_MAX_EDGES / 2)
#define RX_IDLE_US      25000       // 超过 25 ms 无变化 = 一帧结束（只学第一帧，重复帧不要）
#define RX_FILTER_US    3           // 小于 3 µs 的毛刺滤掉（S3 RMT 滤波上限约 3.18 µs，超过则 rmt_receive 报错、接收无法启动）
#define MIN_EDGES       8           // 少于 8 段判为太短 / 噪声

static rmt_data_t s_rx[RX_SYMBOLS];
static size_t s_rxN = 0;
static bool s_rxInit = false, s_txInit = false;
static IrLearnState s_state = IRL_IDLE;
static IrLearnFail s_fail = IRF_NONE;
static uint32_t s_deadline = 0;
static IrCode s_code;
static rmt_data_t s_tx[IR_MAX_EDGES / 2 + 4];

static void rxPower(bool on) {
  digitalWrite(PIN_IR_RX_PWR, on ? HIGH : LOW);
}

static void armRx() {
  s_rxN = RX_SYMBOLS;
  rmtReadAsync(PIN_IR_RX, s_rx, &s_rxN);
}

static void finishLearn() {
  // RMT 符号 → mark/space 序列（第一个应为 mark，即低电平）
  s_code.freq_khz = 38;
  s_code.n = 0;
  bool overflow = (s_rxN >= RX_SYMBOLS);
  for (size_t i = 0; i < s_rxN && s_code.n < IR_MAX_EDGES; i++) {
    uint16_t d[2] = {(uint16_t)s_rx[i].duration0, (uint16_t)s_rx[i].duration1};
    uint8_t lv[2] = {(uint8_t)s_rx[i].level0, (uint8_t)s_rx[i].level1};
    for (int k = 0; k < 2; k++) {
      if (d[k] == 0) continue;                       // 0 = 帧结束
      bool mark = (lv[k] == 0);
      bool expectMark = (s_code.n % 2 == 0);
      if (s_code.n == 0 && !mark) continue;          // 跳过开头的空闲电平
      if (mark != expectMark && s_code.n > 0) { s_code.us[s_code.n - 1] += d[k]; continue; }   // 同电平合并
      if (s_code.n < IR_MAX_EDGES) s_code.us[s_code.n++] = d[k];
    }
  }
  if (s_code.n % 2 == 0 && s_code.n > 0) s_code.n--;   // 以 mark 结尾，去掉末尾空闲
  if (overflow) { s_state = IRL_FAILED; s_fail = IRF_TOO_LONG; }
  else if (s_code.n < MIN_EDGES) { s_state = IRL_FAILED; s_fail = (s_code.n == 0 ? IRF_NOISE : IRF_TOO_SHORT); }
  else { s_state = IRL_DONE; s_fail = IRF_NONE; }
}

namespace ir {

void begin() {
  pinMode(PIN_IR_RX_PWR, OUTPUT);
  rxPower(false);
  pinMode(PIN_IR_TX, OUTPUT);
  digitalWrite(PIN_IR_TX, LOW);
}

bool learnStart(uint32_t timeout_ms) {
  if (!s_rxInit) {
    s_rxInit = rmtInit(PIN_IR_RX, RMT_RX_MODE, RMT_MEM_NUM_BLOCKS_4, 1000000);
    if (!s_rxInit) { Serial.println("[ir] rx init failed"); return false; }
    rmtSetRxMaxThreshold(PIN_IR_RX, RX_IDLE_US);
    rmtSetRxMinThreshold(PIN_IR_RX, RX_FILTER_US);
  }
  rxPower(true);
  delay(30);                                          // 接收头上电稳定（TSOP 约 20 ms）
  s_state = IRL_WAITING;
  s_fail = IRF_NONE;
  s_deadline = millis() + timeout_ms;
  armRx();
  return true;
}

void learnCancel() {
  if (s_state == IRL_WAITING) s_state = IRL_IDLE;
  rxPower(false);
}

void monPoll();

void poll() {
  monPoll();
  if (s_state != IRL_WAITING) return;
  if (rmtReceiveCompleted(PIN_IR_RX)) {
    finishLearn();
    if (s_state == IRL_FAILED && s_fail == IRF_NOISE && millis() < s_deadline) { s_state = IRL_WAITING; armRx(); return; }   // 噪声：继续等
    rxPower(false);
    return;
  }
  if ((int32_t)(millis() - s_deadline) > 0) {
    s_state = IRL_FAILED; s_fail = IRF_TIMEOUT;
    rxPower(false);
  }
}

IrLearnState learnState() { return s_state; }
IrLearnFail learnFail() { return s_fail; }
const IrCode &learned() { return s_code; }

const char *failName(IrLearnFail f) {
  switch (f) { case IRF_TIMEOUT: return "timeout"; case IRF_TOO_SHORT: return "too_short"; case IRF_TOO_LONG: return "too_long"; case IRF_NOISE: return "noise"; default: return "none"; }
}

// 准备发射：初始化 RMT、设置载波、把 mark/space 转成 RMT 符号。返回符号数，失败返回 0
static size_t txPrepare(const IrCode &c) {
  if (c.n == 0) return 0;
  if (!s_txInit) {
    s_txInit = rmtInit(PIN_IR_TX, RMT_TX_MODE, RMT_MEM_NUM_BLOCKS_4, 1000000);
    if (!s_txInit) { Serial.println("[ir] tx init failed"); return 0; }
    rmtSetEOT(PIN_IR_TX, 0);                          // 空闲低电平 = 不发射
  }
  // 注意 Arduino-ESP32 3.3.x：carrier_level 实际映射为 polarity_active_low，duty 取值 0~1。
  // 旧写法 (true, 33.0f) 会变成"载波调制在低电平 + 50% 占空比"：mark 期间 Q2 常通、space 期间也半通，
  // 发射管/R19 平均电流约为设计值 2~3 倍，2026-11-22 连续 ir blink 时烧毁前端板 R19（10 Ω 1206）。
  if (!rmtSetCarrier(PIN_IR_TX, true, false, (c.freq_khz ? c.freq_khz : 38) * 1000, 0.33f)) {   // 载波只调制高电平（mark），33%
    Serial.println("[ir] carrier config failed, refuse to send");
    return 0;
  }
  // mark/space → RMT 符号（每段最长 32767 µs）
  size_t ns = 0;
  for (uint16_t i = 0; i < c.n; i += 2) {
    uint16_t mk = c.us[i];
    uint16_t sp = (i + 1 < c.n) ? c.us[i + 1] : 100;
    if (mk > 32767) mk = 32767;
    s_tx[ns].level0 = 1; s_tx[ns].duration0 = mk;
    s_tx[ns].level1 = 0; s_tx[ns].duration1 = sp > 32767 ? 32767 : sp;
    ns++;
  }
  return ns;
}

bool send(const IrCode &c, uint8_t repeat) {
  size_t ns = txPrepare(c);
  if (!ns) return false;
  bool ok = true;
  for (uint8_t r = 0; r < (repeat ? repeat : 1); r++) {
    ok &= rmtWrite(PIN_IR_TX, s_tx, ns, 500);
    if (repeat > 1) delay(40);                        // 帧间隔
  }
  return ok;                                          // 空闲电平由 RMT EOT 保持低（不发射）
}

// 自检：发 10 个 600 µs mark / 1800 µs space，同时高速回读 IO2 实际电平，统计占空比与载波频率。
// 不需要接前端板。正确：整体占空约 8%（25% × 33%），mark 内约 38 kHz；旧 bug 时整体 > 50%。
bool txCheck() {
  static IrCode c; c.freq_khz = 38; c.n = 20;
  for (uint16_t i = 0; i < c.n; i++) c.us[i] = (i % 2 == 0) ? 600 : 1800;
  size_t ns = txPrepare(c);
  if (!ns) return false;
  gpio_input_enable((gpio_num_t)PIN_IR_TX);           // 让输出脚也能回读
  uint32_t total = 0, high = 0, rises = 0; int last = 0;
  const uint32_t win_us = 10 * 2400 + 3000;
  rmtWriteAsync(PIN_IR_TX, s_tx, ns);
  uint32_t t0 = micros();
  while (micros() - t0 < win_us) {
    int v = (REG_READ(GPIO_IN_REG) >> PIN_IR_TX) & 1;
    total++; high += v; if (v && !last) rises++; last = v;
  }
  float duty = total ? 100.0f * high / total : 0;
  float khz = rises / (10 * 0.6f);                     // 上升沿数 / 总 mark 时长（ms）
  bool ok = duty > 4 && duty < 14 && khz > 30 && khz < 46;
  Serial.printf("[irtx] samples=%lu high=%.1f%% rises=%lu carrier~%.1fkHz idle=%d -> %s\n",
                (unsigned long)total, duty, (unsigned long)rises, khz, (REG_READ(GPIO_IN_REG) >> PIN_IR_TX) & 1,
                ok ? "OK 载波与占空比正确，可以接前端板" : "FAIL 波形不对，不要接前端板发射");
  return ok;
}

// 调试：验证接收头 U4 的 VS / OUT 是否对调（实物转 180° 或封装焊盘顺序反了）。
// 假设对调：IO21 实际接 VS、RX_VCC（R21 → IO16）实际接 OUT。于是用 IO21 输出高电平（最弱驱动 ~5 mA）给它供电，
// IO16 改输入读 OUT。按住遥控器时 IO16 有变化 = 确认对调。若实际没对调：VS 仍无供电，接收头不工作，也不会顶牛。
void swapTest(uint32_t secs) {
#if FRONT_U4_SWAPPED
  (void)secs;
  Serial.println("[irswap] 已在 config.h 用 FRONT_U4_SWAPPED 对换脚位，本测试不再适用；直接用 ir mon");
  return;
#endif
  if (s_state == IRL_WAITING) learnCancel();
  if (monActive()) monStop();
  if (s_rxInit) { rmtDeinit(PIN_IR_RX); s_rxInit = false; }
  pinMode(PIN_IR_RX_PWR, INPUT);                       // IO16 → 输入，读"OUT"
  gpio_set_drive_capability((gpio_num_t)PIN_IR_RX, GPIO_DRIVE_CAP_0);
  pinMode(PIN_IR_RX, OUTPUT);
  digitalWrite(PIN_IR_RX, HIGH);                       // IO21 → 当作 VS 供电
  delay(1000);                                         // C21（4.7 µF）经内部 30 kΩ 上拉充电
  Serial.printf("[irswap] start %lus, IO21 powers U4 pin? IO16 idle=%d\n", (unsigned long)secs, digitalRead(PIN_IR_RX_PWR));
  Serial.println("[irswap] 前 4 秒不要按；看到 PRESS 后按住遥控器任意键不放；看到 RELEASE 后松开");
  uint32_t t0 = millis(), lastSec = 0, edges = 0, lows = 0, samples = 0;
  uint32_t ph[3] = {0, 0, 0}, phLow[3] = {0, 0, 0}, phN[3] = {0, 0, 0};
  int last = digitalRead(PIN_IR_RX_PWR);
  uint32_t total = secs * 1000;
  while (millis() - t0 < total) {
    uint32_t el = millis() - t0;
    int phase = el < 4000 ? 0 : (el < total - 3000 ? 1 : 2);
    int v = digitalRead(PIN_IR_RX_PWR);
    if (v != last) { ph[phase]++; edges++; last = v; }
    phN[phase]++; if (!v) phLow[phase]++;
    samples++; if (!v) lows++;
    if (el / 1000 != lastSec) {
      lastSec = el / 1000;
      if (lastSec == 4) Serial.println("[irswap] >>> PRESS 按住遥控器");
      if (lastSec == (total - 3000) / 1000) Serial.println("[irswap] >>> RELEASE 松开");
      Serial.printf("[irswap] t=%lus IO16=%d edges=%lu\n", (unsigned long)lastSec, v, (unsigned long)edges);
      edges = 0;
    }
    delayMicroseconds(20);
  }
  digitalWrite(PIN_IR_RX, LOW);
  pinMode(PIN_IR_RX, INPUT);
  gpio_set_drive_capability((gpio_num_t)PIN_IR_RX, GPIO_DRIVE_CAP_2);
  pinMode(PIN_IR_RX_PWR, OUTPUT);
  digitalWrite(PIN_IR_RX_PWR, LOW);                    // 恢复：接收头断电
  for (int i = 0; i < 3; i++)
    Serial.printf("[irswap] phase%d(%s) edges=%lu low=%.1f%%\n", i, i == 0 ? "未按" : (i == 1 ? "按住" : "松开"),
                  (unsigned long)ph[i], phN[i] ? 100.0f * phLow[i] / phN[i] : 0.0f);
  bool swapped = ph[1] > 10 && ph[1] > 5 * (ph[0] + ph[2] + 1);
  Serial.printf("[irswap] result -> %s\n", swapped ? "确认 U4 的 VS/OUT 对调（按遥控器时 IO16 有信号）" : "未见按键相关信号（未对调，或接收头损坏，或没按到）");
}

bool busy() { return s_state == IRL_WAITING || monActive(); }

// ---------------- 调试：原始电平监听 ----------------
#define MON_BUF  256
static volatile uint32_t m_edges = 0, m_lastUs = 0;
static volatile uint16_t m_w[MON_BUF];
static volatile uint16_t m_n = 0;
static bool m_on = false;
static uint32_t m_end = 0, m_tick = 0, m_t0 = 0, m_secEdges = 0, m_total = 0, m_frames = 0;

static void IRAM_ATTR monIsr() {
  uint32_t now = micros();
  uint32_t d = now - m_lastUs;
  m_lastUs = now;
  m_edges = m_edges + 1;
  uint16_t n = m_n;
  if (n < MON_BUF) { m_w[n] = d > 65535 ? 65535 : d; m_n = n + 1; }
}

void monStart(uint32_t ms) {
  if (s_state == IRL_WAITING) learnCancel();
  if (s_rxInit) { rmtDeinit(PIN_IR_RX); s_rxInit = false; }   // 释放 RMT，改用 GPIO 中断
#if FRONT_U4_SWAPPED
  // 对换模式：OUT 只靠 TSOP 内部 30 kΩ 上拉到 VS；C21/C22 若还在，RC 约 150 ms，所以等 600 ms 再读，且不用内部下拉（会分压到约 2 V）
  rxPower(false); pinMode(PIN_IR_RX, INPUT); delay(600);
  int offLv = digitalRead(PIN_IR_RX);
  rxPower(true); delay(600);
  int onLv = digitalRead(PIN_IR_RX);
  Serial.printf("[irmon] wiring check (swapped, IO21=VS IO16=OUT): rx_pwr_off=%d rx_pwr_on=%d -> %s\n", offLv, onLv,
                (offLv == 0 && onLv == 1) ? "OK 接收头已接通" :
                (onLv == 0 ? "FAIL 上电后输出仍为0：接收头没电/线没导通/接收头损坏" : "?? 断电也为1：IO16被别处拉高"));
#else
  // 判别接线：内部下拉下读电平。接收头断电时应为 0；上电后 TSOP 输出把它顶到 1 才说明接收头真的接通
  rxPower(false); pinMode(PIN_IR_RX, INPUT_PULLDOWN); delay(50);
  int offPd = digitalRead(PIN_IR_RX);
  rxPower(true); delay(50);
  int onPd = digitalRead(PIN_IR_RX);
  Serial.printf("[irmon] wiring check (pulldown): rx_pwr_off=%d rx_pwr_on=%d -> %s\n", offPd, onPd,
                (offPd == 0 && onPd == 1) ? "OK 接收头已接通" : (onPd == 0 ? "FAIL 上电后仍为0：接收头没电/输出没接到IO21/线束错位" : "?? 断电也为1：IO21被别处拉高"));
  // 第二步：接收头断电（IO16 低）+ IO21 内部上拉（约 45 kΩ，微安级电流，安全）
  //   读 1 → IO21 悬空：线没导通 / 没插到位 / 断线
  //   读 0 → IO21 接到了前端板某个对地有通路的东西：
  //          线交叉时 IO21→J9-1→R19/R20→发射管正向→J9-2→IO16(低)，被钳到约 1 V；或接收头输出异常
  if (!(offPd == 0 && onPd == 1)) {
    rxPower(false); pinMode(PIN_IR_RX, INPUT_PULLUP); delay(50);
    int offPu = digitalRead(PIN_IR_RX);
    Serial.printf("[irmon] wiring check (pullup, rx_pwr_off): %d -> %s\n", offPu,
                  offPu ? "IO21 悬空：线没导通/没插到位/断线" : "IO21 有负载：线已导通。若 C21 带电量到约 4.3 V 为线束 1<->5 交叉；约 3.3 V 为接收头损坏；约 0 V 为接收头供电断路");
    rxPower(true); delay(30);
  }
#endif
  pinMode(PIN_IR_RX, INPUT);
  delay(30);
  m_edges = 0; m_n = 0; m_lastUs = micros();
  m_secEdges = 0; m_total = 0; m_frames = 0;
  attachInterrupt(PIN_IR_RX, monIsr, CHANGE);
  m_on = true; m_t0 = millis(); m_end = m_t0 + ms; m_tick = m_t0;
  Serial.printf("[irmon] start %lu ms, rx_pwr=1, idle_level=%d (1=正常空闲高电平)\n", (unsigned long)ms, digitalRead(PIN_IR_RX));
}

static void monFlushFrame(bool force) {
  // 一帧：有边沿且最后一个边沿之后静默 > 30 ms
  if (m_n == 0) return;
  if (!force && (micros() - m_lastUs) < 30000) return;
  noInterrupts();
  uint16_t n = m_n; uint16_t w[MON_BUF];
  for (uint16_t i = 0; i < n; i++) w[i] = m_w[i];
  m_n = 0;
  interrupts();
  m_frames++;
  Serial.printf("[irmon] frame #%lu edges=%u widths_us=", (unsigned long)m_frames, n);
  for (uint16_t i = 1; i < n && i <= 24; i++) Serial.printf("%u%s", w[i], i < n - 1 && i < 24 ? "," : "");   // w[0] 是帧前静默，跳过
  Serial.println(n > 25 ? ",..." : "");
}

void monStop() {
  if (!m_on) return;
  detachInterrupt(PIN_IR_RX);
  monFlushFrame(true);
  m_total += m_edges;
  m_on = false;
  int lvl = digitalRead(PIN_IR_RX);
  rxPower(false);
  Serial.printf("[irmon] end total_edges=%lu frames=%lu idle_level=%d\n", (unsigned long)m_total, (unsigned long)m_frames, lvl);
}

bool monActive() { return m_on; }

void monPoll() {
  if (!m_on) return;
  monFlushFrame(false);
  uint32_t now = millis();
  if (now - m_tick >= 1000) {
    m_tick += 1000;
    noInterrupts(); uint32_t e = m_edges; m_edges = 0; interrupts();
    m_total += e;
    Serial.printf("[irmon] t=%lus level=%d edges=%lu\n", (unsigned long)((now - m_t0) / 1000), digitalRead(PIN_IR_RX), (unsigned long)e);
  }
  if ((int32_t)(now - m_end) >= 0) monStop();
}

}  // namespace ir
