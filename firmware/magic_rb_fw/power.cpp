#include "power.h"
#include "config.h"
#include "esp_sleep.h"
#include "driver/rtc_io.h"

static BattInfo s_b = {};
static uint32_t s_lastMs = 0;
static float s_filt = 0;
static bool s_woke = false;

// 1S 锂聚合物放电曲线（轻载）近似：电压(mV) → 电量(%)
static uint8_t mvToPercent(uint16_t mv) {
  static const uint16_t V[] = {3300, 3500, 3600, 3700, 3750, 3800, 3870, 3950, 4050, 4150};
  static const uint8_t  P[] = {   0,    5,   10,   20,   30,   40,   55,   70,   85,  100};
  if (mv <= V[0]) return 0;
  for (int i = 1; i < 10; i++) if (mv <= V[i]) return P[i - 1] + (uint32_t)(P[i] - P[i - 1]) * (mv - V[i - 1]) / (V[i] - V[i - 1]);
  return 100;
}

static uint16_t readMv() {
  uint32_t acc = 0;
  for (int i = 0; i < 8; i++) acc += analogReadMilliVolts(PIN_VBAT_ADC);
  return (uint16_t)(acc / 8 * VBAT_DIVIDER);
}

namespace power {

void begin() {
  s_woke = (esp_sleep_get_wakeup_cause() == ESP_SLEEP_WAKEUP_EXT0);
  rtc_gpio_deinit((gpio_num_t)PIN_KEY);              // 深睡后把唤醒脚交还给数字 IO
  gpio_hold_dis((gpio_num_t)PIN_IMU_EN);             // 解除深睡时的引脚保持，否则 IMU 无法重新上电
  gpio_hold_dis((gpio_num_t)PIN_IR_RX_PWR);
  gpio_deep_sleep_hold_dis();
  pinMode(PIN_CHG_N, INPUT_PULLUP);
  pinMode(PIN_PGOOD_N, INPUT_PULLUP);
  analogReadResolution(12);
  analogSetPinAttenuation(PIN_VBAT_ADC, ADC_11db);
  s_filt = readMv();
  s_lastMs = 0;
  poll();
}

void poll() {
  uint32_t now = millis();
  if (s_lastMs && now - s_lastMs < 500) return;
  s_lastMs = now;
  s_filt = s_filt * 0.8f + readMv() * 0.2f;
  s_b.mv = (uint16_t)s_filt;
  s_b.percent = mvToPercent(s_b.mv);
  s_b.charging = digitalRead(PIN_CHG_N) == LOW;
  s_b.ext_power = digitalRead(PIN_PGOOD_N) == LOW;
  // 回差：进入低电后要回升 80 mV 才解除
  if (s_b.ext_power) s_b.low = false;
  else if (!s_b.low && s_b.mv < VBAT_LOW_MV) s_b.low = true;
  else if (s_b.low && s_b.mv > VBAT_LOW_MV + VBAT_HYST_MV) s_b.low = false;
  s_b.cutoff = !s_b.ext_power && s_b.mv > 1000 && s_b.mv < VBAT_CUTOFF_MV;   // mv<1000 视为无电池/测量异常
}

const BattInfo &batt() { return s_b; }
bool wokeByKey() { return s_woke; }

void deepSleep() {
  // 所有外设关断：IMU 断电（R26 下拉保持）、红外接收头断电、马达 / 红外发射脚有下拉
  digitalWrite(PIN_IMU_EN, LOW);
  pinMode(PIN_IR_RX_PWR, OUTPUT); digitalWrite(PIN_IR_RX_PWR, LOW);
  ledcWrite(PIN_MOTOR, 0);
  for (int p : {PIN_LED_R, PIN_LED_G, PIN_LED_B}) { ledcDetach(p); pinMode(p, INPUT); }   // 阴极悬空 = 灯灭
  gpio_hold_en((gpio_num_t)PIN_IMU_EN);
  gpio_hold_en((gpio_num_t)PIN_IR_RX_PWR);
  gpio_deep_sleep_hold_en();
  // 等按键松开再睡，避免立刻被唤醒
  uint32_t t0 = millis();
  while (digitalRead(PIN_KEY) == LOW && millis() - t0 < 3000) delay(10);
  rtc_gpio_pullup_en((gpio_num_t)PIN_KEY);
  rtc_gpio_pulldown_dis((gpio_num_t)PIN_KEY);
  esp_sleep_enable_ext0_wakeup((gpio_num_t)PIN_KEY, 0);
  Serial.println("[power] deep sleep, press SW1 to wake");
  Serial.flush();
  esp_deep_sleep_start();
}

}  // namespace power
