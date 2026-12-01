// 配对与连接（A-01 ~ A-05）：扫描列表手动选择，不自动连最强；配对时 30 s 倒计时提示按键
import 'package:flutter/material.dart';
import 'package:flutter_blue_plus/flutter_blue_plus.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../ble/wand_client.dart';

class PairScreen extends StatefulWidget {
  const PairScreen({super.key});
  @override
  State<PairScreen> createState() => _PairScreenState();
}

class _PairScreenState extends State<PairScreen> {
  bool _scanning = false, _permOk = true, _pairMode = true;
  String? _msg;

  @override
  void initState() {
    super.initState();
    _scan();
  }

  Future<void> _scan() async {
    _permOk = await WandClient.I.ensurePermissions();
    if (!_permOk) { setState(() {}); return; }      // A-01：权限被拒只显示提示
    if (await FlutterBluePlus.adapterState.first != BluetoothAdapterState.on) {
      setState(() => _msg = '请先打开手机蓝牙');
      return;
    }
    setState(() { _scanning = true; _msg = null; });
    await WandClient.I.startScan();
    await FlutterBluePlus.isScanning.where((s) => !s).first;
    if (mounted) setState(() => _scanning = false);
  }

  Future<void> _pick(BluetoothDevice d) async {
    await WandClient.I.stopScan();
    final p = await SharedPreferences.getInstance();
    final hasToken = p.getString('token_${d.remoteId.str}') != null;
    await WandClient.I.connect(d, pairing: _pairMode || !hasToken);
  }

  @override
  Widget build(BuildContext context) {
    final c = WandClient.I;
    return ListenableBuilder(
      listenable: c,
      builder: (ctx, _) {
        if (c.state == LinkState.ready) {
          WidgetsBinding.instance.addPostFrameCallback((_) {
            if (Navigator.of(ctx).canPop()) Navigator.of(ctx).pop();
            ScaffoldMessenger.of(ctx).showSnackBar(const SnackBar(content: Text('✅ 魔法棒已连接')));
          });
        }
        return Scaffold(
          appBar: AppBar(title: const Text('连接魔法棒')),
          body: c.state == LinkState.waitingPair ? _waitPair(c) : _list(c),
        );
      },
    );
  }

  Widget _waitPair(WandClient c) => Center(
        child: Padding(
          padding: const EdgeInsets.all(32),
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            const Icon(Icons.touch_app, size: 90, color: Color(0xFF7048E8)),
            const SizedBox(height: 20),
            const Text('请在 30 秒内\n按一下魔法棒上的按键', textAlign: TextAlign.center, style: TextStyle(fontSize: 26, fontWeight: FontWeight.bold)),
            const SizedBox(height: 20),
            Text(c.pairCountdown > 0 ? '${c.pairCountdown} 秒' : '等待魔法棒响应…', style: const TextStyle(fontSize: 40, color: Color(0xFFF59F00))),
            if (c.lastError != null) Padding(padding: const EdgeInsets.only(top: 16), child: Text(c.lastError!, style: const TextStyle(color: Colors.red, fontSize: 16))),
            const SizedBox(height: 24),
            OutlinedButton(onPressed: () => c.disconnect(), child: const Text('取消')),
          ]),
        ),
      );

  Widget _list(WandClient c) => Column(children: [
        Card(
          margin: const EdgeInsets.all(12),
          child: Padding(
            padding: const EdgeInsets.all(12),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              const Text('第一次使用 / 换手机：', style: TextStyle(fontWeight: FontWeight.bold)),
              const Text('长按魔法棒按键 5 秒，看到蓝灯快闪后，在下面列表里选择它。', style: TextStyle(height: 1.5)),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('新配对（蓝灯快闪中）'),
                subtitle: const Text('关闭则用已保存的配对信息重新连接'),
                value: _pairMode,
                onChanged: (v) => setState(() => _pairMode = v),
              ),
            ]),
          ),
        ),
        if (!_permOk) const ListTile(leading: Icon(Icons.block, color: Colors.red), title: Text('没有蓝牙权限，无法连接魔法棒。请在系统设置中允许"附近的设备"权限。')),
        if (_msg != null) ListTile(leading: const Icon(Icons.info), title: Text(_msg!)),
        if (c.lastError != null) ListTile(leading: const Icon(Icons.error, color: Colors.red), title: Text(c.lastError!)),
        if (c.state == LinkState.connecting || c.state == LinkState.authenticating) const LinearProgressIndicator(),
        Expanded(
          child: StreamBuilder<List<ScanResult>>(
            stream: c.scanResults,
            builder: (ctx, snap) {
              final list = snap.data ?? [];
              if (list.isEmpty) {
                return Center(child: Text(_scanning ? '正在寻找魔法棒…' : '没有找到魔法棒\n请确认它已开机（按一下按键唤醒），再下拉重试', textAlign: TextAlign.center));
              }
              return RefreshIndicator(
                onRefresh: _scan,
                child: ListView(children: [
                  for (final r in list)
                    ListTile(
                      leading: const Icon(Icons.auto_fix_high, color: Color(0xFF7048E8)),
                      title: Text(r.advertisementData.advName.isEmpty ? '魔法棒' : r.advertisementData.advName),
                      subtitle: Text('${r.device.remoteId.str}   信号 ${r.rssi} dBm'),
                      trailing: const Icon(Icons.chevron_right),
                      onTap: () => _pick(r.device),      // A-02：用户手动选择
                    ),
                ]),
              );
            },
          ),
        ),
        Padding(
          padding: const EdgeInsets.all(12),
          child: FilledButton.icon(onPressed: _scanning ? null : _scan, icon: const Icon(Icons.refresh), label: Text(_scanning ? '扫描中…' : '重新扫描')),
        ),
      ]);
}
