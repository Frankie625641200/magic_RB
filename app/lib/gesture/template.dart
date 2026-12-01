// 手势模板算法 —— 与固件 gesture.cpp / tools/gesture_lab.py 逐步对应（MW-FW-002 §7）
// 改动这里的参数必须同步改固件 config.h
import 'dart:math' as math;
import 'dart:ui' show Offset;

const int kTplPoints = 32;       // TPL_POINTS
const int kDtwBand = 6;          // DTW_BAND
const double kClosedRatio = 0.30; // CLOSED_RATIO：首尾距离 < 0.3 × 尺寸(2) → 闭合
const double kTooSimilar = 0.25;  // A-10：与已有手势距离小于此值提示"太像了"

class Traj {
  final List<double> x, y;
  final bool closed;
  const Traj(this.x, this.y, this.closed);

  /// 归一化坐标 → 屏幕偏移（y 向上翻成向下）
  List<Offset> toOffsets() => [for (var i = 0; i < x.length; i++) Offset(x[i], -y[i])];
}

/// 画板笔迹（屏幕坐标，y 向下）→ 归一化轨迹（y 向上）。点太少或没有大小时返回 null
Traj? normalizeStroke(List<Offset> stroke) {
  if (stroke.length < 2) return null;
  final px = [for (final p in stroke) p.dx];
  final py = [for (final p in stroke) -p.dy];            // 1. y 取反，与固件一致（y 向上）
  final r = _resample(px, py);                           // 2. 弧长等距重采样 32 点
  if (r == null) return null;
  return _normalize(r.$1, r.$2);                         // 3–4. 居中 + 等比缩放
}

(List<double>, List<double>)? _resample(List<double> px, List<double> py) {
  final n = px.length;
  final cum = List<double>.filled(n, 0);
  for (var i = 1; i < n; i++) {
    cum[i] = cum[i - 1] + _hyp(px[i] - px[i - 1], py[i] - py[i - 1]);
  }
  final len = cum[n - 1];
  if (len < 1e-6) return null;
  final tx = List<double>.filled(kTplPoints, 0), ty = List<double>.filled(kTplPoints, 0);
  var j = 0;
  for (var k = 0; k < kTplPoints; k++) {
    final target = len * k / (kTplPoints - 1);
    while (j < n - 2 && cum[j + 1] < target) {
      j++;
    }
    final seg = cum[j + 1] - cum[j];
    final u = seg > 1e-6 ? (target - cum[j]) / seg : 0.0;
    tx[k] = px[j] + (px[j + 1] - px[j]) * u;
    ty[k] = py[j] + (py[j + 1] - py[j]) * u;
  }
  return (tx, ty);
}

Traj? _normalize(List<double> x, List<double> y) {
  final cx = x.reduce((a, b) => a + b) / x.length, cy = y.reduce((a, b) => a + b) / y.length;
  var x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
  final nx = <double>[], ny = <double>[];
  for (var k = 0; k < x.length; k++) {
    final a = x[k] - cx, b = y[k] - cy;
    nx.add(a);
    ny.add(b);
    x0 = math.min(x0, a); x1 = math.max(x1, a); y0 = math.min(y0, b); y1 = math.max(y1, b);
  }
  final s = math.max(x1 - x0, y1 - y0) / 2;
  if (s < 1e-4) return null;
  for (var k = 0; k < nx.length; k++) {
    nx[k] /= s;
    ny[k] /= s;
  }
  final closed = _hyp(nx.first - nx.last, ny.first - ny.last) < kClosedRatio * 2;
  return Traj(nx, ny, closed);
}

/// 5–6. ×100 → int8 → 128 个十六进制字符（x0 y0 x1 y1 …）
String encodeTemplateHex(Traj t) {
  final sb = StringBuffer();
  for (var k = 0; k < kTplPoints; k++) {
    for (final v in [t.x[k], t.y[k]]) {
      final q = (v * 100).round().clamp(-127, 127);
      sb.write((q & 0xFF).toRadixString(16).padLeft(2, '0'));
    }
  }
  return sb.toString();
}

/// 128 个十六进制字符 → 轨迹（用于保存 / 显示）
Traj? decodeTemplateHex(String hex) {
  if (hex.length != kTplPoints * 4) return null;
  final x = <double>[], y = <double>[];
  for (var i = 0; i < kTplPoints * 2; i++) {
    var b = int.parse(hex.substring(i * 2, i * 2 + 2), radix: 16);
    if (b > 127) b -= 256;
    (i.isEven ? x : y).add(b / 100.0);
  }
  return Traj(x, y, _hyp(x.first - x.last, y.first - y.last) < kClosedRatio * 2);
}

/// DATA 类型 2 轨迹包 → 轨迹：[2][序号][闭合][32 × (i8 x, i8 y)]
Traj? decodeTrajPacket(List<int> p) {
  if (p.length < 3 + kTplPoints * 2 || p[0] != 2) return null;
  final x = <double>[], y = <double>[];
  for (var k = 0; k < kTplPoints; k++) {
    var a = p[3 + 2 * k], b = p[4 + 2 * k];
    if (a > 127) a -= 256;
    if (b > 127) b -= 256;
    x.add(a / 100.0);
    y.add(b / 100.0);
  }
  return Traj(x, y, p[2] != 0);
}

/// DTW 平均点距离（与固件 dist2 一致：闭合形状起笔点无关，不翻转方向）
double distance(Traj a, Traj b) {
  if (!(a.closed && b.closed)) return _dtw(a, b, 0);
  var be = double.infinity, k0 = 0;
  for (var k = 0; k < kTplPoints; k++) {
    var e = 0.0;
    for (var i = 0; i < kTplPoints; i++) {
      final j = (i + k) % kTplPoints;
      e += _hyp(a.x[i] - b.x[j], a.y[i] - b.y[j]);
    }
    if (e < be) { be = e; k0 = k; }
  }
  var best = double.infinity;
  for (var o = -1; o <= 1; o++) {
    best = math.min(best, _dtw(a, b, (k0 + o + kTplPoints) % kTplPoints));
  }
  return best;
}

double _dtw(Traj a, Traj b, int shift) {
  const n = kTplPoints, w = kDtwBand;
  final d = List.generate(n, (_) => List<double>.filled(n, double.infinity));
  for (var i = 0; i < n; i++) {
    final j0 = math.max(0, i - w), j1 = math.min(n - 1, i + w);
    for (var j = j0; j <= j1; j++) {
      final jb = (j + shift) % n;
      final c = _hyp(a.x[i] - b.x[jb], a.y[i] - b.y[jb]);
      double best;
      if (i == 0 && j == 0) {
        best = 0;
      } else {
        best = double.infinity;
        if (i > 0) best = math.min(best, d[i - 1][j]);
        if (j > 0) best = math.min(best, d[i][j - 1]);
        if (i > 0 && j > 0) best = math.min(best, d[i - 1][j - 1]);
      }
      d[i][j] = c + best;
    }
  }
  return d[n - 1][n - 1] / n;
}

double _hyp(double a, double b) => math.sqrt(a * a + b * b);

/// 预设形状（A-12）：按"画"的顺序给出屏幕坐标笔迹（y 向下）
Map<String, List<Offset>> presetShapes() {
  List<Offset> poly(List<List<double>> pts, {int per = 30}) {
    final out = <Offset>[];
    for (var i = 0; i < pts.length - 1; i++) {
      for (var k = 0; k < per; k++) {
        final u = k / per;
        out.add(Offset(pts[i][0] + (pts[i + 1][0] - pts[i][0]) * u, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * u));
      }
    }
    out.add(Offset(pts.last[0], pts.last[1]));
    return out;
  }

  List<Offset> circle(bool cw) => [
        for (var k = 0; k <= 120; k++)
          Offset(math.cos(-math.pi / 2 + (cw ? 1 : -1) * 2 * math.pi * k / 120) * 100,
              math.sin(-math.pi / 2 + (cw ? 1 : -1) * 2 * math.pi * k / 120) * 100),
      ];
  return {
    'Z 字': poly([[-90, -80], [90, -80], [-90, 80], [90, 80]]),
    '顺时针圈': circle(true),
    '逆时针圈': circle(false),
    '对勾': poly([[-90, 0], [-30, 70], [90, -80]]),
    '三角形': poly([[0, -90], [85, 70], [-85, 70], [0, -90]]),
    '左右挥': poly([[-100, 0], [100, 0]]),
    '上下挥': poly([[0, -100], [0, 100]]),
  };
}
