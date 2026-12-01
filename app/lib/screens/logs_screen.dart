// 使用记录（A-25）：手机在线时魔法棒每次执行的结果
import 'package:flutter/material.dart';

import '../data/app_store.dart';
import '../data/texts.dart';

class LogsScreen extends StatelessWidget {
  const LogsScreen({super.key});

  @override
  Widget build(BuildContext context) => ListenableBuilder(
        listenable: AppStore.I,
        builder: (ctx, _) {
          final logs = AppStore.I.logs;
          return Scaffold(
            appBar: AppBar(title: const Text('使用记录')),
            body: logs.isEmpty
                ? const Center(child: Text('还没有记录\n（手机连着魔法棒时，每次比划都会记在这里）', textAlign: TextAlign.center))
                : ListView.separated(
                    itemCount: logs.length,
                    separatorBuilder: (_, __) => const Divider(height: 1),
                    itemBuilder: (_, i) {
                      final l = logs[i];
                      final t = l.t;
                      final ts = '${t.month}/${t.day} ${t.hour.toString().padLeft(2, '0')}:${t.minute.toString().padLeft(2, '0')}:${t.second.toString().padLeft(2, '0')}';
                      return ListTile(
                        leading: Icon(l.sent ? Icons.check_circle : (l.gid >= 0 ? Icons.info : Icons.help), color: l.sent ? Colors.green : (l.gid >= 0 ? Colors.orange : Colors.grey)),
                        title: Text(l.gid >= 0 ? l.name : '没认出来'),
                        subtitle: Text(reasonText(l.reason)),
                        trailing: Text(ts, style: const TextStyle(color: Colors.grey, fontSize: 12)),
                      );
                    },
                  ),
          );
        },
      );
}
