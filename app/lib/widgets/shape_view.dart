// 手势形状显示：模板（粗灰线）+ 用户实际比划的轨迹（彩色细线），带起笔点和方向箭头
import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../gesture/template.dart';

class ShapeView extends StatelessWidget {
  final Traj? template;
  final Traj? actual;
  final double size;
  final Color color;
  const ShapeView({super.key, this.template, this.actual, this.size = 120, this.color = const Color(0xFF7048E8)});

  @override
  Widget build(BuildContext context) => SizedBox(
        width: size,
        height: size,
        child: CustomPaint(painter: _ShapePainter(template, actual, color)),
      );
}

class _ShapePainter extends CustomPainter {
  final Traj? tpl, act;
  final Color color;
  _ShapePainter(this.tpl, this.act, this.color);

  @override
  void paint(Canvas canvas, Size size) {
    final scale = size.width * 0.40;
    final c = Offset(size.width / 2, size.height / 2);
    void draw(Traj t, Paint p, {bool arrows = false}) {
      final pts = [for (final o in t.toOffsets()) c + o * scale];
      final path = Path()..moveTo(pts.first.dx, pts.first.dy);
      for (final q in pts.skip(1)) {
        path.lineTo(q.dx, q.dy);
      }
      canvas.drawPath(path, p);
      canvas.drawCircle(pts.first, p.strokeWidth * 1.4, Paint()..color = const Color(0xFF2F9E44));   // 起笔点（绿）
      if (arrows) {
        for (final i in [pts.length ~/ 3, 2 * pts.length ~/ 3, pts.length - 1]) {
          final a = pts[i - 1], b = pts[i];
          final ang = math.atan2(b.dy - a.dy, b.dx - a.dx);
          final ap = Path()
            ..moveTo(b.dx, b.dy)
            ..lineTo(b.dx - 9 * math.cos(ang - 0.5), b.dy - 9 * math.sin(ang - 0.5))
            ..moveTo(b.dx, b.dy)
            ..lineTo(b.dx - 9 * math.cos(ang + 0.5), b.dy - 9 * math.sin(ang + 0.5));
          canvas.drawPath(ap, p);
        }
      }
    }

    if (tpl != null) {
      draw(tpl!, Paint()
        ..color = act == null ? color : const Color(0xFFCED4DA)
        ..strokeWidth = act == null ? 4 : 7
        ..style = PaintingStyle.stroke
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round, arrows: act == null);
    }
    if (act != null) {
      draw(act!, Paint()
        ..color = color
        ..strokeWidth = 3
        ..style = PaintingStyle.stroke
        ..strokeCap = StrokeCap.round, arrows: true);
    }
  }

  @override
  bool shouldRepaint(covariant _ShapePainter o) => o.tpl != tpl || o.act != act;
}
