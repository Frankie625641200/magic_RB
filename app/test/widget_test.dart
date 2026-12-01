// 模板算法单元测试：与固件 gesture.cpp 的约定一致（MW-FW-002 §7、MW-PRD-003 §3.4a）
import 'dart:math' as math;

import 'package:flutter_test/flutter_test.dart';
import 'package:magic_rb_app/gesture/template.dart';

List<Offset> circle({required bool cw, double start = 0, double r = 100}) => [
      for (var k = 0; k <= 120; k++)
        Offset(math.cos(start + (cw ? 1 : -1) * 2 * math.pi * k / 120) * r, math.sin(start + (cw ? 1 : -1) * 2 * math.pi * k / 120) * r),
    ];

void main() {
  test('归一化：32 点、居中、最大边 = 2、圈判为闭合', () {
    final t = normalizeStroke(circle(cw: true))!;
    expect(t.x.length, kTplPoints);
    expect(t.closed, isTrue);
    final w = t.x.reduce(math.max) - t.x.reduce(math.min);
    expect(w, closeTo(2.0, 0.05));
  });

  test('编码 / 解码往返（int8 ×100，128 个十六进制字符）', () {
    final t = normalizeStroke(presetShapes()['Z 字']!)!;
    final hex = encodeTemplateHex(t);
    expect(hex.length, 128);
    final d = decodeTemplateHex(hex)!;
    for (var k = 0; k < kTplPoints; k++) {
      expect(d.x[k], closeTo(t.x[k], 0.006));
      expect(d.y[k], closeTo(t.y[k], 0.006));
    }
  });

  test('屏幕 y 向下 → 模板 y 向上：画板上方的点 y 为正', () {
    final t = normalizeStroke([const Offset(0, 100), const Offset(0, -100)])!;   // 从下往上画
    expect(t.y.first, lessThan(0));
    expect(t.y.last, greaterThan(0));
  });

  test('T-06 起笔点无关：同一个顺时针圈换起笔点，距离接近 0', () {
    final a = normalizeStroke(circle(cw: true))!;
    final b = normalizeStroke(circle(cw: true, start: 2.0))!;
    expect(distance(a, b), lessThan(0.08));
  });

  test('T-07 方向区分：顺时针与逆时针距离远大于"太像"阈值', () {
    final a = normalizeStroke(circle(cw: true))!;
    final b = normalizeStroke(circle(cw: false))!;
    expect(distance(a, b), greaterThan(kTooSimilar));
  });

  test('A-10 不同形状不算太像：Z 与圈', () {
    final z = normalizeStroke(presetShapes()['Z 字']!)!;
    final c = normalizeStroke(circle(cw: true))!;
    expect(distance(z, c), greaterThan(kTooSimilar));
  });
}
