#include "feedback.h"
#include "config.h"

// RGB 为共阳：阴极接 GPIO，低电平点亮 → PWM 占空比取反
static LedMode s_mode = LED_OFF;
static int8_t s_flash = -1;
static uint32_t s_flashStart = 0;
static uint32_t s_motorOffAt = 0;
static bool s_inhibit = false;

static void rgb(uint8_t r, uint8_t g, uint8_t b) {
  ledcWrite(PIN_LED_R, 255 - r);
  ledcWrite(PIN_LED_G, 255 - g);
  ledcWrite(PIN_LED_B, 255 - b);
}

static void showMode(uint32_t now) {
  switch (s_mode) {
    case LED_OFF:      rgb(0, 0, 0); break;
    case LED_BOOT:     rgb(0, 120, 0); break;
    case LED_READY: {  // 2.5 s 周期慢呼吸
      float ph = (now % 2500) / 2500.0f;
      float k = 0.5f - 0.5f * cosf(ph * 2 * PI);
      rgb(0, (uint8_t)(8 + k * 110), 0); break;
    }
    case LED_LEARN:    rgb(0, 0, 160); break;
    case LED_PAIRING:  rgb(0, 0, ((now / 150) % 2) ? 200 : 0); break;
    case LED_CHARGING: rgb(160, 90, 0); break;
    case LED_LOW_BATT: rgb(((now / 800) % 2) ? 160 : 0, 0, 0); break;
    case LED_FAULT:    rgb(160, 0, 0); break;
  }
}

// 返回 true 表示事件灯效仍在进行
static bool showFlash(uint32_t now) {
  if (s_flash < 0) return false;
  uint32_t t = now - s_flashStart;
  switch ((LedFlash)s_flash) {
    case FLASH_OK:        if (t < 250) { rgb(0, 220, 0); return true; } break;
    case FLASH_REJECT:    if (t < 700) { rgb(((t / 175) % 2) == 0 ? 220 : 0, 0, 0); return true; } break;
    case FLASH_CANCEL:    if (t < 150) { rgb(220, 0, 0); return true; } break;
    case FLASH_PAIRED:    if (t < 2000) { rgb(0, 0, 220); return true; } break;
    case FLASH_CLEARED:   if (t < 1800) { bool red = ((t / 300) % 2) == 0; rgb(red ? 220 : 0, 0, red ? 0 : 220); return true; } break;
    case FLASH_CLEAR_ASK: if (t < KEY_CLEAR_CONFIRM_MS) { bool red = ((t / 300) % 2) == 0; rgb(red ? 220 : 0, 0, red ? 0 : 220); return true; } break;
  }
  s_flash = -1;
  return false;
}

namespace fb {

void begin() {
  ledcAttach(PIN_LED_R, 5000, 8);
  ledcAttach(PIN_LED_G, 5000, 8);
  ledcAttach(PIN_LED_B, 5000, 8);
  rgb(0, 0, 0);
  ledcAttach(PIN_MOTOR, 20000, 8);   // 20 kHz，听不到啸叫
  ledcWrite(PIN_MOTOR, 0);
}

void setMode(LedMode m) { s_mode = m; }
LedMode mode() { return s_mode; }
void flash(LedFlash f) { s_flash = f; s_flashStart = millis(); }

void vibrate(uint16_t ms) {
  if (s_inhibit) return;
  ledcWrite(PIN_MOTOR, MOTOR_DUTY);
  s_motorOffAt = millis() + (ms ? ms : MOTOR_PULSE_MS);
}

void inhibitVibration(bool on) {
  s_inhibit = on;
  if (on) { ledcWrite(PIN_MOTOR, 0); s_motorOffAt = 0; }
}

void poll() {
  uint32_t now = millis();
  if (!showFlash(now)) showMode(now);
  if (s_motorOffAt && (int32_t)(now - s_motorOffAt) >= 0) { ledcWrite(PIN_MOTOR, 0); s_motorOffAt = 0; }
}

void allOff() { rgb(0, 0, 0); ledcWrite(PIN_MOTOR, 0); s_motorOffAt = 0; s_flash = -1; }

}  // namespace fb
