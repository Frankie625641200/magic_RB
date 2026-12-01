// 魔法棒 BLE 客户端（协议：固件 docs/MW-FW-002_固件BLE协议.md）
import 'dart:async';
import 'dart:convert';
import 'dart:io' show Platform;

import 'package:flutter/foundation.dart';
import 'package:flutter_blue_plus/flutter_blue_plus.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../gesture/template.dart';

final Guid kSvc = Guid('7f4a0001-3c2e-4b8a-9d1e-6d616769635f');
final Guid kCmd = Guid('7f4a0002-3c2e-4b8a-9d1e-6d616769635f');
final Guid kEvt = Guid('7f4a0003-3c2e-4b8a-9d1e-6d616769635f');
final Guid kData = Guid('7f4a0004-3c2e-4b8a-9d1e-6d616769635f');

enum LinkState { disconnected, connecting, waitingPair, authenticating, ready }

/// 设备信息（A-06）
class WandInfo {
  final String fw, hw, mode, imu;
  final double imuHz;
  final int battMv, battPct, gestures, capacity;
  final bool charging, extPower, low;
  WandInfo.fromJson(Map<String, dynamic> j)
      : fw = j['fw'] ?? '',
        hw = j['hw'] ?? '',
        mode = j['mode'] ?? '',
        imu = j['imu'] ?? '',
        imuHz = (j['imu_hz'] ?? 0).toDouble(),
        battMv = j['batt_mv'] ?? 0,
        battPct = j['batt_pct'] ?? 0,
        gestures = j['gestures'] ?? 0,
        capacity = j['capacity'] ?? 16,
        charging = (j['charging'] ?? 0) == 1,
        extPower = (j['ext_power'] ?? 0) == 1,
        low = (j['low'] ?? 0) == 1;
  bool get imuReady => imu == 'ready';
}

class WandClient extends ChangeNotifier {
  WandClient._();
  static final WandClient I = WandClient._();

  BluetoothDevice? _dev;
  BluetoothCharacteristic? _cmd, _evt, _data;
  final _subs = <StreamSubscription>[];
  LinkState state = LinkState.disconnected;
  WandInfo? info;
  String? lastError;
  int pairCountdown = 0;              // A-04：配对确认倒计时
  Timer? _pairTimer;
  bool _wantPair = false;

  /// 所有事件（JSON 对象），页面按 ev 过滤
  final _events = StreamController<Map<String, dynamic>>.broadcast();
  Stream<Map<String, dynamic>> get events => _events.stream;

  /// DATA 类型 2：用户实际比划出的轨迹
  final _traj = StreamController<Traj>.broadcast();
  Stream<Traj> get trajectories => _traj.stream;

  bool get isReady => state == LinkState.ready;
  String? get deviceId => _dev?.remoteId.str;

  // ---------------- 权限 ----------------
  Future<bool> ensurePermissions() async {
    if (!Platform.isAndroid) return true;
    final res = await [Permission.bluetoothScan, Permission.bluetoothConnect, Permission.locationWhenInUse].request();
    final ok = res[Permission.bluetoothScan]?.isGranted == true && res[Permission.bluetoothConnect]?.isGranted == true;
    // Android 11 及以下扫描需要定位权限
    return ok || res[Permission.locationWhenInUse]?.isGranted == true;
  }

  // ---------------- 扫描（A-02、A-03）----------------
  Stream<List<ScanResult>> get scanResults => FlutterBluePlus.scanResults
      .map((l) => l.where((r) => r.advertisementData.advName.startsWith('magic_RB') || r.advertisementData.serviceUuids.contains(kSvc)).toList());

  Future<void> startScan() async {
    await FlutterBluePlus.startScan(withServices: [kSvc], timeout: const Duration(seconds: 10));
  }

  Future<void> stopScan() => FlutterBluePlus.stopScan();

  // ---------------- 连接 ----------------
  /// pairing = true：用户已长按 5 s 进入配对，等 pair_req；false：用已保存的令牌认证
  Future<void> connect(BluetoothDevice d, {required bool pairing}) async {
    await disconnect();
    _dev = d;
    _wantPair = pairing;
    lastError = null;
    _set(LinkState.connecting);
    try {
      await d.connect(timeout: const Duration(seconds: 10), mtu: 247, autoConnect: false);   // MTU 247：否则 JSON 被截断
      _subs.add(d.connectionState.listen((s) {
        debugPrint('[WAND-DBG] connectionState event: $s');   // TEMP 调试
        if (s == BluetoothConnectionState.disconnected) _onDisconnected();
      }));
      final svcs = await d.discoverServices();
      final svc = svcs.firstWhere((s) => s.uuid == kSvc);
      _cmd = svc.characteristics.firstWhere((c) => c.uuid == kCmd);
      _evt = svc.characteristics.firstWhere((c) => c.uuid == kEvt);
      _data = svc.characteristics.firstWhere((c) => c.uuid == kData);
      // 魔法棒的命令特征要求加密写入（DR-02）：Android 先完成绑定再收发；iOS 由系统在首次加密访问时自动弹配对框
      if (Platform.isAndroid) {
        try {
          await d.createBond(timeout: 30);
        } catch (e) {
          lastError = '需要在手机弹出的蓝牙配对框里点"配对"，请重试';
          await disconnect();
          return;
        }
      }
      _subs.add(_evt!.onValueReceived.listen(_onEvt));
      _subs.add(_data!.onValueReceived.listen(_onData));
      await _evt!.setNotifyValue(true);
      await _data!.setNotifyValue(true);
      if (_wantPair) {
        _set(LinkState.waitingPair);                         // 等魔法棒发 pair_req
        // 订阅后主动问一次：连接时魔法棒发的 pair_req 可能早于订阅而丢失（DR-04）
        await send({'op': 'pair_status'});
      } else {
        final token = await _loadToken(d.remoteId.str);
        if (token == null) {
          lastError = '这台魔法棒还没配对，请先长按魔法棒 5 秒进入配对';
          await disconnect();
          return;
        }
        _set(LinkState.authenticating);
        await send({'op': 'auth', 'token': token});
      }
    } catch (e) {
      lastError = '连接失败：$e';
      await disconnect();
    }
  }

  Future<void> disconnect() async {
    _pairTimer?.cancel();
    for (final s in _subs) {
      await s.cancel();
    }
    _subs.clear();
    final d = _dev;
    _cmd = _evt = _data = null;
    if (d != null) {
      try { await d.disconnect(); } catch (_) {}
    }
    _set(LinkState.disconnected);
  }

  /// 启动时自动连接上次配对过的魔法棒
  Future<void> autoConnect() async {
    final p = await SharedPreferences.getInstance();
    final id = p.getString('last_device');
    if (id == null || state != LinkState.disconnected) return;
    if (!await ensurePermissions()) return;
    await connect(BluetoothDevice.fromId(id), pairing: false);
  }

  void _onDisconnected() {
    _pairTimer?.cancel();
    if (state != LinkState.disconnected) {
      _set(LinkState.disconnected);
      _events.add({'ev': '_disconnected'});
    }
  }

  // ---------------- 收发 ----------------
  Future<void> send(Map<String, dynamic> cmd) async {
    final c = _cmd;
    if (c == null) throw StateError('未连接');
    final bytes = utf8.encode(jsonEncode(cmd));
    if (bytes.length > 240) throw ArgumentError('命令过长 ${bytes.length} 字节');
    await c.write(bytes, withoutResponse: false);
  }

  /// 发送命令并等待指定事件（或 ack），超时返回 null
  Future<Map<String, dynamic>?> request(Map<String, dynamic> cmd, Set<String> evs, {Duration timeout = const Duration(seconds: 5)}) async {
    final f = events.firstWhere((e) => evs.contains(e['ev']) || (e['ev'] == 'ack' && e['op'] == cmd['op']) || (e['ev'] == 'err'))
        .timeout(timeout, onTimeout: () => <String, dynamic>{'ev': '_timeout'});
    await send(cmd);
    final r = await f;
    return r['ev'] == '_timeout' ? null : r;
  }

  void _onEvt(List<int> v) {
    Map<String, dynamic> j;
    try {
      j = jsonDecode(utf8.decode(v, allowMalformed: true)) as Map<String, dynamic>;
      debugPrint('[WAND-DBG] evt ${j['ev']}');   // TEMP 调试（不打印令牌）
    } catch (_) {
      debugPrint('bad event: ${utf8.decode(v, allowMalformed: true)}');
      return;
    }
    switch (j['ev']) {
      case 'pair_req':                                       // A-04：倒计时
        pairCountdown = (j['timeout'] ?? 30) as int;
        _pairTimer?.cancel();
        _pairTimer = Timer.periodic(const Duration(seconds: 1), (t) {
          if (--pairCountdown <= 0) t.cancel();
          notifyListeners();
        });
        _set(LinkState.waitingPair);
        break;
      case 'paired':
        _pairTimer?.cancel();
        _saveToken(_dev!.remoteId.str, j['token'] as String);
        _onAuthed();
        break;
      case 'pair_timeout':
        _pairTimer?.cancel();
        lastError = '30 秒内没有按魔法棒，配对超时，请重试';
        break;
      case 'pair_idle':                                       // 魔法棒不在等待确认状态（DR-04）
        if (state == LinkState.waitingPair) {
          lastError = '魔法棒不在配对状态，请长按魔法棒 5 秒后重试';
          disconnect();
        }
        break;
      case 'auth_ok':
        _onAuthed();
        break;
      case 'auth_fail':
        lastError = j['reason'] == 'token' ? '配对信息已失效，请长按魔法棒 5 秒重新配对' : '认证超时，请重试';
        break;
      case 'info':
        info = WandInfo.fromJson(j);
        notifyListeners();
        break;
      case 'unbound':
        if (_dev != null) _clearToken(_dev!.remoteId.str);
        break;
    }
    _events.add(j);
  }

  void _onData(List<int> v) {
    if (v.isEmpty) return;
    if (v[0] == 2) {
      final t = decodeTrajPacket(v);
      if (t != null) _traj.add(t);
    }
  }

  Future<void> _onAuthed() async {
    _set(LinkState.ready);
    final p = await SharedPreferences.getInstance();
    await p.setString('last_device', _dev!.remoteId.str);
    await refreshInfo();
  }

  Future<void> refreshInfo() async {
    if (_cmd != null) await request({'op': 'info'}, {'info'});
  }

  void _set(LinkState s) {
    debugPrint('[WAND-DBG] state $state -> $s\n${StackTrace.current.toString().split('\n').take(6).join('\n')}');   // TEMP 调试
    state = s;
    notifyListeners();
  }

  // ---------------- 令牌（只存本机，A-27）----------------
  Future<String?> _loadToken(String id) async => (await SharedPreferences.getInstance()).getString('token_$id');
  Future<void> _saveToken(String id, String t) async => (await SharedPreferences.getInstance()).setString('token_$id', t);
  Future<void> _clearToken(String id) async {
    final p = await SharedPreferences.getInstance();
    await p.remove('token_$id');
    if (p.getString('last_device') == id) await p.remove('last_device');
  }
}
