import sys, zipfile, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from stl import load
z = zipfile.ZipFile(sys.argv[1]); out = sys.argv[2]
parts = {n: load(z.read(n)) for n in z.namelist()}
views = [('top shell from below', '_T', (-60, -60)), ('top shell from above', '_T', (50, -60)),
         ('bottom shell from above', '_B', (50, -60)), ('bottom shell side -Y', '_B', (10, -90))]
fig = plt.figure(figsize=(16, 10))
light = np.array([0.3, -0.5, 0.8]); light /= np.linalg.norm(light)
for k, (title, key, (el, az)) in enumerate(views):
    t = next(v for n, v in parts.items() if key in n)
    ax = fig.add_subplot(2, 2, k + 1, projection='3d')
    nrm = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); nrm /= (np.linalg.norm(nrm, axis=1)[:, None] + 1e-12)
    sh = 0.35 + 0.65 * np.abs(nrm @ light)
    pc = Poly3DCollection(t, facecolors=np.c_[sh * 0.55, sh * 0.7, sh * 0.9, np.ones(len(t))], edgecolors='none')
    ax.add_collection3d(pc)
    ax.set_xlim(-4, 66); ax.set_ylim(-20, 50); ax.set_zlim(-25, 45)
    ax.view_init(el, az); ax.set_title(title); ax.set_box_aspect((1, 1, 1))
plt.tight_layout(); plt.savefig(out, dpi=80)
