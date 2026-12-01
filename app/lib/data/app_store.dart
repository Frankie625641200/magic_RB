// 本地数据（只存手机本机，不上传，A-27）：手势形状与名称、遥控码名称、使用记录
// 魔法棒是手势是否存在、识别次数的"真值"；APP 额外保存形状模板（用于显示 / 太像检查）和名字
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../ble/wand_client.dart';
import '../gesture/template.dart';

class GestureItem {
  int gid;
  String name;
  String tplHex;      // APP 画的模板（128 hex）
  int ir;             // 绑定的红外码，-1 = 未绑
  int hits;
  double thr;
  GestureItem({required this.gid, required this.name, required this.tplHex, this.ir = -1, this.hits = 0, this.thr = 0});
  Traj? get traj => decodeTemplateHex(tplHex);
  Map<String, dynamic> toJson() => {'gid': gid, 'name': name, 'tpl': tplHex, 'ir': ir, 'hits': hits, 'thr': thr};
  static GestureItem fromJson(Map<String, dynamic> j) =>
      GestureItem(gid: j['gid'], name: j['name'], tplHex: j['tpl'] ?? '', ir: j['ir'] ?? -1, hits: j['hits'] ?? 0, thr: (j['thr'] ?? 0).toDouble());
}

class LogItem {
  final DateTime t;
  final int gid;
  final String name, reason;
  final bool sent;
  final double dist;
  LogItem(this.t, this.gid, this.name, this.sent, this.reason, this.dist);
  Map<String, dynamic> toJson() => {'t': t.millisecondsSinceEpoch, 'gid': gid, 'name': name, 'sent': sent, 'reason': reason, 'dist': dist};
  static LogItem fromJson(Map<String, dynamic> j) =>
      LogItem(DateTime.fromMillisecondsSinceEpoch(j['t']), j['gid'], j['name'] ?? '', j['sent'] == true, j['reason'] ?? '', (j['dist'] ?? 0).toDouble());
}

class AppStore extends ChangeNotifier {
  AppStore._();
  static final AppStore I = AppStore._();

  final Map<int, GestureItem> gestures = {};
  final Map<int, String> irNames = {};       // 遥控码编号 → 用户起的名字（如"电视 电源"）
  final Set<int> irOnDevice = {};
  final List<LogItem> logs = [];
  String _key = 'nodev';

  static const maxGestures = 16, maxIr = 32, maxLogs = 300;

  Future<void> load(String? deviceId) async {
    _key = deviceId ?? 'nodev';
    final p = await SharedPreferences.getInstance();
    gestures.clear(); irNames.clear(); logs.clear();
    for (final j in (jsonDecode(p.getString('g_$_key') ?? '[]') as List)) {
      final g = GestureItem.fromJson(j);
      gestures[g.gid] = g;
    }
    (jsonDecode(p.getString('ir_$_key') ?? '{}') as Map).forEach((k, v) => irNames[int.parse(k)] = v);
    for (final j in (jsonDecode(p.getString('log_$_key') ?? '[]') as List)) {
      logs.add(LogItem.fromJson(j));
    }
    notifyListeners();
  }

  Future<void> _save() async {
    final p = await SharedPreferences.getInstance();
    await p.setString('g_$_key', jsonEncode([for (final g in gestures.values) g.toJson()]));
    await p.setString('ir_$_key', jsonEncode(irNames.map((k, v) => MapEntry('$k', v))));
    await p.setString('log_$_key', jsonEncode([for (final l in logs.take(maxLogs)) l.toJson()]));
    notifyListeners();
  }

  int? freeGid() {
    for (var i = 0; i < maxGestures; i++) {
      if (!gestures.containsKey(i)) return i;
    }
    return null;
  }

  int? freeIr() {
    for (var i = 0; i < maxIr; i++) {
      if (!irOnDevice.contains(i) && !irNames.containsKey(i)) return i;
    }
    return null;
  }

  String irLabel(int ir) => ir < 0 ? '未绑定' : (irNames[ir] ?? '遥控码 #$ir');

  Future<void> putGesture(GestureItem g) async { gestures[g.gid] = g; await _save(); }
  Future<void> removeGesture(int gid) async { gestures.remove(gid); await _save(); }
  Future<void> setIrName(int ir, String name) async { irNames[ir] = name; irOnDevice.add(ir); await _save(); }
  Future<void> removeIr(int ir) async { irNames.remove(ir); irOnDevice.remove(ir); await _save(); }
  Future<void> addLog(LogItem l) async { logs.insert(0, l); if (logs.length > maxLogs) logs.removeLast(); await _save(); }
  Future<void> clearAll() async { gestures.clear(); irNames.clear(); irOnDevice.clear(); logs.clear(); await _save(); }

  /// 与魔法棒同步：以魔法棒为准（存在性、识别次数、绑定），APP 只补充名字和形状
  /// 只有两个列表都完整收到（*_list_end 且条数与 count 一致）才改本地数据；否则不动，返回 false（DR-03）
  Future<bool> syncFromDevice() async {
    final c = WandClient.I;
    if (!c.isReady) return false;
    final devG = <int, Map<String, dynamic>>{};
    final sub = c.events.listen((e) { if (e['ev'] == 'gesture') devG[e['gid']] = e; });
    Map<String, dynamic>? endG;
    try {
      endG = await c.request({'op': 'gesture_list'}, {'gesture_list_end'}, timeout: const Duration(seconds: 8));
    } catch (_) {
      endG = null;
    } finally {
      await sub.cancel();
    }
    if (endG?['ev'] != 'gesture_list_end' || endG?['count'] != devG.length) return false;
    final devIr = <int>{};
    final sub2 = c.events.listen((e) { if (e['ev'] == 'ir_code') devIr.add(e['ir']); });
    Map<String, dynamic>? endIr;
    try {
      endIr = await c.request({'op': 'ir_list'}, {'ir_list_end'}, timeout: const Duration(seconds: 8));
    } catch (_) {
      endIr = null;
    } finally {
      await sub2.cancel();
    }
    if (endIr?['ev'] != 'ir_list_end' || endIr?['count'] != devIr.length) return false;
    gestures.removeWhere((gid, _) => !devG.containsKey(gid));
    devG.forEach((gid, e) {
      final g = gestures[gid] ?? GestureItem(gid: gid, name: e['name'] ?? '手势 $gid', tplHex: '');
      g.name = (e['name'] as String?)?.isNotEmpty == true ? e['name'] : g.name;
      g.ir = e['ir'] ?? -1;
      g.hits = e['hits'] ?? 0;
      g.thr = (e['thr'] ?? 0).toDouble();
      gestures[gid] = g;
    });
    irOnDevice..clear()..addAll(devIr);
    irNames.removeWhere((ir, _) => !devIr.contains(ir));
    await _save();
    return true;
  }

  /// A-10：与已有手势太像？返回最像的那个
  (GestureItem, double)? mostSimilar(Traj t) {
    (GestureItem, double)? best;
    for (final g in gestures.values) {
      final gt = g.traj;
      if (gt == null) continue;
      final d = distance(t, gt);
      if (best == null || d < best.$2) best = (g, d);
    }
    return best;
  }
}
