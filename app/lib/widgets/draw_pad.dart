// 手势画板（A-08）：单笔画，松手即完成，可重画
import 'package:flutter/material.dart';

class DrawPad extends StatefulWidget {
  final void Function(List<Offset> stroke) onStroke;
  final List<Offset>? initial;
  const DrawPad({super.key, required this.onStroke, this.initial});

  @override
  State<DrawPad> createState() => DrawPadState();
}

class DrawPadState extends State<DrawPad> {
  List<Offset> _pts = [];

  @override
  void initState() {
    super.initState();
    if (widget.initial != null) _pts = List.of(widget.initial!);
  }

  void setStroke(List<Offset> s) => setState(() => _pts = List.of(s));
  void clear() => setState(() => _pts = []);

  @override
  Widget build(BuildContext context) => LayoutBuilder(builder: (ctx, bc) {
        return GestureDetector(
          onPanStart: (d) => setState(() => _pts = [d.localPosition]),
          onPanUpdate: (d) => setState(() => _pts.add(d.localPosition)),
          onPanEnd: (_) {
            if (_pts.length > 5) widget.onStroke(List.of(_pts));
          },
          child: Container(
            decoration: BoxDecoration(
              color: const Color(0xFFF8F0FF),
              borderRadius: BorderRadius.circular(20),
              border: Border.all(color: const Color(0xFFB197FC), width: 2),
            ),
            child: CustomPaint(
              painter: _PadPainter(_pts),
              child: _pts.isEmpty
                  ? const Center(child: Text('在这里用一笔画出手势\n（例如 Z 字、圆圈）', textAlign: TextAlign.center, style: TextStyle(color: Color(0xFF9775FA), fontSize: 16)))
                  : const SizedBox.expand(),
            ),
          ),
        );
      });
}

class _PadPainter extends CustomPainter {
  final List<Offset> pts;
  _PadPainter(this.pts);

  @override
  void paint(Canvas canvas, Size size) {
    if (pts.length < 2) return;
    final p = Paint()
      ..color = const Color(0xFF7048E8)
      ..strokeWidth = 6
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;
    final path = Path()..moveTo(pts.first.dx, pts.first.dy);
    for (final q in pts.skip(1)) {
      path.lineTo(q.dx, q.dy);
    }
    canvas.drawPath(path, p);
    canvas.drawCircle(pts.first, 8, Paint()..color = const Color(0xFF2F9E44));
  }

  @override
  bool shouldRepaint(covariant _PadPainter o) => true;
}

/// 把预设形状（以原点为中心的坐标）放进画板中央显示
List<Offset> fitToPad(List<Offset> shape, Size pad) {
  final c = Offset(pad.width / 2, pad.height / 2);
  final s = (pad.shortestSide / 2 - 30) / 100;
  return [for (final o in shape) c + o * s];
}
