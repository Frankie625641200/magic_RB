#include "gesture.h"
#include "config.h"
#include <esp_heap_caps.h>

static GestureRec s_lib[MAX_GESTURES];
static bool s_have[MAX_GESTURES];

// 学习会话
static struct {
  bool active, trained, hasTpl;
  GestureRec rec;
  Traj tpl;
  Traj demos[DEMO_MAX];
  uint8_t n;
} S;

// ---------------- 轨迹 ----------------
static inline float axisOf(const ImuSample &s, int a, bool gyro) {
  if (gyro) return a == 0 ? s.gx : a == 1 ? s.gy : s.gz;
  return a == 0 ? s.ax : a == 1 ? s.ay : s.az;
}

static void resample(const float *px, const float *py, int n, Traj &t, float &len) {
  // 按弧长等距重采样到 TPL_POINTS 点（速度快慢自然被消掉，T-02）
  static float cum[CAPTURE_MAX_SAMPLES];
  cum[0] = 0;
  for (int i = 1; i < n; i++) cum[i] = cum[i - 1] + hypotf(px[i] - px[i - 1], py[i] - py[i - 1]);
  len = cum[n - 1];
  int j = 0;
  for (int k = 0; k < TPL_POINTS; k++) {
    float target = len * k / (TPL_POINTS - 1);
    while (j < n - 2 && cum[j + 1] < target) j++;
    float seg = cum[j + 1] - cum[j];
    float u = seg > 1e-6f ? (target - cum[j]) / seg : 0;
    t.x[k] = px[j] + (px[j + 1] - px[j]) * u;
    t.y[k] = py[j] + (py[j + 1] - py[j]) * u;
  }
}

static bool normalize(Traj &t) {
  // 平移到中心、等比缩放到最大边 = 2（坐标约 −1…1），保留方向（T-01）
  float cx = 0, cy = 0, x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
  for (int k = 0; k < TPL_POINTS; k++) { cx += t.x[k]; cy += t.y[k]; }
  cx /= TPL_POINTS; cy /= TPL_POINTS;
  for (int k = 0; k < TPL_POINTS; k++) {
    t.x[k] -= cx; t.y[k] -= cy;
    x0 = min(x0, t.x[k]); x1 = max(x1, t.x[k]); y0 = min(y0, t.y[k]); y1 = max(y1, t.y[k]);
  }
  float s = max(x1 - x0, y1 - y0) / 2;
  if (s < 1e-4f) return false;
  for (int k = 0; k < TPL_POINTS; k++) { t.x[k] /= s; t.y[k] /= s; }
  t.closed = hypotf(t.x[0] - t.x[TPL_POINTS - 1], t.y[0] - t.y[TPL_POINTS - 1]) < CLOSED_RATIO * 2;
  return true;
}

static void rotate(const Traj &a, float deg, Traj &o) {
  float c = cosf(deg * DEG_TO_RAD), s = sinf(deg * DEG_TO_RAD);
  for (int k = 0; k < TPL_POINTS; k++) { o.x[k] = a.x[k] * c - a.y[k] * s; o.y[k] = a.x[k] * s + a.y[k] * c; }
  o.closed = a.closed; o.path_deg = a.path_deg;
}

static void scaleAxis(const Traj &a, float sx, float sy, Traj &o) {
  for (int k = 0; k < TPL_POINTS; k++) { o.x[k] = a.x[k] * sx; o.y[k] = a.y[k] * sy; }
  o.path_deg = a.path_deg;
  bool c = a.closed;
  normalize(o);                                // 重新居中、缩放
  o.closed = c;
}

static void trimEnd(const Traj &a, float frac, Traj &o) {
  // 只保留前 (1-frac) 的弧长，再重采样回 TPL_POINTS 点
  float px[TPL_POINTS], py[TPL_POINTS];
  int m = (int)lroundf((TPL_POINTS - 1) * (1 - frac)) + 1;
  for (int k = 0; k < m; k++) { px[k] = a.x[k]; py[k] = a.y[k]; }
  float len;
  resample(px, py, m, o, len);
  o.path_deg = a.path_deg;
  bool c = a.closed;
  normalize(o);
  o.closed = c;
}

static void fromInt8(const int8_t *p, Traj &t) {
  for (int k = 0; k < TPL_POINTS; k++) { t.x[k] = p[2 * k] / 100.0f; t.y[k] = p[2 * k + 1] / 100.0f; }
  t.closed = hypotf(t.x[0] - t.x[TPL_POINTS - 1], t.y[0] - t.y[TPL_POINTS - 1]) < CLOSED_RATIO * 2;
  t.path_deg = 0;
}

// ---------------- DTW ----------------
// bound：已知的最好结果（平均距离）。某一行全部超过 bound×N 时提前放弃（返回值 > bound，结果不影响取最小）
static float dtw(const Traj &a, const Traj &b, int shift, float bound = 1e9f) {
  static float D[TPL_POINTS][TPL_POINTS];
  const int N = TPL_POINTS, W = DTW_BAND;
  const float lim = bound * N;
  for (int i = 0; i < N; i++) {
    int j0 = max(0, i - W), j1 = min(N - 1, i + W);
    float rowMin = 1e9f;
    for (int j = j0; j <= j1; j++) {
      int jb = (j + shift) % N;
      float c = hypotf(a.x[i] - b.x[jb], a.y[i] - b.y[jb]);
      float best;
      if (i == 0 && j == 0) best = 0;
      else {
        best = 1e9f;
        if (i > 0 && j <= i - 1 + W) best = min(best, D[i - 1][j]);            // 上方（在上一行带内）
        if (j > j0) best = min(best, D[i][j - 1]);                              // 左方
        if (i > 0 && j > 0 && j - 1 >= max(0, i - 1 - W)) best = min(best, D[i - 1][j - 1]);   // 对角
      }
      D[i][j] = c + best;
      if (D[i][j] < rowMin) rowMin = D[i][j];
    }
    if (rowMin > lim) return 1e9f;
  }
  return D[N - 1][N - 1] / N;
}

static float dist2(const Traj &a, const Traj &b, float bound = 1e9f) {
  if (!(a.closed && b.closed)) return dtw(a, b, 0, bound);
  // 闭合形状（T-06）：逐点欧氏距离扫全部起点，取最佳起点 ±SHIFT_FINE 做 DTW
  float be = 1e9f; int k0 = 0;
  for (int k = 0; k < TPL_POINTS; k++) {
    float e = 0;
    for (int i = 0; i < TPL_POINTS; i++) { int j = (i + k) % TPL_POINTS; e += hypotf(a.x[i] - b.x[j], a.y[i] - b.y[j]); }
    if (e < be) { be = e; k0 = k; }
  }
  float best = bound;
  for (int o = -SHIFT_FINE; o <= SHIFT_FINE; o++) {
    float d = dtw(a, b, (k0 + o + TPL_POINTS) % TPL_POINTS, best);
    if (d < best) best = d;
  }
  return best;
}

static float distToRec(const Traj &q0, const GestureRec &g) {
  // 闭合属性以手势为准：圈画得没闭合也照样做起笔点对齐（T-04 + T-06）
  Traj q = q0; q.closed = g.closed;
  float best = 1e9f;
  Traj t;
  for (uint8_t i = 0; i < g.ntpl; i++) {
    fromInt8(&g.tpl[i][0][0], t);
    t.closed = g.closed;
    float d = dist2(q, t, best);                 // 以当前最好结果为界，提前放弃
    if (d < best) best = d;
  }
  return best;
}

namespace gesture {

void begin() { reload(); }

void reload() {
  for (uint8_t i = 0; i < MAX_GESTURES; i++) s_have[i] = store::gLoad(i, s_lib[i]);
  Serial.printf("[gesture] library %u gestures\n", count());
}

bool trajectory(const ImuSample *s, uint16_t n, Traj &t) {
  if (n < 8) return false;
  // 起手重力方向（体坐标 right / up 平面内）→ 去横滚（T-03）
  float gr = 0, gu = 0;
  int m = min<int>(GRAVITY_SAMPLES, n);
  for (int i = 0; i < m; i++) { gr += AXIS_RIGHT_SIGN * axisOf(s[i], AXIS_RIGHT, false); gu += AXIS_UP_SIGN * axisOf(s[i], AXIS_UP, false); }
  float gn = hypotf(gr, gu);
  float ur = 0, uu = 1;                       // 屏幕"上"在体坐标中的方向
  if (gn > 0.3f) { ur = gr / gn; uu = gu / gn; }
  float rr = uu, ru = -ur;                    // 屏幕"右"
  static float px[CAPTURE_MAX_SAMPLES], py[CAPTURE_MAX_SAMPLES];
  px[0] = py[0] = 0;
  for (uint16_t i = 1; i < n; i++) {
    float dt = (s[i].t_ms - s[i - 1].t_ms) / 1000.0f;
    if (dt <= 0 || dt > 0.05f) dt = 1.0f / IMU_RATE_HZ;
    float wr = AXIS_RIGHT_SIGN * axisOf(s[i], AXIS_RIGHT, true);
    float wu = AXIS_UP_SIGN * axisOf(s[i], AXIS_UP, true);
    float w_su = wr * ur + wu * uu;           // 绕屏幕"上"轴 → 笔尖左右移动
    float w_sr = wr * rr + wu * ru;           // 绕屏幕"右"轴 → 笔尖上下移动
    px[i] = px[i - 1] - w_su * dt;            // 向右为正
    py[i] = py[i - 1] + w_sr * dt;            // 向上为正
  }
  float len;
  resample(px, py, n, t, len);
  t.path_deg = len;
  if (len < MIN_PATH_DEG) return false;
  return normalize(t);
}

float distance(const Traj &a, const Traj &b) { return dist2(a, b); }

bool sessionBegin(uint8_t id, const char *name, uint8_t ir_id, const int8_t *tpl) {
  if (id >= MAX_GESTURES) return false;
  memset(&S, 0, sizeof(S));
  S.active = true;
  S.rec.id = id; S.rec.ir_id = ir_id;
  strncpy(S.rec.name, name ? name : "", G_NAME_MAX - 1);
  if (tpl) { fromInt8(tpl, S.tpl); S.hasTpl = true; }
  return true;
}

bool sessionSetTemplate(const int8_t *tpl) {
  if (!S.active || !tpl) return false;
  fromInt8(tpl, S.tpl); S.hasTpl = true; S.trained = false;
  return true;
}

bool sessionActive() { return S.active; }
uint8_t sessionId() { return S.rec.id; }
bool sessionTrained() { return S.active && S.trained; }

DemoReason addDemo(const Traj &t, float &dTpl, uint8_t &count) {
  count = S.n; dTpl = 0;
  if (!S.active) return DEMO_NO_SESSION;
  if (S.n >= DEMO_MAX) return DEMO_FULL;
  if (S.hasTpl) {
    // 只拦明显画错的：与模板差异大，且反向更像 → 方向反了；否则 → 不像（F-32）
    Traj tp = S.tpl;
    Traj tq = t; tq.closed = tp.closed;                 // 以模板的闭合属性为准
    dTpl = dist2(tq, tp);
    if (dTpl > SHAPE_TOL) {
      Traj rv;
      for (int k = 0; k < TPL_POINTS; k++) { rv.x[k] = tp.x[TPL_POINTS - 1 - k]; rv.y[k] = tp.y[TPL_POINTS - 1 - k]; }
      rv.closed = tp.closed;
      return dist2(tq, rv) < dTpl * 0.7f ? DEMO_REVERSED : DEMO_NOT_LIKE;
    }
  }
  S.demos[S.n++] = t;
  S.trained = false;
  count = S.n;
  return DEMO_OK;
}

bool undoDemo(uint8_t &count) {
  if (!S.active || S.n == 0) { count = S.n; return false; }
  S.n--; S.trained = false; count = S.n;
  return true;
}

TrainResult train() {
  TrainResult r = {};
  r.n = S.n;
  if (!S.active) { r.err = "no_session"; return r; }
  if (S.n < DEMO_MIN) { r.err = "too_few_demos"; return r; }
  // 闭合：以模板为准，没有模板按多数示范
  uint8_t nc = 0;
  for (uint8_t i = 0; i < S.n; i++) nc += S.demos[i].closed;
  bool closed = S.hasTpl ? S.tpl.closed : (nc * 2 > S.n);
  for (uint8_t i = 0; i < S.n; i++) S.demos[i].closed = closed;
  // 留一距离 → 阈值（F-34）
  float maxLoo = 0;
  for (uint8_t i = 0; i < S.n; i++) {
    float b = 1e9f;
    for (uint8_t j = 0; j < S.n; j++) if (j != i) b = min(b, dist2(S.demos[i], S.demos[j]));
    maxLoo = max(maxLoo, b);
  }
  float thr = constrain(maxLoo * THR_SCALE, THR_MIN, THR_MAX);
  // 模板：原始示范 → 旋转 ±12° → 压扁（椭圆）→ 截尾（不闭合，仅闭合形状）→ 画图模板（FR2-031、T-03、T-04）
  GestureRec &g = S.rec;
  g.closed = closed; g.thr = thr; g.ntpl = 0; g.hits = 0;
  uint8_t room = MAX_TEMPLATES - (S.hasTpl ? 1 : 0);
  Traj a;
  for (uint8_t i = 0; i < S.n && g.ntpl < room; i++) trajToInt8(S.demos[i], &g.tpl[g.ntpl++][0][0]);
  for (uint8_t i = 0; i < S.n && g.ntpl < room; i++) {
    rotate(S.demos[i], AUG_ROT_DEG, a); trajToInt8(a, &g.tpl[g.ntpl++][0][0]);
    if (g.ntpl < room) { rotate(S.demos[i], -AUG_ROT_DEG, a); trajToInt8(a, &g.tpl[g.ntpl++][0][0]); }
  }
  for (uint8_t i = 0; i < S.n && i < AUG_ASPECT_DEMOS && g.ntpl < room; i++) {
    scaleAxis(S.demos[i], AUG_ASPECT, 1, a); trajToInt8(a, &g.tpl[g.ntpl++][0][0]);
    if (g.ntpl < room) { scaleAxis(S.demos[i], 1, AUG_ASPECT, a); trajToInt8(a, &g.tpl[g.ntpl++][0][0]); }
  }
  if (closed)
    for (uint8_t i = 0; i < S.n && i < AUG_TRIM_DEMOS && g.ntpl < room; i++) { trimEnd(S.demos[i], AUG_TRIM, a); trajToInt8(a, &g.tpl[g.ntpl++][0][0]); }
  if (S.hasTpl) trajToInt8(S.tpl, &g.tpl[g.ntpl++][0][0]);
  // 冲突检查（F-35）：新手势示范与已有手势距离小于双方阈值较大者
  for (uint8_t h = 0; h < MAX_GESTURES; h++) {
    if (!s_have[h] || h == g.id) continue;
    float cross = 1e9f;
    for (uint8_t i = 0; i < S.n; i++) cross = min(cross, distToRec(S.demos[i], s_lib[h]));
    if (cross < max(thr, s_lib[h].thr)) r.conflicts[r.nconf++] = h;
  }
  S.trained = true;
  r.ok = true; r.thr = thr;
  return r;
}

bool enable() {
  if (!S.active || !S.trained) return false;
  if (!store::gSave(S.rec)) return false;
  s_lib[S.rec.id] = S.rec; s_have[S.rec.id] = true;
  S.active = false;
  return true;
}

void sessionCancel() { S.active = false; S.trained = false; S.n = 0; }

RecoResult recognize(const Traj &q, bool includeSession) {
  uint32_t t0 = micros();
  RecoResult r = {-1, 1e9f, 0, RECO_EMPTY, 0};
  float d1 = 1e9f, d2 = 1e9f; int16_t g1 = -1;
  auto consider = [&](const GestureRec &g) {
    float d = distToRec(q, g);
    if (d < d1) { d2 = d1; d1 = d; g1 = g.id; r.thr = g.thr; }
    else if (d < d2) d2 = d;
  };
  for (uint8_t i = 0; i < MAX_GESTURES; i++) {
    if (!s_have[i]) continue;
    if (includeSession && S.active && S.trained && i == S.rec.id) continue;   // 会话版本优先
    consider(s_lib[i]);
  }
  if (includeSession && S.active && S.trained) consider(S.rec);
  r.us = micros() - t0;
  if (g1 < 0) return r;
  r.id = g1; r.dist = d1;
  if (d1 > r.thr) r.reason = RECO_TOO_FAR;                                     // 不认识（F-34）
  else if (d2 < 1e8f && d1 > RECO_MARGIN * d2) r.reason = RECO_AMBIGUOUS;      // 两个候选太接近（FR-072）
  else r.reason = RECO_OK;
  return r;
}

void countHit(uint8_t id) {
  if (id >= MAX_GESTURES || !s_have[id]) return;
  s_lib[id].hits++;
  store::gSave(s_lib[id]);
}

uint8_t count() { uint8_t n = 0; for (uint8_t i = 0; i < MAX_GESTURES; i++) n += s_have[i]; return n; }
const GestureRec *get(uint8_t id) { return (id < MAX_GESTURES && s_have[id]) ? &s_lib[id] : nullptr; }

bool remove(uint8_t id) {
  if (id >= MAX_GESTURES) return false;
  store::gDelete(id);
  s_have[id] = false;
  return true;
}

bool bind(uint8_t id, uint8_t ir_id) {
  if (!get(id)) return false;
  s_lib[id].ir_id = ir_id;
  return store::gSave(s_lib[id]);
}

bool rename(uint8_t id, const char *name) {
  if (!get(id)) return false;
  memset(s_lib[id].name, 0, G_NAME_MAX);
  strncpy(s_lib[id].name, name, G_NAME_MAX - 1);
  return store::gSave(s_lib[id]);
}

uint32_t benchmark() {
  // 临时库放在堆上，不影响 Flash 中的手势库
  GestureRec *tmp = (GestureRec *)heap_caps_malloc(sizeof(GestureRec) * MAX_GESTURES, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  if (!tmp) tmp = (GestureRec *)malloc(sizeof(GestureRec) * MAX_GESTURES);
  if (!tmp) return 0;
  for (uint8_t g = 0; g < MAX_GESTURES; g++) {
    GestureRec &r = tmp[g];
    memset(&r, 0, sizeof(r));
    r.id = g; r.closed = (g % 2 == 0); r.thr = 0.2f; r.ntpl = MAX_TEMPLATES;
    for (uint8_t t = 0; t < MAX_TEMPLATES; t++)
      for (int k = 0; k < TPL_POINTS; k++) {
        float a = (k / (float)(TPL_POINTS - 1)) * 2 * PI * (r.closed ? 1 : 0.5f) + g * 0.3f + t * 0.05f;
        r.tpl[t][k][0] = (int8_t)(cosf(a * (1 + g % 3)) * 90);
        r.tpl[t][k][1] = (int8_t)(sinf(a) * 90);
      }
  }
  Traj q;
  for (int k = 0; k < TPL_POINTS; k++) { float a = k * 2 * PI / (TPL_POINTS - 1); q.x[k] = cosf(a) * 0.9f; q.y[k] = sinf(a * 2) * 0.9f; }
  q.closed = true;
  uint32_t t0 = micros();
  float d1 = 1e9f;
  for (uint8_t g = 0; g < MAX_GESTURES; g++) { float d = distToRec(q, tmp[g]); if (d < d1) d1 = d; }
  uint32_t us = micros() - t0;
  free(tmp);
  Serial.printf("[bench] %u gestures x %u templates (half closed): %lu us, best=%.3f\n", MAX_GESTURES, MAX_TEMPLATES, (unsigned long)us, d1);
  return us;
}

const char *demoReasonName(DemoReason r) {
  switch (r) { case DEMO_OK: return "ok"; case DEMO_TOO_SMALL: return "too_small"; case DEMO_NOT_LIKE: return "not_like";
    case DEMO_REVERSED: return "reversed"; case DEMO_NO_SESSION: return "no_session"; default: return "full"; }
}
const char *recoReasonName(RecoReason r) {
  switch (r) { case RECO_OK: return "ok"; case RECO_EMPTY: return "empty"; case RECO_TOO_FAR: return "unknown";
    case RECO_AMBIGUOUS: return "ambiguous"; default: return "too_small"; }
}

bool parseTemplateHex(const String &hex, int8_t *out) {
  if (hex.length() != TPL_POINTS * 4) return false;
  for (int i = 0; i < TPL_POINTS * 2; i++) {
    char b[3] = {hex[i * 2], hex[i * 2 + 1], 0};
    out[i] = (int8_t)strtol(b, nullptr, 16);
  }
  return true;
}

void trajToInt8(const Traj &t, int8_t *o) {
  for (int k = 0; k < TPL_POINTS; k++) {
    o[2 * k] = (int8_t)constrain(lroundf(t.x[k] * 100), -127, 127);
    o[2 * k + 1] = (int8_t)constrain(lroundf(t.y[k] * 100), -127, 127);
  }
}

}  // namespace gesture
