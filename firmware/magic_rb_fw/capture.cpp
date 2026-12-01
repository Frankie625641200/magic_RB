#include "capture.h"
#include "config.h"

static ImuSample s_buf[CAPTURE_MAX_SAMPLES];
static uint16_t s_n = 0;
static bool s_active = false;
static bool s_checkBase = false;
static uint16_t s_lastSeq = 0;
static bool s_gap = false, s_sat = false;
static float s_maxGyr = 0;

namespace capture {

void start(bool checkBaseline) {
  s_n = 0; s_gap = false; s_sat = false; s_maxGyr = 0;
  s_checkBase = checkBaseline;
  s_active = true;
}

void feed(const ImuSample &s) {
  if (!s_active) return;
  if (s_n > 0 && (uint16_t)(s.seq - s_lastSeq) != 1) s_gap = true;
  s_lastSeq = s.seq;
  if (imu::saturated(s)) s_sat = true;
  float g = sqrtf(s.gx * s.gx + s.gy * s.gy + s.gz * s.gz);
  if (g > s_maxGyr) s_maxGyr = g;
  if (s_n < CAPTURE_MAX_SAMPLES) s_buf[s_n++] = s;
}

CapResult finish(uint32_t dur) {
  s_active = false;
  CapResult r = {false, CAP_OK, s_n, dur, s_maxGyr};
  if (!imu::ready() && s_n == 0)      r.reason = CAP_IMU_NOT_READY;
  else if (dur < KEY_CAPTURE_MIN_MS)  r.reason = CAP_TOO_SHORT;
  else if (dur > KEY_CAPTURE_MAX_MS)  r.reason = CAP_TOO_LONG;
  else if (s_n < dur * IMU_RATE_HZ / 1000 * 6 / 10) r.reason = CAP_TOO_FEW;   // 少于应有采样的 60%
  else if (s_sat)                     r.reason = CAP_SATURATED;
  else if (s_gap)                     r.reason = CAP_FRAME_GAP;
  else if (s_checkBase) {
    // 起手静止：前 BASELINE_SAMPLES 个采样角速度都小于阈值
    uint16_t m = s_n < BASELINE_SAMPLES ? s_n : BASELINE_SAMPLES;
    for (uint16_t i = 0; i < m; i++) {
      const ImuSample &s = s_buf[i];
      if (sqrtf(s.gx * s.gx + s.gy * s.gy + s.gz * s.gz) > BASELINE_GYR_DPS) { r.reason = CAP_NO_BASELINE; break; }
    }
  }
  r.valid = (r.reason == CAP_OK);
  return r;
}

void abort() { s_active = false; s_n = 0; }
bool active() { return s_active; }
uint16_t count() { return s_n; }
const ImuSample *data() { return s_buf; }

const char *reasonName(CapReason r) {
  switch (r) {
    case CAP_OK: return "ok"; case CAP_TOO_SHORT: return "too_short"; case CAP_TOO_LONG: return "too_long";
    case CAP_NO_BASELINE: return "no_still"; case CAP_SATURATED: return "saturated"; case CAP_FRAME_GAP: return "frame_gap";
    case CAP_IMU_NOT_READY: return "imu_not_ready"; default: return "too_few";
  }
}

void dumpCsv(Stream &out, uint32_t id, const char *label) {
  // 格式：# CAP,id,label,n   然后每行 t_ms,ax,ay,az,gx,gy,gz（单位 g、°/s），最后 # END
  out.printf("# CAP,%lu,%s,%u\n", (unsigned long)id, label, s_n);
  uint32_t t0 = s_n ? s_buf[0].t_ms : 0;
  for (uint16_t i = 0; i < s_n; i++) {
    const ImuSample &s = s_buf[i];
    out.printf("%lu,%.4f,%.4f,%.4f,%.2f,%.2f,%.2f\n", (unsigned long)(s.t_ms - t0), s.ax, s.ay, s.az, s.gx, s.gy, s.gz);
  }
  out.println("# END");
}

}  // namespace capture
