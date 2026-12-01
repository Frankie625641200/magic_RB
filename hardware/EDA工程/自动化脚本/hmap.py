import sys, zipfile, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from stl import load
z = zipfile.ZipFile(sys.argv[1]); out = sys.argv[2]; res = 0.2
xs = np.arange(-4, 66, res); ys = np.arange(-4, 30, res); X, Y = np.meshgrid(xs, ys)
fig, axs = plt.subplots(2, 2, figsize=(16, 9))
for col, key in enumerate(['_T', '_B']):
    t = next(load(z.read(n)) for n in z.namelist() if key in n)
    zmax = np.full(X.shape, np.nan); zmin = np.full(X.shape, np.nan)
    for a, b, c in t:
        x0, x1 = min(a[0], b[0], c[0]), max(a[0], b[0], c[0]); y0, y1 = min(a[1], b[1], c[1]), max(a[1], b[1], c[1])
        i0, i1 = np.searchsorted(xs, x0), np.searchsorted(xs, x1); j0, j1 = np.searchsorted(ys, y0), np.searchsorted(ys, y1)
        if i1 <= i0 or j1 <= j0: continue
        px, py = X[j0:j1, i0:i1], Y[j0:j1, i0:i1]
        d = (b[1]-c[1])*(a[0]-c[0]) + (c[0]-b[0])*(a[1]-c[1])
        if abs(d) < 1e-12: continue
        l1 = ((b[1]-c[1])*(px-c[0]) + (c[0]-b[0])*(py-c[1])) / d; l2 = ((c[1]-a[1])*(px-c[0]) + (a[0]-c[0])*(py-c[1])) / d; l3 = 1-l1-l2
        m = (l1 >= 0) & (l2 >= 0) & (l3 >= 0); zz = l1*a[2] + l2*b[2] + l3*c[2]
        sub = zmax[j0:j1, i0:i1]; sub[m] = np.fmax(sub[m], zz[m])
        sub = zmin[j0:j1, i0:i1]; sub[m] = np.fmin(sub[m], zz[m])
    for row, (arr, nm) in enumerate([(zmax, 'top surface z'), (zmin, 'underside z')]):
        ax = axs[row, col]; im = ax.imshow(arr, origin='lower', extent=[xs[0], xs[-1], ys[0], ys[-1]], cmap='viridis')
        ax.add_patch(plt.Rectangle((0, 0), 62, 26, fill=False, ec='r', lw=1)); ax.set_title(f'{key} {nm}'); plt.colorbar(im, ax=ax)
plt.tight_layout(); plt.savefig(out, dpi=70)
