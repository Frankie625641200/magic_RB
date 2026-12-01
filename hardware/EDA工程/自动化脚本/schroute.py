"""Schematic re-layout + orthogonal wire router for magic_RB.
usage: python schroute.py <page> [png]   -> writes route_<page>.json (+ preview png)
Coordinates: EDA schematic units (0.01in), y up. Grid 5.
"""
import json, sys, os, heapq, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from design import SPEC, DEV, GND_NETS

HERE = os.path.dirname(os.path.abspath(__file__))
G = 5
GEO = json.load(open(os.path.join(HERE, 'geo.json'), encoding='utf-8'))['result']

# ---------------- new placement: ref -> (x, y, create_rotation) ----------------
LAYOUT = {
 'P1_Power': {
  'J4': (90, 620, 180), 'C1': (150, 560, 90), 'C16': (190, 560, 90),
  'R4': (220, 590, 90), 'R3': (225, 500, 90),
  'U2': (330, 560, 0), 'C6': (460, 600, 270),
  'J2': (90, 460, 180), 'NTC1': (150, 400, 90), 'C8': (190, 400, 90),
  'R13': (240, 400, 90), 'R14': (240, 320, 90), 'C23': (300, 320, 90), 'R24': (110, 330, 90),
  'U3': (830, 560, 0), 'L1': (935, 545, 90),
  'C2': (940, 660, 90), 'C7': (980, 660, 270), 'C17': (1020, 660, 90),
  'C14': (690, 620, 90),
  'C3': (600, 450, 90), 'C4': (640, 450, 90), 'C5': (680, 450, 90),
  'R5': (730, 450, 90), 'R6': (730, 370, 90),
 },
 'P2_MCU': {
  'U1': (600, 450, 0),
  'C9': (250, 620, 90), 'C12': (290, 620, 90), 'C13': (330, 620, 90),
  'R7': (250, 520, 90), 'C11': (300, 470, 90), 'SW3': (350, 470, 90),
  'R15': (440, 340, 180), 'R16': (440, 300, 180),
  'D1': (260, 320, 0), 'C19': (360, 230, 90),
  'TP1': (80, 400, 180), 'TP2': (80, 340, 180), 'TP3': (80, 280, 180), 'TP4': (80, 220, 180),
  'SW2': (760, 360, 90),
  'J10': (1000, 500, 0), 'D4': (250, 160, 0), 'R22': (880, 330, 90), 'R23': (930, 330, 90),
  'TP5': (820, 620, 0), 'TP6': (820, 580, 0),
 },
 'P3_IMU_IO': {
  'J3': (100, 620, 180), 'C10': (220, 560, 90), 'C15': (260, 560, 90),
  'SW1': (520, 620, 0), 'C18': (420, 590, 90),
  'LED1': (150, 380, 0), 'R8': (280, 410, 180), 'R9': (280, 380, 180), 'R10': (280, 350, 180),
  'R11': (560, 380, 0), 'Q1': (720, 380, 0), 'R12': (640, 320, 90),
  'D3': (850, 480, 90), 'J5': (1000, 450, 0), 'M1': (880, 600, 0),
  'Q3': (360, 230, 0), 'R25': (300, 230, 90), 'Q4': (520, 210, 0), 'R26': (460, 170, 90),
 },
 'P4_IR': {
  'R17': (450, 450, 0), 'Q2': (580, 450, 0), 'R18': (520, 390, 90),
  'C20': (680, 580, 90), 'J8': (800, 470, 0),
 },
 'FRONT_P1': {
  'J9': (150, 450, 180),
  'R19': (400, 640, 90), 'LED2': (400, 560, 270), 'R20': (480, 640, 90), 'LED3': (480, 560, 270),
  'R21': (360, 330, 0), 'C21': (440, 300, 90), 'C22': (480, 300, 90), 'U4': (640, 330, 0),
 },
 'TAIL_P1': {
  'J1': (520, 450, 0), 'R1': (380, 440, 90), 'R2': (330, 380, 90),
  'D2': (260, 520, 90), 'J6': (160, 450, 180),
 },
}

AREA = (20, 20, 1150, 715)          # usable routing area (title notes above 715)
TITLE = (590, 0, 1170, 195)          # title block keep-out

def rot0_pins(ref):
    """pins normalised to create-rotation 0 from the live geometry dump."""
    g = GEO[ref]
    R = g['rot'] % 360   # reported CCW
    out = []
    for num, x, y, d, ln in g['pins']:
        # current = rotCCW(rot0, R) -> rot0 = rotCW(current, R)
        a = math.radians(R)
        x0 = x * math.cos(a) + y * math.sin(a)
        y0 = -x * math.sin(a) + y * math.cos(a)
        out.append((num, round(x0), round(y0), (d - R) % 360, ln))
    return out

def place_pins(ref, x, y, a):
    pins = []
    t = math.radians(a)   # create arg a = clockwise
    for num, px, py, d, ln in rot0_pins(ref):
        rx = px * math.cos(t) + py * math.sin(t)
        ry = -px * math.sin(t) + py * math.cos(t)
        pins.append(dict(num=num, x=x + round(rx), y=y + round(ry), d=(d - a) % 360, ln=ln))
    return pins

DV = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}

def build(page):
    lay = LAYOUT[page]
    spec = {p['ref']: p for p in SPEC[page]}
    comps = {}
    for ref, (x, y, a) in lay.items():
        pins = place_pins(ref, x, y, a)
        for p in pins:
            p['net'] = spec[ref]['nets'].get(p['num'])
        comps[ref] = dict(x=x, y=y, a=a, pins=pins)
    return comps

class Router:
    def __init__(self, comps, page_nets_other_pages):
        self.blocked = set()
        self.occ = {}       # cell -> {net: set('H'/'V')}
        self.nodes = {}     # cell -> net (pins ends, bends, path ends)
        self.comps = comps
        self.wires = []     # (net, [pts])
        self.flags = []     # (kind, net, x, y, rot)
        self.labels = {}    # net -> True if a named wire exists
        self.labpos = {}
        self.fail = []
        self.front = {}
        x0, y0, x1, y1 = AREA
        self.bx = (x0 // G, x1 // G); self.by = (y0 // G, y1 // G)
        tx0, ty0, tx1, ty1 = TITLE
        for cx in range(tx0 // G, tx1 // G + 1):
            for cy in range(ty0 // G, ty1 // G + 1):
                self.blocked.add((cx, cy))
        for ref, c in comps.items():
            inner = []
            for p in c['pins']:
                dx, dy = DV[p['d']]
                ix, iy = p['x'] - dx * p['ln'], p['y'] - dy * p['ln']
                inner.append((ix, iy))
                # pin body segment blocked (except outer end)
                for k in range(0, p['ln'] // G):
                    self.blocked.add(((ix + dx * k * G) // G, (iy + dy * k * G) // G))
                self.nodes[(p['x'] // G, p['y'] // G)] = p['net'] or ('NC', ref, p['num'])
            xs = [q[0] for q in inner]; ys = [q[1] for q in inner]
            px = 10 if max(xs) - min(xs) < 10 else 5
            py = 10 if max(ys) - min(ys) < 10 else 5
            if len(inner) == 1:
                px = py = 12
            for cx in range((min(xs) - px) // G, (max(xs) + px) // G + 1):
                for cy in range((min(ys) - py) // G, (max(ys) + py) // G + 1):
                    self.blocked.add((cx, cy))
            for p in c['pins']:
                dx, dy = DV[p['d']]
                for k in range(0, 3):
                    self.blocked.discard(((p['x'] + dx * k * G) // G, (p['y'] + dy * k * G) // G))
                    if k:
                        self.front[((p['x'] + dx * k * G) // G, (p['y'] + dy * k * G) // G)] = p['net'] or 'NC'

    def free_for(self, cell, net):
        return cell not in self.blocked and self.bx[0] <= cell[0] <= self.bx[1] and self.by[0] <= cell[1] <= self.by[1]

    def reserve_box(self, x, y, d, length=18, half=4):
        dx, dy = DV[d]
        for k in range(0, length + 1, G):
            for s in range(-half, half + 1, G):
                cx = x + dx * k + (s if dx == 0 else 0)
                cy = y + dy * k + (s if dy == 0 else 0)
                self.blocked.add((cx // G, cy // G))

    def stub(self, p, length, net):
        dx, dy = DV[p['d']]
        x1, y1 = p['x'] + dx * length, p['y'] + dy * length
        for k in range(0, length // G + 1):
            c = ((p['x'] + dx * k * G) // G, (p['y'] + dy * k * G) // G)
            self.occ.setdefault(c, {}).setdefault(net, set()).add('H' if dx else 'V')
        self.nodes[(x1 // G, y1 // G)] = net
        return x1, y1

    def add_gnd(self, p):
        x1, y1 = self.stub(p, 10, 'GND')
        self.wires.append(('GND', [(p['x'], p['y']), (x1, y1)]))
        rot = {270: 0, 90: 180, 180: 270, 0: 90}[p['d']]
        self.flags.append(('Ground', 'GND', x1, y1, rot))
        if p['d'] in (90, 270):
            self.reserve_box(x1, y1, p['d'], length=25, half=12)
        else:
            self.reserve_box(x1, y1, p['d'], length=20, half=4)

    def add_label_stub(self, p, net):
        x1, y1 = self.stub(p, 40, net)
        self.wires.append((net, [(p['x'], p['y']), (x1, y1)]))
        self.labels[net] = True
        tw = 4.6 * len(net)
        if p['d'] == 180:   lab = (x1, y1 + 2, 0)
        elif p['d'] == 0:   lab = (x1 - tw, y1 + 2, 0)
        elif p['d'] == 270: lab = (x1 - 2, y1, 90)
        else:               lab = (x1 - 2, y1 - tw, 90)
        self.labpos[net] = lab
        dx, dy = DV[p['d']]
        # reserve label text area beyond stub
        for k in range(0, 30, G):
            for s in (-5, 0, 5):
                cx = x1 + dx * k + (s if dx == 0 else 0)
                cy = y1 + dy * k + (s if dy == 0 else 0)
                if dx == 0:  # vertical stub: text is rotated, keep narrow
                    if k > 45: break
                self.blocked.add((cx // G, cy // G))

    def astar(self, net, src, tree):
        """src: pin dict. tree: set of cells of this net. returns list of cells."""
        s = (src['x'] // G, src['y'] // G)
        sd = DV[src['d']]
        start = (s, sd, False)
        pq = [(0, 0, start, None)]
        came = {}
        best = {start: 0}
        tx = [c for c in tree]
        def h(c):
            return min(abs(c[0] - t[0]) + abs(c[1] - t[1]) for t in tx) if len(tx) < 60 else 0
        while pq:
            f, g, st, prev = heapq.heappop(pq)
            if st in came:
                continue
            came[st] = prev
            cell, d, must = st
            if cell in tree and cell != s:
                path = [st]
                while came[path[-1]] is not None:
                    path.append(came[path[-1]])
                return [p[0] for p in reversed(path)]
            for nd in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if nd == (-d[0], -d[1]):
                    continue
                if cell == s and nd != sd:
                    continue
                if must and nd != d:
                    continue
                nc = (cell[0] + nd[0], cell[1] + nd[1])
                ori = 'H' if nd[0] else 'V'
                cost = 1 + (8 if nd != d and cell != s else 0)
                nmust = False
                if nc in tree:
                    # arriving on own net: must not be parallel overlap; pins need correct approach
                    if self.nodes.get(nc) == net and self.is_pin_end(nc):
                        pd = self.pin_dir(nc)
                        if (nd[0], nd[1]) != (-pd[0], -pd[1]):
                            continue
                    elif ori in self.occ.get(nc, {}).get(net, set()):
                        continue
                    ns = (nc, nd, False)
                    if ns not in best or g + cost < best[ns]:
                        best[ns] = g + cost
                        heapq.heappush(pq, (g + cost, g + cost, ns, st))
                    continue
                if not self.free_for(nc, net):
                    continue
                if nc in self.nodes:   # other net's node / pin end
                    continue
                if self.front.get(nc, net) != net:
                    continue
                o = self.occ.get(nc)
                if o:
                    if any(ori in v or True for k, v in o.items() if k != net and ori in v):
                        continue
                    if any(k != net for k in o):
                        cost += 12
                        nmust = True
                ns = (nc, nd, nmust)
                ng = g + cost
                if ns not in best or ng < best[ns]:
                    best[ns] = ng
                    heapq.heappush(pq, (ng + h(nc), ng, ns, st))
        return None

    def is_pin_end(self, cell):
        for c in self.comps.values():
            for p in c['pins']:
                if (p['x'] // G, p['y'] // G) == cell:
                    return True
        return False

    def pin_dir(self, cell):
        for c in self.comps.values():
            for p in c['pins']:
                if (p['x'] // G, p['y'] // G) == cell:
                    return DV[p['d']]

    def commit(self, net, cells):
        pts = []
        for i, c in enumerate(cells):
            if i == 0 or i == len(cells) - 1:
                pts.append(c); continue
            a, b = cells[i - 1], cells[i + 1]
            if (c[0] - a[0], c[1] - a[1]) != (b[0] - c[0], b[1] - c[1]):
                pts.append(c)
        for i in range(len(cells)):
            c = cells[i]
            if i > 0:
                ori = 'H' if cells[i][0] != cells[i - 1][0] else 'V'
                self.occ.setdefault(c, {}).setdefault(net, set()).add(ori)
                self.occ.setdefault(cells[i - 1], {}).setdefault(net, set()).add(ori)
        for p in pts:
            self.nodes[p] = net
        self.wires.append((net, [(p[0] * G, p[1] * G) for p in pts]))
        return set(cells)

    def route_net(self, net, pins):
        # start from pin nearest centroid
        cx = sum(p['x'] for p in pins) / len(pins); cy = sum(p['y'] for p in pins) / len(pins)
        pins = sorted(pins, key=lambda p: abs(p['x'] - cx) + abs(p['y'] - cy))
        tree = {(pins[0]['x'] // G, pins[0]['y'] // G)}
        rest = pins[1:]
        while rest:
            rest.sort(key=lambda p: min(abs(p['x'] // G - t[0]) + abs(p['y'] // G - t[1]) for t in tree))
            p = rest.pop(0)
            path = self.astar(net, p, tree)
            if not path:
                self.fail.append((net, p))
                continue
            tree |= self.commit(net, path)

def run(page, png=None):
    comps = build(page)
    other = set()
    for pg, parts in SPEC.items():
        if pg != page:
            for q in parts:
                other |= set(q['nets'].values())
    r = Router(comps, other)
    nets = {}
    for ref, c in comps.items():
        for p in c['pins']:
            n = p['net']
            if not n or n == 'NC':
                continue
            if n in GND_NETS:
                r.add_gnd(p)
            else:
                nets.setdefault(n, []).append(p)
    # single-pin nets -> label stub first (reserve space)
    for n, ps in nets.items():
        if len(ps) == 1:
            r.add_label_stub(ps[0], n)
    order = sorted([n for n in nets if len(nets[n]) > 1],
                   key=lambda n: (max(p['x'] for p in nets[n]) - min(p['x'] for p in nets[n]) + max(p['y'] for p in nets[n]) - min(p['y'] for p in nets[n])))
    for n in order:
        r.route_net(n, nets[n])
    # name: first wire of each multi-pin net gets the label
    out_w = []
    named = set(r.labels)
    for net, pts in r.wires:
        nm = None
        if net not in GND_NETS and net not in named:
            nm = net; named.add(net)
        elif net in r.labels and len(pts) == 2 and net in [n for n, ps in nets.items() if len(ps) == 1]:
            nm = net
        out_w.append(dict(net=net, name=nm, pts=pts, lab=r.labpos.get(nm) if nm and len(pts) == 2 else None))
    res = dict(page=page, comps={k: dict(x=v['x'], y=v['y'], a=v['a']) for k, v in comps.items()},
               wires=out_w, flags=r.flags, fail=[(n, p['num'], p['x'], p['y']) for n, p in r.fail])
    json.dump(res, open(os.path.join(HERE, f'route_{page}.json'), 'w', encoding='utf-8'), indent=1)
    print(page, 'wires', len(out_w), 'flags', len(r.flags), 'FAIL', res['fail'])
    if png:
        preview(comps, out_w, r.flags, png)

def preview(comps, wires, flags, png):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import zlib
    fig, ax = plt.subplots(figsize=(17, 12))
    ax.add_patch(plt.Rectangle((0, 0), 1170, 825, fill=False, color='r'))
    ax.add_patch(plt.Rectangle(TITLE[:2], TITLE[2] - TITLE[0], TITLE[3] - TITLE[1], color='#f5d0d0'))
    for ref, c in comps.items():
        xs = [p['x'] for p in c['pins']]; ys = [p['y'] for p in c['pins']]
        ax.text(c['x'], c['y'], ref, fontsize=7, ha='center', va='center', color='k', weight='bold')
        for p in c['pins']:
            dx, dy = DV[p['d']]
            ax.plot([p['x'], p['x'] - dx * p['ln']], [p['y'], p['y'] - dy * p['ln']], color='gray', lw=1)
    for w in wires:
        col = '#%06x' % (zlib.crc32(w['net'].encode()) & 0x7f7f7f)
        xs = [p[0] for p in w['pts']]; ys = [p[1] for p in w['pts']]
        ax.plot(xs, ys, color=col, lw=1.4)
        if w['name']:
            ax.text(xs[-1], ys[-1] + 3, w['name'], fontsize=6, color=col)
    for k, n, x, y, rr in flags:
        ax.plot([x], [y], marker='v' if k == 'Ground' else '^', color='g', ms=5)
    ax.set_aspect('equal'); ax.set_xlim(0, 1170); ax.set_ylim(0, 825)
    fig.tight_layout(); fig.savefig(png, dpi=80)

if __name__ == '__main__':
    run(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
