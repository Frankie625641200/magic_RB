import sys, zipfile, numpy as np
from stl import load
z = zipfile.ZipFile('shell_raw.bin')
T = {k: next(load(z.read(n)) for n in z.namelist() if k in n) for k in ('_T', '_B')}
def zs(t, x, y):
    out = []
    for a, b, c in t:
        d = (b[1]-c[1])*(a[0]-c[0]) + (c[0]-b[0])*(a[1]-c[1])
        if abs(d) < 1e-12: continue
        l1 = ((b[1]-c[1])*(x-c[0]) + (c[0]-b[0])*(y-c[1])) / d; l2 = ((c[1]-a[1])*(x-c[0]) + (a[0]-c[0])*(y-c[1])) / d; l3 = 1-l1-l2
        if min(l1, l2, l3) >= -1e-9: out.append(round(l1*a[2]+l2*b[2]+l3*c[2], 2))
    return sorted(set(out))
for k, x, y in [(a.split(',')[0], float(a.split(',')[1]), float(a.split(',')[2])) for a in sys.argv[1:]]:
    print(k, x, y, zs(T[k], x, y))
