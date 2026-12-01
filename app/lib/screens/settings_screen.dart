// 设置：设备信息（A-06）、遥控码管理、解除配对、恢复出厂（A-24、FR-094）、隐私说明（A-27）
import 'package:flutter/material.dart';

import '../ble/wand_client.dart';
import '../data/app_store.dart';
import '../data/texts.dart';

class SettingsScreen extends StatelessWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final c = WandClient.I;
    final s = AppStore.I;
    void toast(String m) => ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(m)));
    Future<bool> confirm(String title, String body) async =>
        await showDialog<bool>(
          context: context,
          builder: (ctx) => AlertDialog(title: Text(title), content: Text(body), actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('取消')),
            FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('确定')),
          ]),
        ) ==
        true;

    return ListenableBuilder(
      listenable: Listenable.merge([c, s]),
      builder: (ctx, _) {
        final i = c.info;
        return Scaffold(
          appBar: AppBar(title: const Text('设置')),
          body: ListView(children: [
            const ListTile(title: Text('魔法棒', style: TextStyle(fontWeight: FontWeight.bold))),
            ListTile(leading: const Icon(Icons.bluetooth), title: const Text('连接状态'), subtitle: Text(c.isReady ? '已连接 ${c.deviceId}' : '未连接')),
            if (i != null) ...[
              ListTile(leading: const Icon(Icons.memory), title: const Text('固件 / 硬件版本'), subtitle: Text('${i.fw} / ${i.hw}')),
              ListTile(leading: const Icon(Icons.battery_std), title: const Text('电池'), subtitle: Text('${i.battPct}%（${(i.battMv / 1000).toStringAsFixed(2)} V）${i.charging ? '，充电中' : ''}')),
              ListTile(leading: const Icon(Icons.sensors), title: const Text('传感器'), subtitle: Text('${i.imuReady ? '就绪' : i.imu}  ${i.imuHz.toStringAsFixed(0)} Hz')),
              ListTile(leading: const Icon(Icons.collections_bookmark), title: const Text('手势容量'), subtitle: Text('${i.gestures} / ${i.capacity}')),
            ],
            const Divider(),
            ListTile(title: Text('遥控命令（${s.irOnDevice.length}/32）', style: const TextStyle(fontWeight: FontWeight.bold))),
            for (final id in s.irOnDevice.toList()..sort())
              ListTile(
                leading: const Icon(Icons.settings_remote),
                title: Text(s.irLabel(id)),
                subtitle: Text('被 ${s.gestures.values.where((g) => g.ir == id).length} 个手势使用'),
                trailing: Row(mainAxisSize: MainAxisSize.min, children: [
                  IconButton(icon: const Icon(Icons.send), tooltip: '试发', onPressed: !c.isReady ? null : () async {
                    final r = await c.request({'op': 'ir_test', 'ir': id}, {'ir_sent'});
                    toast(r?['ok'] == 1 ? '已发送' : '发送失败：${reasonText(r?['err'])}');
                  }),
                  IconButton(icon: const Icon(Icons.edit), tooltip: '改名', onPressed: () async {
                    final ctl = TextEditingController(text: s.irLabel(id));
                    final n = await showDialog<String>(context: context, builder: (c2) => AlertDialog(title: const Text('改名'), content: TextField(controller: ctl),
                        actions: [FilledButton(onPressed: () => Navigator.pop(c2, ctl.text.trim()), child: const Text('确定'))]));
                    if (n != null && n.isNotEmpty) s.setIrName(id, n);
                  }),
                  IconButton(icon: const Icon(Icons.delete_outline), tooltip: '删除', onPressed: !c.isReady ? null : () async {
                    final used = s.gestures.values.where((g) => g.ir == id).map((g) => g.name).toList();
                    if (!await confirm('删除"${s.irLabel(id)}"？', used.isEmpty ? '删除后无法恢复。' : '这些手势会失去遥控命令：${used.join('、')}')) return;
                    final r = await c.request({'op': 'ir_delete', 'ir': id}, {'ack'});
                    if (r?['ok'] == 1) {
                      s.removeIr(id);
                    } else {
                      toast('删除失败');
                    }
                  }),
                ]),
              ),
            if (s.irOnDevice.isEmpty) const ListTile(subtitle: Text('还没有学过遥控命令（学新手势时第 ② 步可以学）')),
            const Divider(),
            ListTile(
              leading: const Icon(Icons.link_off),
              title: const Text('解除配对'),
              subtitle: const Text('换手机或转送他人时使用'),
              enabled: c.isReady,
              onTap: () async {
                if (!await confirm('解除配对？', '解除后需要长按魔法棒 5 秒重新配对。手势不会被删除。')) return;
                await c.send({'op': 'unbind'});
                toast('已解除配对');
              },
            ),
            ListTile(
              leading: const Icon(Icons.delete_forever, color: Colors.red),
              title: const Text('清空所有手势和遥控命令', style: TextStyle(color: Colors.red)),
              enabled: c.isReady,
              onTap: () async {
                if (!await confirm('清空所有数据？', '魔法棒和手机上的手势、遥控命令、记录都会删除，无法恢复。')) return;
                final r = await c.request({'op': 'factory_reset', 'confirm': 1}, {'ack'});
                if (r?['ok'] == 1) { await s.clearAll(); toast('已清空'); } else { toast('清空失败（魔法棒未确认）'); }   // 设备确认后才结束（FR-094）
              },
            ),
            const Divider(),
            const ListTile(
              leading: Icon(Icons.privacy_tip),
              title: Text('隐私'),
              subtitle: Text('所有数据只保存在手机和魔法棒上，不需要登录，不上传任何服务器。APP 只申请蓝牙（附近的设备）权限。'),
            ),
          ]),
        );
      },
    );
  }
}
