// magic_RB 魔法棒 APP（Flutter）—— 需求 MW-PRD-003，协议 MW-FW-002
import 'package:flutter/material.dart';

import 'ble/wand_client.dart';
import 'data/app_store.dart';
import 'data/texts.dart';
import 'screens/gestures_screen.dart';
import 'screens/learn_wizard.dart';
import 'screens/logs_screen.dart';
import 'screens/pair_screen.dart';
import 'screens/settings_screen.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const MagicApp());
}

const kPurple = Color(0xFF7048E8);
const kGold = Color(0xFFF59F00);

class MagicApp extends StatefulWidget {
  const MagicApp({super.key});
  @override
  State<MagicApp> createState() => _MagicAppState();
}

class _MagicAppState extends State<MagicApp> {
  LinkState _last = LinkState.disconnected;

  @override
  void initState() {
    super.initState();
    final c = WandClient.I;
    AppStore.I.load(null);
    // 连接就绪：载入该设备的本地数据并与魔法棒同步
    c.addListener(() async {
      final now = c.state;
      if (now == LinkState.ready && _last != LinkState.ready) {
        _last = now;
        await AppStore.I.load(c.deviceId);
        await AppStore.I.syncFromDevice();
      }
      _last = now;
    });
    // 手机在线时记录每次执行结果（A-25）
    c.events.listen((e) {
      if (e['ev'] == 'exec') {
        AppStore.I.addLog(LogItem(DateTime.now(), e['gid'] ?? -1, e['name'] ?? '', e['sent'] == 1, e['reason'] ?? '', (e['dist'] ?? 0).toDouble()));
        final gid = e['gid'];
        if (gid is int && gid >= 0) {
          final g = AppStore.I.gestures[gid];
          if (g != null) {
            g.hits++;
            AppStore.I.putGesture(g);
          }
        }
      }
    });
    c.autoConnect();
  }

  @override
  Widget build(BuildContext context) => MaterialApp(
        title: '魔法棒',
        debugShowCheckedModeBanner: false,
        theme: ThemeData(colorScheme: ColorScheme.fromSeed(seedColor: kPurple, secondary: kGold), useMaterial3: true),
        home: const HomeScreen(),
      );
}

class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final c = WandClient.I;
    return ListenableBuilder(
      listenable: Listenable.merge([c, AppStore.I]),
      builder: (ctx, _) => Scaffold(
        appBar: AppBar(title: const Text('✨ 魔法棒'), actions: [
          IconButton(icon: const Icon(Icons.settings), onPressed: () => go(ctx, const SettingsScreen())),
        ]),
        body: RefreshIndicator(
          onRefresh: () async {
            if (c.isReady) {
              await c.refreshInfo();
              if (!await AppStore.I.syncFromDevice() && ctx.mounted) {
                ScaffoldMessenger.of(ctx).showSnackBar(const SnackBar(content: Text('同步失败，本机资料没有改动，请下拉重试')));
              }
            } else {
              await c.autoConnect();
            }
          },
          child: ListView(padding: const EdgeInsets.all(16), children: [
            const DeviceCard(),
            const SizedBox(height: 16),
            _bigButton(ctx, Icons.auto_fix_high, '学一个新手势', '画形状 → 学遥控器 → 比划 5 次', c.isReady && (c.info?.imuReady ?? false),
                () => go(ctx, const LearnWizard())),
            _bigButton(ctx, Icons.collections_bookmark, '我的手势', '已学会 ${AppStore.I.gestures.length} / 16 个', c.isReady, () => go(ctx, const GesturesScreen())),
            _bigButton(ctx, Icons.history, '使用记录', '每次比划的结果', true, () => go(ctx, const LogsScreen())),
            const SizedBox(height: 12),
            if (c.isReady && !(c.info?.imuReady ?? true))
              const Card(child: ListTile(leading: Icon(Icons.hourglass_top), title: Text('传感器准备中，请稍等几秒…'))),
            const Card(
              child: Padding(
                padding: EdgeInsets.all(12),
                child: Text('使用方法：按住魔法棒上的按键，对准家电比划学过的手势，松开即可。\n不需要打开手机。', style: TextStyle(height: 1.6)),
              ),
            ),
          ]),
        ),
      ),
    );
  }

  Widget _bigButton(BuildContext ctx, IconData icon, String title, String sub, bool enabled, VoidCallback onTap) => Card(
        child: ListTile(
          enabled: enabled,
          contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
          leading: Icon(icon, size: 36, color: enabled ? kPurple : Colors.grey),
          title: Text(title, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
          subtitle: Text(sub),
          trailing: const Icon(Icons.chevron_right),
          onTap: enabled ? onTap : null,
        ),
      );
}

void go(BuildContext ctx, Widget w) => Navigator.of(ctx).push(MaterialPageRoute(builder: (_) => w));

class DeviceCard extends StatelessWidget {
  const DeviceCard({super.key});

  @override
  Widget build(BuildContext context) {
    final c = WandClient.I;
    final i = c.info;
    final (String status, IconData icon) = switch (c.state) {
      LinkState.ready => ('已连接', Icons.bluetooth_connected),
      LinkState.connecting || LinkState.authenticating => ('连接中…', Icons.bluetooth_searching),
      LinkState.waitingPair => ('等待配对确认', Icons.touch_app),
      _ => ('未连接', Icons.bluetooth_disabled),
    };
    return Card(
      color: const Color(0xFFF3F0FF),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Icon(icon, color: kPurple, size: 30),
            const SizedBox(width: 10),
            Text(status, style: const TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
            const Spacer(),
            if (c.state == LinkState.disconnected)
              FilledButton.icon(icon: const Icon(Icons.add_link), label: const Text('连接 / 配对'), onPressed: () => go(context, const PairScreen())),
          ]),
          if (c.lastError != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(c.lastError!, style: const TextStyle(color: Colors.red))),
          if (i != null && c.isReady) ...[
            const SizedBox(height: 12),
            Row(children: [
              Icon(i.charging ? Icons.battery_charging_full : (i.low ? Icons.battery_alert : Icons.battery_std), color: i.low ? Colors.red : Colors.green),
              Text(' ${i.battPct}%${i.charging ? '（充电中）' : ''}'),
              const SizedBox(width: 20),
              Icon(i.imuReady ? Icons.sensors : Icons.sensors_off, color: i.imuReady ? Colors.green : Colors.orange),
              Text(i.imuReady ? ' 传感器就绪' : ' 传感器准备中'),
            ]),
            if (i.low) Padding(padding: const EdgeInsets.only(top: 6), child: Text(reasonText('low_battery'), style: const TextStyle(color: Colors.red))),
          ],
        ]),
      ),
    );
  }
}
