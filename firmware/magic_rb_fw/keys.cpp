#include "keys.h"
#include "config.h"

static bool s_raw = false, s_stable = false;
static uint32_t s_rawChangeMs = 0, s_downMs = 0, s_dur = 0, s_activity = 0;
static bool s_firedTimeout = false, s_firedLong = false, s_firedXLong = false, s_firedStuck = false;
static uint32_t s_clearPendingUntil = 0;
static bool s_ignoreFirst = false;   // 唤醒时按键还按着：这次松手不算任何操作

namespace keys {

void begin() {
  pinMode(PIN_KEY, INPUT_PULLUP);
  s_raw = s_stable = (digitalRead(PIN_KEY) == LOW);
  s_activity = millis();
  if (s_stable) { s_downMs = millis(); s_firedTimeout = s_firedLong = s_firedXLong = s_firedStuck = false; s_ignoreFirst = true; }
}

KeyEvent poll() {
  uint32_t now = millis();
  bool r = (digitalRead(PIN_KEY) == LOW);
  if (r != s_raw) { s_raw = r; s_rawChangeMs = now; }

  if (s_raw != s_stable && now - s_rawChangeMs >= KEY_DEBOUNCE_MS) {
    s_stable = s_raw;
    s_activity = now;
    if (s_stable) {                                   // 按下
      s_downMs = now;
      s_firedTimeout = s_firedLong = s_firedXLong = s_firedStuck = false;
      return KEY_HOLD_START;
    }
    s_dur = now - s_downMs;                           // 松开
    if (s_ignoreFirst) { s_ignoreFirst = false; return KEY_NONE; }
    if (s_firedStuck) return KEY_NONE;
    if (s_firedLong || s_firedXLong) {
#if KEY_CLEAR_TWO_STEP
      if (s_firedXLong) s_clearPendingUntil = now + KEY_CLEAR_CONFIRM_MS;
#endif
      return KEY_NONE;                                // 长按类已在按住期间触发
    }
    if (s_dur < KEY_SHORT_MAX_MS) {
#if KEY_CLEAR_TWO_STEP
      if (s_clearPendingUntil && now < s_clearPendingUntil) { s_clearPendingUntil = 0; return KEY_CLEAR_CONFIRMED; }
#endif
      // 短按同时也可能是一次很短的采集：< 0.3 s 一律按短按处理，0.3–0.5 s 交给上层按采集处理
      if (s_dur < KEY_CAPTURE_MIN_MS) return KEY_SHORT;
    }
    if (s_dur >= KEY_CAPTURE_MIN_MS && s_dur <= KEY_CAPTURE_MAX_MS) return KEY_HOLD_END;
    return KEY_HOLD_INVALID;
  }

  if (s_stable) {                                     // 按住期间的时间点事件
    uint32_t held = now - s_downMs;
    if (!s_firedTimeout && held > KEY_CAPTURE_MAX_MS) { s_firedTimeout = true; return KEY_CAPTURE_TIMEOUT; }
    if (!s_firedLong && held >= KEY_LONG_MS) { s_firedLong = true; return KEY_LONG; }
    if (!s_firedXLong && held >= KEY_XLONG_MS) { s_firedXLong = true; return KEY_XLONG; }
    if (!s_firedStuck && held >= KEY_STUCK_MS) { s_firedStuck = true; return KEY_STUCK; }
  }
  if (s_clearPendingUntil && now >= s_clearPendingUntil) s_clearPendingUntil = 0;
  return KEY_NONE;
}

bool pressed() { return s_stable; }
uint32_t lastDuration() { return s_dur; }
uint32_t lastActivityMs() { return s_activity; }

const char *name(KeyEvent e) {
  switch (e) {
    case KEY_SHORT: return "short"; case KEY_HOLD_START: return "hold_start"; case KEY_HOLD_END: return "hold_end";
    case KEY_HOLD_INVALID: return "hold_invalid"; case KEY_CAPTURE_TIMEOUT: return "capture_timeout"; case KEY_LONG: return "long5s";
    case KEY_XLONG: return "long15s"; case KEY_CLEAR_CONFIRMED: return "clear_confirmed"; case KEY_STUCK: return "stuck20s";
    default: return "none";
  }
}

}  // namespace keys
