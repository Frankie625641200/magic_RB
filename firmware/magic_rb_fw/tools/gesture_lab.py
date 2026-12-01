"""magic_RB 手势识别实验台 —— 与固件 gesture.cpp 逐步对应的 Python 实现

用途：
  1) 模拟验证（无需硬件）：按 MW-PRD-003 §3.4a 容差生成模拟手势，反推成 IMU 角速度，跑与固件相同的识别流程
       python gesture_lab.py synth
  2) 真实数据评估：用 record_gestures.py 录的 data/<手势>/*.csv，每个手势取前 5 个训练、其余测试
       python gesture_lab.py eval data

参数（必须与 config.h 保持一致）见下方 CFG。修改固件参数时同步修改这里。
"""
import sys, os, glob, math, random
import numpy as np

CFG = dict(TPL_POINTS=32, GRAVITY_SAMPLES=5, MIN_PATH_DEG=12.0, CLOSED_RATIO=0.30, DTW_BAND=6, SHIFT_FINE=1,
           AUG_ROT_DEG=12.0, AUG_ASPECT=0.80, AUG_ASPECT_DEMOS=2, AUG_TRIM=0.15, AUG_TRIM_DEMOS=3, DEMO_MIN=4, SHAPE_TOL=0.55, THR_SCALE=1.6, THR_MIN=0.12, THR_MAX=0.45, RECO_MARGIN=0.85,
           MAX_TEMPLATES=24, RATE_HZ=100)
N = CFG['TPL_POINTS']

# ---------------- 与 gesture.cpp 对应 ----------------
def trajectory(samples):
    """samples: (n,7) t_ms,ax,ay,az,gx,gy,gz（g、°/s），轴向：right=X、up=Z（AXIS_RIGHT=0, AXIS_UP=2）"""
    s = np.asarray(samples, float)
    n = len(s)
    if n < 8: return None
    m = min(CFG['GRAVITY_SAMPLES'], n)
    gr, gu = s[:m, 1].sum(), s[:m, 3].sum()
    gn = math.hypot(gr, gu)
    ur, uu = (gr / gn, gu / gn) if gn > 0.3 else (0.0, 1.0)
    rr, ru = uu, -ur
    px, py = np.zeros(n), np.zeros(n)
    for i in range(1, n):
        dt = (s[i, 0] - s[i - 1, 0]) / 1000.0
        if dt <= 0 or dt > 0.05: dt = 1.0 / CFG['RATE_HZ']
        wr, wu = s[i, 4], s[i, 6]
        w_su = wr * ur + wu * uu
        w_sr = wr * rr + wu * ru
        px[i] = px[i - 1] - w_su * dt
        py[i] = py[i - 1] + w_sr * dt
    t, length = resample(px, py)
    if length < CFG['MIN_PATH_DEG']: return None
    return normalize(t, length)

def resample(px, py):
    cum = np.concatenate([[0], np.cumsum(np.hypot(np.diff(px), np.diff(py)))])
    length = cum[-1]
    tx, ty = np.zeros(N), np.zeros(N)
    j = 0; n = len(px)
    for k in range(N):
        target = length * k / (N - 1)
        while j < n - 2 and cum[j + 1] < target: j += 1
        seg = cum[j + 1] - cum[j]
        u = (target - cum[j]) / seg if seg > 1e-6 else 0
        tx[k] = px[j] + (px[j + 1] - px[j]) * u
        ty[k] = py[j] + (py[j + 1] - py[j]) * u
    return np.stack([tx, ty], 1), length

def normalize(t, length=0):
    t = t - t.mean(0)
    s = max(np.ptp(t[:, 0]), np.ptp(t[:, 1])) / 2
    if s < 1e-4: return None
    t = t / s
    closed = math.hypot(*(t[0] - t[-1])) < CFG['CLOSED_RATIO'] * 2
    return {'p': t, 'closed': closed, 'len': length}

def q8(tr):  # 存储量化：int8 ×100（与 trajToInt8 / fromInt8 一致）
    p = np.clip(np.round(tr['p'] * 100), -127, 127) / 100.0
    return {'p': p, 'closed': math.hypot(*(p[0] - p[-1])) < CFG['CLOSED_RATIO'] * 2, 'len': tr.get('len', 0)}

def rotate(tr, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    p = tr['p']
    return {'p': np.stack([p[:, 0] * c - p[:, 1] * s, p[:, 0] * s + p[:, 1] * c], 1), 'closed': tr['closed'], 'len': tr.get('len', 0)}

def scale_axis(tr, sx, sy):
    o = normalize(tr['p'] * [sx, sy], tr.get('len', 0)); o['closed'] = tr['closed']; return o

def trim_end(tr, frac):
    m = int(round((N - 1) * (1 - frac))) + 1
    p = tr['p'][:m]
    t, _ = resample(p[:, 0], p[:, 1])
    o = normalize(t, tr.get('len', 0)); o['closed'] = tr['closed']; return o

def dtw(a, b, shift):
    W = CFG['DTW_BAND']
    bb = np.roll(b, -shift, axis=0)
    D = np.full((N, N), 1e9)
    for i in range(N):
        j0, j1 = max(0, i - W), min(N - 1, i + W)
        for j in range(j0, j1 + 1):
            c = math.hypot(a[i, 0] - bb[j, 0], a[i, 1] - bb[j, 1])
            if i == 0 and j == 0: best = 0
            else:
                best = 1e9
                if i > 0: best = min(best, D[i - 1, j])
                if j > 0: best = min(best, D[i, j - 1])
                if i > 0 and j > 0: best = min(best, D[i - 1, j - 1])
            D[i, j] = c + best
    return D[N - 1, N - 1] / N

_BAND = None
def _band_mask():
    global _BAND
    if _BAND is None:
        i = np.arange(N)[:, None]; j = np.arange(N)[None, :]
        _BAND = np.abs(i - j) <= CFG['DTW_BAND']
    return _BAND

def dtw_batch(a, B):
    """a: (N,2)；B: (M,N,2) 已按起点平移好的候选。返回 (M,) —— 与 dtw() / 固件逐格结果相同"""
    C = np.hypot(a[None, :, None, 0] - B[:, None, :, 0], a[None, :, None, 1] - B[:, None, :, 1])   # (M,N,N)
    band = _band_mask()
    C = np.where(band[None], C, np.inf)
    M = len(B)
    prev = np.full((M, N), np.inf)
    for i in range(N):
        c = C[:, i, :]
        if i == 0:
            t = np.full((M, N), np.inf); t[:, 0] = 0.0
        else:
            diag = np.concatenate([np.full((M, 1), np.inf), prev[:, :-1]], 1)
            t = np.minimum(prev, diag)
        t = c + t                                       # 来自上方 / 对角
        S = np.cumsum(np.where(np.isfinite(c), c, 0.0), 1)
        # 行内：D[j] = min(t[j], D[j-1] + c[j]) → S[j] + 累计最小(t[k] - S[k])
        D = S + np.minimum.accumulate(t - S, axis=1)
        D = np.where(band[i][None], D, np.inf)
        prev = D
    return prev[:, N - 1] / N

def _shifted(T, shifts):
    """T: (M,N,2)；返回 (M*len(shifts),N,2)，第 m*len+k 行 = 模板 m 平移 shifts[k]"""
    idx = (np.arange(N)[None, :] + np.asarray(shifts)[:, None]) % N
    return T[:, idx, :].reshape(-1, N, 2)

def dist_many(q, T, closed):
    """q 与一组模板 T (M,N,2) 的距离 (M,)。闭合形状：先用逐点欧氏距离扫全部 32 个起点，
    再在最佳起点及左右各 1 个位置做 DTW 取最小（与固件 dist2 一致）"""
    T = np.asarray(T)
    if not closed: return dtw_batch(q, T)
    allsh = _shifted(T, list(range(N))).reshape(len(T), N, N, 2)          # (M, shift, N, 2)
    e = np.hypot(q[None, None, :, 0] - allsh[..., 0], q[None, None, :, 1] - allsh[..., 1]).mean(2)   # (M, shift)
    k0 = e.argmin(1)
    cand = np.stack([(k0 - 1) % N, k0, (k0 + 1) % N], 1)                 # (M,3)
    B = np.stack([allsh[m, cand[m]] for m in range(len(T))]).reshape(-1, N, 2)
    return dtw_batch(q, B).reshape(len(T), 3).min(1)

def dist2(a, b):
    return float(dist_many(a['p'], [b['p']], a['closed'] and b['closed'])[0])

def dist_to_rec(q, rec):
    T = np.stack([t['p'] for t in rec['tpl']])
    return float(dist_many(q['p'], T, rec['closed']).min())

def demo_check(demo, tpl):
    if tpl is None: return 'ok', 0
    tq = dict(demo, closed=tpl['closed'])
    d = dist2(tq, tpl)
    if d > CFG['SHAPE_TOL']:
        rv = {'p': tpl['p'][::-1].copy(), 'closed': tpl['closed']}
        return ('reversed' if dist2(tq, rv) < d * 0.7 else 'not_like'), d
    return 'ok', d

def train(gid, demos, tpl, library):
    if len(demos) < CFG['DEMO_MIN']: return None, []
    closed = tpl['closed'] if tpl is not None else sum(d['closed'] for d in demos) * 2 > len(demos)
    demos = [dict(d, closed=closed) for d in demos]
    loo = [min(dist2(demos[i], demos[j]) for j in range(len(demos)) if j != i) for i in range(len(demos))]
    thr = float(np.clip(max(loo) * CFG['THR_SCALE'], CFG['THR_MIN'], CFG['THR_MAX']))
    room = CFG['MAX_TEMPLATES'] - (1 if tpl is not None else 0)
    tpls = [q8(d) for d in demos][:room]
    for d in demos:
        for sgn in (1, -1):
            if len(tpls) < room: tpls.append(q8(rotate(d, sgn * CFG['AUG_ROT_DEG'])))
    for d in demos[:CFG['AUG_ASPECT_DEMOS']]:
        for sx, sy in ((CFG['AUG_ASPECT'], 1), (1, CFG['AUG_ASPECT'])):
            if len(tpls) < room: tpls.append(q8(scale_axis(d, sx, sy)))
    if closed:
        for d in demos[:CFG['AUG_TRIM_DEMOS']]:
            if len(tpls) < room: tpls.append(q8(trim_end(d, CFG['AUG_TRIM'])))
    if tpl is not None: tpls.append(q8(tpl))
    rec = {'id': gid, 'closed': closed, 'thr': thr, 'tpl': tpls}
    conflicts = [h for h, r in library.items() if h != gid and min(dist_to_rec(d, r) for d in demos) < max(thr, r['thr'])]
    return rec, conflicts

def recognize(q, library):
    scored = sorted(((dist_to_rec(q, r), gid) for gid, r in library.items()))
    if not scored: return None, 'empty', 1e9
    d1, g1 = scored[0]
    d2 = scored[1][0] if len(scored) > 1 else None
    if d1 > library[g1]['thr']: return g1, 'unknown', d1
    if d2 is not None and d1 > CFG['RECO_MARGIN'] * d2: return g1, 'ambiguous', d1
    return g1, 'ok', d1

# ---------------- 模拟手势（§3.4a 容差）----------------
def shape(name, start=0.0, gap=0.0, aspect=1.0):
    """返回 2D 笔迹点（单位：度，基准尺寸约 ±20°），按画的顺序"""
    if name in ('circle_cw', 'circle_ccw'):
        sgn = -1 if name == 'circle_cw' else 1
        th = start + sgn * np.linspace(0, 2 * math.pi - gap, 120)
        return np.stack([20 * np.cos(th) * aspect, 20 * np.sin(th)], 1)
    if name == 'triangle':
        pts = np.array([[0, 20], [-18, -12], [18, -12], [0, 20]], float)
        k = int(start / (2 * math.pi) * 3) % 3
        pts = np.vstack([pts[k:-1], pts[:k + 1]])
        return dense(pts * [aspect, 1])
    P = {'Z': [[-18, 15], [18, 15], [-18, -15], [18, -15]],
         'check': [[-18, 2], [-6, -14], [20, 18]],
         'swipe_lr': [[-25, 0], [25, 0]],
         'swipe_ud': [[0, 25], [0, -25]],
         'N': [[-15, -18], [-15, 18], [15, -18], [15, 18]],
         'S': None}
    if name == 'S':
        th = np.linspace(0, 2 * math.pi, 120)
        return np.stack([12 * np.sin(th) * aspect, 22 - th * 7], 1)
    return dense(np.array(P[name], float) * [aspect, 1])

def dense(pts, per=40):
    out = []
    for a, b in zip(pts[:-1], pts[1:]):
        for u in np.linspace(0, 1, per, endpoint=False): out.append(a + (b - a) * u)
    out.append(pts[-1])
    return np.array(out)

def corner_round(path, r=0.15):  # 拐角画圆（T-04）：滑动平均
    k = max(1, int(len(path) * r / 4))
    ker = np.ones(2 * k + 1) / (2 * k + 1)
    return np.stack([np.convolve(np.pad(path[:, i], k, mode='edge'), ker, 'valid') for i in range(2)], 1)

def to_imu(path, dur, roll_deg=0.0, still=0.25, noise=1.2, pause=None, rng=None):
    """2D 笔迹（度）→ IMU 采样（100 Hz）。前 still 秒静止（起手），roll 为握持横滚角"""
    rng = rng or np.random
    n_move = max(8, int(dur * CFG['RATE_HZ']))
    # 速度不均匀：起停慢、中间快（人手）
    u = np.linspace(0, 1, n_move)
    u = (1 - np.cos(u * math.pi)) / 2
    idx = u * (len(path) - 1)
    x = np.interp(idx, np.arange(len(path)), path[:, 0]); y = np.interp(idx, np.arange(len(path)), path[:, 1])
    if pause is not None:  # 中途停顿
        p = int(n_move * pause[0]); L = int(pause[1] * CFG['RATE_HZ'])
        x = np.concatenate([x[:p], np.repeat(x[p], L), x[p:]]); y = np.concatenate([y[:p], np.repeat(y[p], L), y[p:]])
    ns = int(still * CFG['RATE_HZ'])
    x = np.concatenate([np.repeat(x[0], ns), x]); y = np.concatenate([np.repeat(y[0], ns), y])
    vx = np.gradient(x) * CFG['RATE_HZ']; vy = np.gradient(y) * CFG['RATE_HZ']
    # 屏幕系 → 体坐标：w_su = -vx（绕屏幕上轴），w_sr = vy（绕屏幕右轴）
    phi = math.radians(roll_deg)
    ur, uu = math.sin(phi), math.cos(phi)          # 屏幕上方向在体坐标 (right, up) 中
    rr, ru = uu, -ur
    w_su, w_sr = -vx, vy
    wr = w_su * ur + w_sr * rr                     # 求逆（正交）
    wu = w_su * uu + w_sr * ru
    n = len(x)
    t = np.arange(n) * (1000 / CFG['RATE_HZ'])
    ax = np.full(n, ur); az = np.full(n, uu); ay = np.zeros(n)   # 重力方向（静止时）
    gx = wr + rng.normal(0, noise, n) + 0.8; gz = wu + rng.normal(0, noise, n) - 0.5; gy = rng.normal(0, noise, n)
    acc_noise = lambda: rng.normal(0, 0.02, n)
    return np.stack([t, ax + acc_noise(), ay + acc_noise(), az + acc_noise(), gx, gy, gz], 1)

def app_template(name):  # APP 画板模板：标准形状，从默认起点画
    return normalize(resample(*shape(name).T)[0])

def demo(name, rng, **kw):  # "同一个人"的示范：自然小波动
    p = shape(name, start=kw.get('start', 0.0), aspect=rng.uniform(0.9, 1.1))
    p = p * rng.uniform(0.85, 1.15) @ rot2(rng.uniform(-5, 5))
    return trajectory(to_imu(p, rng.uniform(0.7, 1.2), roll_deg=rng.uniform(-10, 10), rng=rng))

def rot2(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, s], [-s, c]])

VARIANTS = {
    'T-01 大小 0.5×': dict(scale=0.5), 'T-01 大小 2×': dict(scale=2.0),
    'T-02 快 0.35 s': dict(dur=0.35), 'T-02 慢 1.8 s': dict(dur=1.8),
    'T-03 倾斜 +20°': dict(rot=20), 'T-03 倾斜 -20°': dict(rot=-20),
    'T-03 握持横滚 ±30°': dict(roll=30),
    'T-04 椭圆 / 拉宽 0.7': dict(aspect=0.7), 'T-04 不闭合缺口': dict(gap=0.9), 'T-04 拐角画圆': dict(round=True),
    'T-05 手抖': dict(noise=6.0), 'T-05 中途停顿 0.2 s': dict(pause=(0.5, 0.2)),
    'T-06 起笔点不同': dict(start='rand'),
}

def variant_sample(name, v, rng):
    start = rng.uniform(0, 2 * math.pi) if v.get('start') == 'rand' else 0.0
    p = shape(name, start=start, gap=v.get('gap', 0.0) if name.startswith('circle') else 0.0, aspect=v.get('aspect', 1.0) * rng.uniform(0.95, 1.05))
    if v.get('round'): p = corner_round(p)
    p = p * v.get('scale', 1.0) * rng.uniform(0.9, 1.1) @ rot2(v.get('rot', 0) + rng.uniform(-3, 3))
    roll = v.get('roll', 0) * rng.choice([-1, 1]) + rng.uniform(-5, 5)
    return trajectory(to_imu(p, v.get('dur', rng.uniform(0.6, 1.2)), roll_deg=roll, noise=v.get('noise', 1.2), pause=v.get('pause'), rng=rng))

def synth(per=12, seed=1):
    np.random.seed(seed)
    rng = np.random.default_rng(seed)
    names = ['circle_cw', 'circle_ccw', 'Z', 'triangle', 'check', 'swipe_lr', 'swipe_ud', 'N']
    lib = {}
    print('训练：每个手势 5 次示范 + APP 画图模板')
    for gid, nm in enumerate(names):
        tpl = app_template(nm)
        demos = []
        while len(demos) < 5:
            d = demo(nm, rng)
            if d is None: continue
            r, dd = demo_check(d, tpl)
            if r != 'ok': print(f'  ! {nm} 示范被拦：{r} {dd:.2f}'); continue
            demos.append(d)
        rec, conf = train(gid, demos, tpl, lib)
        lib[gid] = rec
        print(f'  {gid} {nm:11s} thr={rec["thr"]:.3f} closed={rec["closed"]} 冲突={[names[c] for c in conf]}')
    print(f'\n测试：每种变化 × 每个手势 {per} 次（§3.4a）')
    tot_ok = tot = 0
    for vn, v in VARIANTS.items():
        ok = n = rej = wrong = 0
        for gid, nm in enumerate(names):
            if vn.startswith('T-06') and nm not in ('circle_cw', 'circle_ccw', 'triangle'): continue
            if 'gap' in v and not nm.startswith('circle'): continue
            for _ in range(per):
                q = variant_sample(nm, v, rng)
                n += 1
                if q is None: rej += 1; continue
                g, why, d = recognize(q, lib)
                if why == 'ok' and g == gid: ok += 1
                elif why == 'ok': wrong += 1
                else: rej += 1
        tot_ok += ok; tot += n
        print(f'  {vn:22s} 正确 {ok:3d}/{n:3d} = {ok / n * 100:5.1f}%   拒识 {rej:3d}   认错 {wrong:3d}')
    print(f'  {"合计":22s} {tot_ok}/{tot} = {tot_ok / tot * 100:.1f}%')
    # T-07 顺逆时针互认
    cw_as_ccw = sum(1 for _ in range(per * 2) if (lambda q: q is not None and recognize(q, lib)[:2] == (1, 'ok'))(variant_sample('circle_cw', {}, rng)))
    ccw_as_cw = sum(1 for _ in range(per * 2) if (lambda q: q is not None and recognize(q, lib)[:2] == (0, 'ok'))(variant_sample('circle_ccw', {}, rng)))
    print(f'  T-07 顺时针认成逆时针 {cw_as_ccw}/{per * 2}，逆时针认成顺时针 {ccw_as_cw}/{per * 2}')
    # 陌生动作误触发（NFR2-002）：用户比划了没学过的手势
    rng2 = np.random.default_rng(seed + 100)
    unknown = unknown_shapes()
    fa = m = 0; hits = {}
    for nm, path in unknown.items():
        for _ in range(per * 2):
            p = path * rng2.uniform(0.7, 1.4) @ rot2(rng2.uniform(-15, 15))
            q = trajectory(to_imu(p, rng2.uniform(0.6, 1.6), roll_deg=rng2.uniform(-20, 20), rng=rng2))
            if q is None: continue
            m += 1
            g, why, d = recognize(q, lib)
            if why == 'ok': fa += 1; hits[nm] = hits.get(nm, 0) + 1
    print(f'  陌生手势误触发（库里没有的形状）{fa}/{m} = {fa / m * 100:.2f}%（目标 ≤ 0.5%）{hits if hits else ""}')
    fa = m = 0
    for _ in range(per * 30):                     # 平滑随机曲线（随手乱写）
        k = rng2.integers(5, 9)
        q = trajectory(to_imu(smooth_curve(rng2.uniform(-25, 25, (k, 2))), rng2.uniform(0.6, 1.8), rng=rng2))
        if q is None: continue
        m += 1
        if recognize(q, lib)[1] == 'ok': fa += 1
    print(f'  随手乱写误触发 {fa}/{m} = {fa / m * 100:.2f}%（目标 ≤ 0.5%）')
    fa = m = 0
    for _ in range(per * 20):                     # 参考：完全随机 3–6 点折线（部分本身就像直线 / 对勾，按容差应接受）
        k = rng2.integers(3, 7)
        q = trajectory(to_imu(dense(rng2.uniform(-25, 25, (k, 2))), rng2.uniform(0.5, 1.5), rng=rng2))
        if q is None: continue
        m += 1
        if recognize(q, lib)[1] == 'ok': fa += 1
    print(f'  （参考）随机折线被接受 {fa}/{m} = {fa / m * 100:.2f}%：多为接近直线 / 对勾的笔画')

def smooth_curve(pts, per=30):
    p = dense(pts, per)
    return corner_round(corner_round(p, 0.3), 0.3)

def unknown_shapes():
    th = np.linspace(0, 2 * math.pi, 150)
    star = [[0, 22], [13, -18], [-21, 7], [21, 7], [-13, -18], [0, 22]]
    return {
        'M': dense(np.array([[-18, -18], [-18, 18], [0, 0], [18, 18], [18, -18]], float)),
        'W': dense(np.array([[-20, 18], [-10, -18], [0, 8], [10, -18], [20, 18]], float)),
        'S': shape('S'),
        'star': dense(np.array(star, float)),
        'spiral': np.stack([np.linspace(4, 22, 150) * np.cos(th * 1.8), np.linspace(4, 22, 150) * np.sin(th * 1.8)], 1),
        'eight': np.stack([18 * np.sin(th), 22 * np.sin(th) * np.cos(th)], 1),
        'question': np.vstack([np.stack([12 * np.cos(np.linspace(math.pi, -math.pi / 2, 60)), 10 + 10 * np.sin(np.linspace(math.pi, -math.pi / 2, 60))], 1), dense(np.array([[0, 0], [0, -20]], float))]),
        'L': dense(np.array([[-12, 20], [-12, -18], [16, -18]], float)),
        'arrow_up': dense(np.array([[-15, 0], [0, 20], [15, 0]], float)),
    }

def load_csv(fn):
    a = np.loadtxt(fn, delimiter=',', skiprows=1)
    return a

def evaluate(root):
    lib, tests = {}, []
    for gid, d in enumerate(sorted(x for x in os.listdir(root) if os.path.isdir(os.path.join(root, x)))):
        files = sorted(glob.glob(os.path.join(root, d, '*.csv')))
        trs = [t for t in (trajectory(load_csv(f)) for f in files) if t is not None]
        if len(trs) < 6: print(f'  {d}: 样本不足（{len(trs)}）'); continue
        rec, conf = train(gid, trs[:5], None, lib)
        lib[gid] = rec | {'name': d}
        tests += [(gid, t) for t in trs[5:]]
        print(f'  {gid} {d:12s} thr={rec["thr"]:.3f} closed={rec["closed"]} 测试 {len(trs) - 5} 个 冲突={conf}')
    ok = sum(1 for g, t in tests if recognize(t, lib)[:2] == (g, 'ok'))
    print(f'正确率 {ok}/{len(tests)} = {ok / max(1, len(tests)) * 100:.1f}%（目标 ≥ 95%）')

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'synth': synth(int(sys.argv[2]) if len(sys.argv) > 2 else 12)
    elif len(sys.argv) > 2 and sys.argv[1] == 'eval': evaluate(sys.argv[2])
    else: print(__doc__)
