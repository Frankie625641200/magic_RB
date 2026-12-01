# 壁厚检查：每个三角面中心沿内法线打射线，到对面第一个面的距离即局部壁厚；列出 < LIMIT 的区域（按 5 mm 网格归并）
# 用法："C:/Program Files/FreeCAD 1.1/bin/python.exe" 壁厚检查.py <打印文件目录或 stl 文件> [LIMIT]
import sys; sys.path += ["C:/Program Files/FreeCAD 1.1/bin", "C:/Program Files/FreeCAD 1.1/lib"]; import FreeCAD
import Mesh, glob, os, numpy as np
src = sys.argv[1]
LIMIT = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
files = [src] if src.lower().endswith('.stl') else sorted(glob.glob(os.path.join(src, '0*.stl')))

def thickness(m):
    pts, tri = m.Topology
    P = np.array([(p.x, p.y, p.z) for p in pts]); T = np.array(tri)
    A, B, C = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    E1, E2 = B - A, C - A
    N = np.cross(E1, E2); area = np.linalg.norm(N, axis=1) / 2
    N /= np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]
    O = (A + B + C) / 3; D = -N                                   # 内法线方向
    out = np.full(len(T), np.inf)
    for s in range(0, len(T), 200):                                # Möller–Trumbore，分块对全部三角形求交
        o, d = O[s:s + 200, None, :], D[s:s + 200, None, :]
        p = np.cross(d, E2[None]); det = np.einsum('rnk,nk->rn', p, E1)
        ok = np.abs(det) > 1e-12; inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
        tv = o - A[None]; u = np.einsum('rnk,rnk->rn', tv, p) * inv
        q = np.cross(tv, E1[None]); v = np.einsum('rnk,rnk->rn', d, q) * inv
        t = np.einsum('nk,rnk->rn', E2, q) * inv
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-4)
        out[s:s + 200] = np.where(hit, t, np.inf).min(axis=1)
    return O, out, area

for f in files:
    m = Mesh.Mesh(f)
    O, th, area = thickness(m)
    sel = th < LIMIT
    print(f'{os.path.basename(f)}  {len(th)} 面  最薄 {th.min():.2f} mm  薄于 {LIMIT} mm: {sel.sum()} 面 / {area[sel].sum():.1f} mm2')
    keys = np.round(O / 5).astype(int)
    cl = {}
    for i in np.argsort(th):
        if th[i] >= LIMIT: break
        key = tuple(keys[i])
        if key not in cl: cl[key] = (round(float(th[i]), 2), tuple(np.round(O[i], 1).tolist()), round(float(area[sel & np.all(keys == key, axis=1)].sum()), 2))
    for k, (d, c, a) in sorted(cl.items(), key=lambda kv: kv[1][0])[:40]: print(f'   厚 {d:<5} @ {c}  面积 {a} mm2')
