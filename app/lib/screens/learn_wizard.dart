// 学一个新手势（A-08 ~ A-22）：① 画形状 → ② 学遥控器 → ③ 示范 5 次 → ④ 验证 → 启用
import 'dart:async';

import 'package:flutter/material.dart';

import '../ble/wand_client.dart';
import '../data/app_store.dart';
import '../data/texts.dart';
import '../gesture/template.dart';
import '../widgets/draw_pad.dart';
import '../widgets/shape_view.dart';

class LearnWizard extends StatefulWidget {
  /// 补录 / 重学已有手势时传入
  final GestureItem? existing;
  const LearnWizard({super.key, this.existing});
  @override
  State<LearnWizard> createState() => _LearnWizardState();
}

class _LearnWizardState extends State<LearnWizard> {
  final c = WandClient.I;
  final s = AppStore.I;
  int step = 0;

  // ① 画形状
  final padKey = GlobalKey<DrawPadState>();
  final nameCtl = TextEditingController();
  Traj? tpl;
  String? drawMsg;

  // ② 遥控器
  int ir = -1;                 // 选中的遥控码（-1 = 先不绑定）
  String irState = 'idle';     // idle / waiting / learned / tested / failed
  String? irMsg;
  int irCountdown = 0;
  Timer? irTimer;

  // ③ 示范 / ④ 验证
  late int gid;
  bool sessionStarted = false;
  int demoCount = 0;
  String? demoMsg;
  bool? demoOk;
  Traj? lastActual;
  bool training = false;
  List<int> conflicts = [];
  int validOk = 0;
  String? validMsg;
  bool? validLastOk;
  StreamSubscription? evSub, trajSub;

  @override
  void initState() {
    super.initState();
    final g = widget.existing;
    gid = g?.gid ?? (s.freeGid() ?? -1);
    if (g != null) {
      nameCtl.text = g.name;
      tpl = g.traj;
      ir = g.ir;
    }
    evSub = c.events.listen(_onEvent);
    trajSub = c.trajectories.listen((t) => setState(() => lastActual = t));
  }

  @override
  void dispose() {
    evSub?.cancel();
    trajSub?.cancel();
    irTimer?.cancel();
    if (sessionStarted && step < 4 && c.isReady) c.send({'op': 'gesture_cancel'});   // 中途退出：魔法棒不留半截手势
    if (irState == 'waiting' && c.isReady) c.send({'op': 'ir_cancel'});
    super.dispose();
  }

  void _onEvent(Map<String, dynamic> e) {
    if (!mounted) return;
    switch (e['ev']) {
      case 'ir_learn':
        irTimer?.cancel();
        setState(() {
          if (e['ok'] == 1) { irState = 'learned'; irMsg = '学到了！（${e['n']} 段信号）现在试发一次，看家电有没有反应'; }
          else { irState = 'failed'; irMsg = irLearnText(e['reason']); }
        });
        break;
      case 'demo':
        setState(() {
          demoOk = e['ok'] == 1;
          demoCount = e['count'] ?? demoCount;
          demoMsg = demoOk! ? '第 $demoCount 次 ✓ ${reasonText('ok')}' : reasonText(e['reason']);
        });
        break;
      case 'capture':
        if (e['valid'] == 0 && (step == 2 || step == 3)) setState(() { demoOk = false; demoMsg = reasonText(e['reason']); validLastOk = false; validMsg = reasonText(e['reason']); });
        break;
      case 'demo_undone':
        setState(() { demoCount = e['count'] ?? demoCount; demoMsg = '已撤销，当前 $demoCount 次'; demoOk = null; lastActual = null; });
        break;
      case 'train':
        setState(() {
          training = false;
          if (e['ok'] == 1) {
            conflicts = List<int>.from(e['conflicts'] ?? []);
            step = 3;
            validOk = 0;
            validMsg = null;
            lastActual = null;
          } else {
            demoMsg = reasonText(e['err']);
            demoOk = false;
          }
        });
        break;
      case 'validate':
        setState(() {
          final ok = e['ok'] == 1;
          validLastOk = ok;
          if (ok) {
            validOk++;
            validMsg = '认对了 ✓（$validOk / 2）';
          } else {
            validOk = 0;
            final m = e['match'] as int? ?? -1;
            validMsg = m >= 0 && m != gid ? '认成了"${s.gestures[m]?.name ?? '手势 $m'}"，可以补录几次再试' : '${reasonText(e['reason'])}，可以补录几次再试';
          }
        });
        break;
      case '_disconnected':
        setState(() => demoMsg = validMsg = '魔法棒断开了，本次学习已取消');
        break;
    }
  }

  // ---------------- ① 画形状 ----------------
  void _onStroke(List<Offset> stroke) {
    final t = normalizeStroke(stroke);
    if (t == null) { setState(() => drawMsg = '画得太小了，再画大一点'); return; }
    final sim = s.mostSimilar(t);
    setState(() {
      if (sim != null && sim.$1.gid != gid && sim.$2 < kTooSimilar) {
        tpl = null;
        drawMsg = '和"${sim.$1.name}"太像了，换一个形状吧';     // A-10
      } else {
        tpl = t;
        drawMsg = t.closed ? '✓ 闭合形状：从哪里起笔都可以，但方向要和画的一样' : '✓ 比划时按画的方向（绿点是起笔）';
      }
    });
  }

  String? _nameError() {
    final n = nameCtl.text.trim();
    if (n.isEmpty) return '给手势起个名字';
    if (n.runes.length > 20) return '名字最多 20 个字';
    if (n.contains('"') || n.contains('\\')) return '名字不能包含引号';
    if (s.gestures.values.any((g) => g.name == n && g.gid != gid)) return '已经有叫"$n"的手势了';
    return null;
  }

  Widget _stepDraw() => Column(children: [
        TextField(controller: nameCtl, decoration: InputDecoration(labelText: '手势名称（如：开电视）', errorText: nameCtl.text.isEmpty ? null : _nameError()), onChanged: (_) => setState(() {})),
        const SizedBox(height: 12),
        Wrap(spacing: 8, runSpacing: 4, children: [
          for (final e in presetShapes().entries)
            ActionChip(label: Text(e.key), onPressed: () {
              final box = padKey.currentContext?.findRenderObject() as RenderBox?;
              final pts = fitToPad(e.value, box?.size ?? const Size(300, 300));
              padKey.currentState?.setStroke(pts);
              _onStroke(pts);
              if (nameCtl.text.isEmpty) nameCtl.text = e.key;
            }),
        ]),
        const SizedBox(height: 8),
        AspectRatio(aspectRatio: 1, child: DrawPad(key: padKey, onStroke: _onStroke)),
        if (drawMsg != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(drawMsg!, style: TextStyle(color: tpl == null ? Colors.red : Colors.green.shade700))),
        TextButton.icon(onPressed: () { padKey.currentState?.clear(); setState(() { tpl = null; drawMsg = null; }); }, icon: const Icon(Icons.refresh), label: const Text('重画')),
        const Text('提示：魔法棒上比划时主要转动手腕；顺时针和逆时针是两个不同的手势。', style: TextStyle(color: Colors.grey)),
      ]);

  // ---------------- ② 遥控器 ----------------
  Future<void> _learnIr() async {
    setState(() { irState = 'waiting'; irMsg = null; irCountdown = 5; });
    irTimer?.cancel();
    irTimer = Timer.periodic(const Duration(seconds: 1), (t) { if (--irCountdown <= 0) t.cancel(); if (mounted) setState(() {}); });
    await c.send({'op': 'ir_learn', 'timeout': 5000});
  }

  Future<void> _testIr({int? id}) async {
    final r = await c.request({'op': 'ir_test', if (id != null) 'ir': id}, {'ir_sent'});
    if (!mounted) return;
    if (r == null || r['ev'] != 'ir_sent' || r['ok'] != 1) {
      setState(() => irMsg = '试发失败：${reasonText(r?['err'])}');
      return;
    }
    final yes = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('家电有反应吗？'),
        content: const Text('魔法棒刚刚对着家电发了一次刚学到的遥控信号。'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('没反应')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('有反应')),
        ],
      ),
    );
    if (yes == true && id == null) await _saveIr();
    if (yes == false) setState(() => irMsg = '可以把原遥控器再靠近一点重新学，或换个按键试试');
  }

  Future<void> _saveIr() async {
    final free = s.freeIr();
    if (free == null) { setState(() => irMsg = '遥控码已满（32 个），请先在设置里删除不用的'); return; }
    final nameCtl2 = TextEditingController(text: nameCtl.text.trim());
    if (!mounted) return;
    final label = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('给这个遥控命令起个名字'),
        content: TextField(controller: nameCtl2, decoration: const InputDecoration(hintText: '如：电视 电源')),
        actions: [FilledButton(onPressed: () => Navigator.pop(ctx, nameCtl2.text.trim()), child: const Text('保存'))],
      ),
    );
    final r = await c.request({'op': 'ir_save', 'ir': free, 'repeat': 1}, {'ir_saved'});
    if (r?['ok'] == 1) {
      await s.setIrName(free, (label == null || label.isEmpty) ? '遥控码 #$free' : label);
      setState(() { ir = free; irState = 'tested'; irMsg = '✓ 已保存并绑定'; });
    } else {
      setState(() => irMsg = '保存失败，请重试');
    }
  }

  Widget _stepIr() => Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        const Text('这个手势要控制什么？', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
        const SizedBox(height: 8),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(children: [
              const Text('学一个新的遥控命令', style: TextStyle(fontWeight: FontWeight.bold)),
              const SizedBox(height: 6),
              const Text('点"开始学习"后，把原遥控器对准魔法棒的星星（5–10 厘米），按一下要学的按键。', textAlign: TextAlign.center),
              const SizedBox(height: 12),
              if (irState == 'waiting') ...[
                const CircularProgressIndicator(),
                const SizedBox(height: 8),
                Text('等待遥控器信号… $irCountdown 秒', style: const TextStyle(fontSize: 18)),
              ] else
                FilledButton.icon(onPressed: _learnIr, icon: const Icon(Icons.settings_remote), label: Text(irState == 'idle' ? '开始学习' : '重新学习')),
              if (irState == 'learned') ...[
                const SizedBox(height: 8),
                FilledButton.tonalIcon(onPressed: () => _testIr(), icon: const Icon(Icons.send), label: const Text('试发一次')),
              ],
              if (irMsg != null) Padding(padding: const EdgeInsets.only(top: 10), child: Text(irMsg!, textAlign: TextAlign.center, style: TextStyle(color: irState == 'failed' ? Colors.red : Colors.green.shade800))),
            ]),
          ),
        ),
        RadioGroup<int>(
          groupValue: ir,
          onChanged: (v) => setState(() => ir = v ?? -1),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            if (s.irOnDevice.isNotEmpty) ...[
              const SizedBox(height: 8),
              const Text('或者用已经学过的遥控命令：'),
              for (final id in s.irOnDevice.toList()..sort())
                RadioListTile<int>(value: id, title: Text(s.irLabel(id)),
                    secondary: IconButton(icon: const Icon(Icons.send), tooltip: '试发', onPressed: () => _testIr(id: id))),
            ],
            const RadioListTile<int>(value: -1, title: Text('先不绑定，以后再说')),
          ]),
        ),
        const Text('只用于电视、风扇、灯、音响、机顶盒等普通家电（A-16）', style: TextStyle(color: Colors.grey)),
      ]);

  // ---------------- ③ 示范 ----------------
  Future<void> _startSession() async {
    if (sessionStarted) return;
    final r = await c.request({'op': 'gesture_begin', 'gid': gid, 'name': nameCtl.text.trim(), 'ir': ir < 0 ? 255 : ir}, {'gesture_begun'});
    if (r?['ev'] != 'gesture_begun') { setState(() => demoMsg = '魔法棒没响应，请重试'); return; }
    await c.request({'op': 'gesture_tpl', 'tpl': encodeTemplateHex(tpl!)}, {'ack'});
    setState(() { sessionStarted = true; demoCount = 0; demoMsg = '按住魔法棒按键，先停一下，再比划，然后松开'; demoOk = null; });
  }

  Widget _stepDemo() => Column(children: [
        Text('按住按键比划"${nameCtl.text.trim()}"', style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
        const SizedBox(height: 4),
        const Text('按下后先停一下 → 转动手腕比划 → 松开（0.3–2 秒）', style: TextStyle(color: Colors.grey)),
        const SizedBox(height: 12),
        Row(mainAxisAlignment: MainAxisAlignment.center, children: [
          for (var i = 1; i <= 5; i++)
            Padding(
              padding: const EdgeInsets.all(4),
              child: CircleAvatar(radius: 18, backgroundColor: i <= demoCount ? const Color(0xFF7048E8) : const Color(0xFFE5DBFF),
                  child: Text('$i', style: TextStyle(color: i <= demoCount ? Colors.white : Colors.black54))),
            ),
        ]),
        Text('$demoCount / 5（最少 4 次）', style: const TextStyle(fontSize: 16)),
        const SizedBox(height: 8),
        ShapeView(template: tpl, actual: lastActual, size: 220),
        const Text('灰色 = 画的形状　紫色 = 你刚才比划的', style: TextStyle(color: Colors.grey, fontSize: 12)),
        if (demoMsg != null) Padding(padding: const EdgeInsets.all(8), child: Text(demoMsg!, style: TextStyle(fontSize: 17, color: demoOk == false ? Colors.red : Colors.green.shade800))),
        Row(mainAxisAlignment: MainAxisAlignment.center, children: [
          TextButton.icon(onPressed: demoCount > 0 ? () => c.send({'op': 'demo_undo'}) : null, icon: const Icon(Icons.undo), label: const Text('撤销上一次')),
        ]),
      ]);

  // ---------------- ④ 验证 ----------------
  Widget _stepValidate() => Column(children: [
        const Text('验证一下', style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
        const SizedBox(height: 6),
        Text('再比划 2 次"${nameCtl.text.trim()}"，连续认对就可以启用。\n验证时魔法棒不会发遥控信号。', textAlign: TextAlign.center),
        if (conflicts.isNotEmpty)
          Card(color: Colors.orange.shade50, child: ListTile(leading: const Icon(Icons.warning, color: Colors.orange),
              title: Text('和"${conflicts.map((g) => s.gestures[g]?.name ?? '手势 $g').join('、')}"有点像'), subtitle: const Text('容易认混，建议补录几次或换一个形状'))),
        const SizedBox(height: 12),
        ShapeView(template: tpl, actual: lastActual, size: 200),
        Text('$validOk / 2', style: const TextStyle(fontSize: 34, color: Color(0xFFF59F00))),
        if (validMsg != null) Text(validMsg!, textAlign: TextAlign.center, style: TextStyle(fontSize: 17, color: validLastOk == true ? Colors.green.shade800 : Colors.red)),
        TextButton.icon(
          onPressed: () async { await c.send({'op': 'mode', 'v': 'learn'}); setState(() { step = 2; demoMsg = '继续示范几次，然后再点"完成训练"'; }); },
          icon: const Icon(Icons.add), label: const Text('补录几次'),
        ),
      ]);

  Future<void> _enable() async {
    final r = await c.request({'op': 'gesture_enable'}, {'gesture_enabled'});
    if (r?['ok'] != 1) { setState(() => validMsg = '保存失败，请重试'); return; }
    await s.putGesture(GestureItem(gid: gid, name: nameCtl.text.trim(), tplHex: encodeTemplateHex(tpl!), ir: ir));
    setState(() => step = 4);
  }

  Widget _stepDone() => Column(children: [
        const SizedBox(height: 30),
        const Icon(Icons.celebration, size: 90, color: Color(0xFFF59F00)),
        const SizedBox(height: 16),
        Text('"${nameCtl.text.trim()}" 学会了！', style: const TextStyle(fontSize: 24, fontWeight: FontWeight.bold)),
        const SizedBox(height: 12),
        Text(ir >= 0 ? '以后按住按键比划它，魔法棒就会发送"${s.irLabel(ir)}"。\n不需要打开手机。' : '还没绑定遥控命令，可以在"我的手势"里绑定。', textAlign: TextAlign.center, style: const TextStyle(height: 1.6)),
        const SizedBox(height: 24),
        FilledButton(onPressed: () => Navigator.pop(context), child: const Text('完成')),
      ]);

  // ---------------- 导航 ----------------
  bool get _canNext => switch (step) {
        0 => tpl != null && _nameError() == null,
        1 => irState != 'waiting',
        2 => demoCount >= 4 && !training,
        3 => validOk >= 2,
        _ => false,
      };

  Future<void> _next() async {
    switch (step) {
      case 0:
        setState(() => step = 1);
        break;
      case 1:
        setState(() => step = 2);
        await _startSession();
        break;
      case 2:
        setState(() => training = true);
        await c.send({'op': 'train'});
        break;
      case 3:
        await _enable();
        break;
    }
  }

  @override
  Widget build(BuildContext context) {
    if (gid < 0) {
      return Scaffold(appBar: AppBar(title: const Text('学一个新手势')), body: const Center(child: Text('手势已满 16 个，请先删除不用的手势')));
    }
    const titles = ['① 画出手势', '② 学遥控器', '③ 示范 5 次', '④ 验证', '完成'];
    return ListenableBuilder(
      listenable: c,
      builder: (ctx, _) => Scaffold(
        appBar: AppBar(title: Text(titles[step])),
        body: !c.isReady && step < 4
            ? const Center(child: Text('魔法棒未连接'))
            : SingleChildScrollView(padding: const EdgeInsets.all(16), child: [_stepDraw, _stepIr, _stepDemo, _stepValidate, _stepDone][step]()),
        bottomNavigationBar: step >= 4
            ? null
            : SafeArea(
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Row(children: [
                    if (step == 1) TextButton(onPressed: () => setState(() => step = 0), child: const Text('上一步')),
                    const Spacer(),
                    FilledButton(
                      onPressed: _canNext ? _next : null,
                      child: Text(switch (step) { 2 => training ? '训练中…' : '完成训练', 3 => '启用', _ => '下一步' }),
                    ),
                  ]),
                ),
              ),
      ),
    );
  }
}
