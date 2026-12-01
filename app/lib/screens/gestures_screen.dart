// 我的手势（A-23、A-24）：形状 / 名称 / 绑定命令 / 识别次数；改名、改绑定（不重录）、补录、删除
import 'package:flutter/material.dart';

import '../ble/wand_client.dart';
import '../data/app_store.dart';
import '../widgets/shape_view.dart';
import 'learn_wizard.dart';

class GesturesScreen extends StatefulWidget {
  const GesturesScreen({super.key});
  @override
  State<GesturesScreen> createState() => _GesturesScreenState();
}

class _GesturesScreenState extends State<GesturesScreen> {
  final c = WandClient.I;
  final s = AppStore.I;

  @override
  void initState() {
    super.initState();
    s.syncFromDevice().then((ok) {
      if (!ok && mounted && c.isReady) {
        ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('同步失败，本机资料没有改动')));
      }
    });
  }

  Future<void> _rename(GestureItem g) async {
    final ctl = TextEditingController(text: g.name);
    final name = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('改名'),
        content: TextField(controller: ctl, maxLength: 20),
        actions: [FilledButton(onPressed: () => Navigator.pop(ctx, ctl.text.trim()), child: const Text('确定'))],
      ),
    );
    if (name == null || name.isEmpty || name.contains('"')) return;
    if (s.gestures.values.any((x) => x.name == name && x.gid != g.gid)) { _toast('已经有叫"$name"的手势了'); return; }
    final r = await c.request({'op': 'gesture_rename', 'gid': g.gid, 'name': name}, {'ack'});
    if (r?['ok'] == 1) { g.name = name; await s.putGesture(g); } else { _toast('改名失败'); }
  }

  Future<void> _rebind(GestureItem g) async {
    final ids = s.irOnDevice.toList()..sort();
    final ir = await showDialog<int>(
      context: context,
      builder: (ctx) => SimpleDialog(title: const Text('绑定遥控命令'), children: [
        for (final id in ids) SimpleDialogOption(onPressed: () => Navigator.pop(ctx, id), child: Text(s.irLabel(id))),
        SimpleDialogOption(onPressed: () => Navigator.pop(ctx, -1), child: const Text('不绑定')),
        if (ids.isEmpty) const Padding(padding: EdgeInsets.all(16), child: Text('还没有学过遥控命令：学新手势时可以学，或者在设置里管理')),
      ]),
    );
    if (ir == null) return;
    final r = await c.request({'op': 'gesture_bind', 'gid': g.gid, 'ir': ir < 0 ? 255 : ir}, {'ack'});
    if (r?['ok'] == 1) { g.ir = ir; await s.putGesture(g); } else { _toast('绑定失败'); }
  }

  Future<void> _delete(GestureItem g) async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text('删除"${g.name}"？'),
        content: const Text('魔法棒上的这个手势也会一起删除。'),
        actions: [TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('取消')), FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('删除'))],
      ),
    );
    if (yes != true) return;
    final r = await c.request({'op': 'gesture_delete', 'gid': g.gid}, {'gesture_deleted'});
    if (r?['ok'] == 1) { await s.removeGesture(g.gid); } else { _toast('删除失败（魔法棒未确认）'); }     // 收到回执才移除（A-24）
  }

  void _toast(String m) => ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(m)));

  @override
  Widget build(BuildContext context) => ListenableBuilder(
        listenable: s,
        builder: (ctx, _) {
          final list = s.gestures.values.toList()..sort((a, b) => a.gid.compareTo(b.gid));
          return Scaffold(
            appBar: AppBar(title: Text('我的手势（${list.length}/16）')),
            body: list.isEmpty
                ? const Center(child: Text('还没有学会任何手势'))
                : ListView(padding: const EdgeInsets.all(8), children: [
                    for (final g in list)
                      Card(
                        child: Padding(
                          padding: const EdgeInsets.all(8),
                          child: Row(children: [
                            ShapeView(template: g.traj, size: 80),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                                Text(g.name, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
                                Text('控制：${s.irLabel(g.ir)}'),
                                Text('已识别 ${g.hits} 次', style: const TextStyle(color: Colors.grey)),
                              ]),
                            ),
                            PopupMenuButton<String>(
                              onSelected: (v) {
                                switch (v) {
                                  case 'rename': _rename(g); break;
                                  case 'bind': _rebind(g); break;
                                  case 'relearn': Navigator.push(context, MaterialPageRoute(builder: (_) => LearnWizard(existing: g))); break;
                                  case 'delete': _delete(g); break;
                                }
                              },
                              itemBuilder: (_) => const [
                                PopupMenuItem(value: 'rename', child: Text('改名')),
                                PopupMenuItem(value: 'bind', child: Text('改绑定的遥控命令')),
                                PopupMenuItem(value: 'relearn', child: Text('重新示范（识别不准时）')),
                                PopupMenuItem(value: 'delete', child: Text('删除', style: TextStyle(color: Colors.red))),
                              ],
                            ),
                          ]),
                        ),
                      ),
                  ]),
          );
        },
      );
}
