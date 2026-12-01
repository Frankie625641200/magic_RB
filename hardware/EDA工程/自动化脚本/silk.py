"""Silkscreen placement for magic_RB boards.
usage: python silk.py <board> dumpjs|place
 dumpjs: JS that parks designators off-board and dumps clean footprint bboxes
 place : reads silkbb_<board>.json, writes silkapply_<board>.js
Units: mil (EDA PCB API). y up.
"""
import json, sys, os, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.stdout.reconfigure(encoding='utf-8')
board, step = sys.argv[1], sys.argv[2]
DOC = {'main': 'c07abeb1409bf5e8', 'tail': '4b9b735499e91f1e', 'front': 'f013eea02b366610'}[board]
MM = 1 / 0.0254
SIZE = {'main': (62, 26), 'tail': (18, 26), 'front': (18, 11)}[board]

FS = 32          # designator / label font height (0.81 mm)
LW = 6           # stroke (0.15 mm)
GAP = 5          # silk-to-pad / text-to-text clearance

# function labels: (ref, pad number or None, text)
PIN_LABELS = {
    'main': {
        'J2': {'1': 'BAT+', '2': 'NTC', '3': 'GND'},
        'J3': {'1': '5V', '2': 'GND', '3': 'TX', '4': 'RX'},
        'J4': {'1': '5V', '2': 'GND'},
        'J5': {'1': 'M+', '2': 'M-'},
        'TP1': {'1': '5V'}, 'TP2': {'1': 'D-'}, 'TP3': {'1': 'D+'}, 'TP4': {'1': 'GND'}, 'TP5': {'1': 'TX0'}, 'TP6': {'1': 'RX0'},
    },
    'tail': {'J6': {'1': '5V', '2': 'GND'}},
    'front': {},
}[board]
COMP_LABELS = {
    'main': {'SW1': 'CAPTURE', 'SW2': 'BOOT', 'J3': 'IMU', 'J2': 'BATTERY', 'J8': 'IR>FRONT J9', 'J10': 'USB-C FLASH', 'J5': 'MOTOR'},
    'tail': {'J1': 'CHARGE ONLY', 'J6': 'TO MAIN J4'},
    'front': {'U4': 'RX', 'J9': 'TO MAIN J8'},
}[board]
LEGENDS = {   # 1 mm pitch connectors: one legend line along the pin row, ordered as seen from that side
    'main': {'J8': {'1': 'VS', '2': 'IRK', '3': 'G', '4': 'RXP', '5': 'RX'},
},
    'front': {'J9': {'1': 'VS', '2': 'IRK', '3': 'G', '4': 'RXP', '5': 'RX'}},
}.get(board, {})

def legend_for(c, s):
    m = LEGENDS[c['ref']]
    pads = sorted([p for p in c['pads'] if p['n'] in m], key=lambda p: p['x'])
    if s == 4:                      # bottom silk is read mirrored: visual left = larger x
        pads = pads[::-1]
    names = [m[p['n']] for p in pads]
    if pads[0]['n'] == '1':
        txt = '1>' + ' '.join(names)
    else:
        txt = ' '.join(names) + '<1'
    rows = [pad_rect(p) for p in pads]
    cx = (min(r[0] for r in rows) + max(r[2] for r in rows)) / 2
    return txt, cx, min(r[1] for r in rows), max(r[3] for r in rows)
TITLES = {
    'main': [('magic_RB MainBoard v0.4', 3, 40), ('<FRONT  ANT', 3, 36), ('magic_RB MB v0.4 BOT', 4, 32)],
    'tail': [('magic_RB Tail v0.3', 3, 32), ('USB-C 5V', 3, 32)],
    'front': [('IR v0.3', 3, 32), ('IR FRONT', 4, 32)],
}[board]
FIXED = {   # explicit spots (mm) for titles that need a meaningful position
    'main': {'<FRONT  ANT': (3.25, 13.0, 90)},
}.get(board, {})

if step == 'dumpjs':
    print(f"""
await eda.dmt_EditorControl.openDocument('{DOC}'); await new Promise(r=>setTimeout(r,1500));
const mine = (await eda.pcb_PrimitiveString.getAll()).map(s=>s.primitiveId);
if (mine.length) await eda.pcb_PrimitiveString.delete(mine);
const out={{comps:[], vias:[]}}; let i=0;
const comps = await eda.pcb_PrimitiveComponent.getAll();
for (const c of comps) {{
  const at = (await eda.pcb_PrimitiveAttribute.getAll(c.primitiveId)).find(a=>a.key==='Designator');
  if (at) await eda.pcb_PrimitiveAttribute.modify(at.primitiveId, {{x:-30000-i*500, y:-30000}});
  i++;
}}
for (const c of comps) {{
  const bb = await eda.pcb_Primitive.getPrimitivesBBox([c.primitiveId]);
  const pads = (await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId)||[]).map(p=>({{n:p.padNumber,x:p.x,y:p.y,layer:p.layer,pad:p.pad,rot:p.rotation}}));
  const at = (await eda.pcb_PrimitiveAttribute.getAll(c.primitiveId)).find(a=>a.key==='Designator');
  out.comps.push({{ref:c.designator,layer:c.layer,x:c.x,y:c.y,bb,pads,des:at?{{id:at.primitiveId,layer:at.layer}}:null}});
}}
out.vias=(await eda.pcb_PrimitiveVia.getAll()).map(v=>[v.x,v.y,v.diameter]);
return out;
""")
    sys.exit()

# ---------------- placement ----------------
D = json.load(open(os.path.join(HERE, f'silkbb_{board}.json'), encoding='utf-8'))['result']
W, H = SIZE[0] * MM, SIZE[1] * MM
EDGE = 5

def pad_rect(p):
    shp = p['pad']
    if not shp:
        return None
    if shp[0] == 'POLYGON' and isinstance(shp[1], list):
        nums = [v for v in shp[1] if isinstance(v, (int, float))]
        xs, ys = nums[0::2], nums[1::2]
        return (min(xs), min(ys), max(xs), max(ys))
    if shp[0] in ('RECT', 'ELLIPSE', 'OBLONG', 'OVAL'):
        w, h = shp[1], shp[2] if len(shp) > 2 else shp[1]
    else:
        w = h = 40
    r = (p.get('rot') or 0) % 180
    if 45 < r < 135:
        w, h = h, w
    return (p['x'] - w / 2, p['y'] - h / 2, p['x'] + w / 2, p['y'] + h / 2)

def side_of(layer):   # silk layer for a component layer
    return 3 if layer == 1 else 4

obst = {3: [], 4: []}          # rects that text must not touch
bodies = {3: [], 4: []}        # component bodies (soft obstacle)
for c in D['comps']:
    s = side_of(c['layer'])
    bb = c['bb']
    if bb:
        bodies[s].append((c['ref'], (bb['minX'], bb['minY'], bb['maxX'], bb['maxY'])))
    for p in c['pads']:
        r = pad_rect(p)
        if not r:
            continue
        if p['layer'] in (1, 12):
            obst[3].append(r)
        if p['layer'] in (2, 12):
            obst[4].append(r)
# vias are tented (solder mask covers them), silk may cross them

def text_rect(cx, cy, text, fs, rot):
    w = len(text) * 0.72 * fs + LW
    h = fs + LW
    if rot in (90, 270):
        w, h = h, w
    return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)

def hit(a, b, g=GAP):
    return not (a[2] + g <= b[0] or b[2] + g <= a[0] or a[3] + g <= b[1] or b[3] + g <= a[1])

placed = {3: [], 4: []}

def ok(rect, s, own=None, allow_own_body=False):
    if rect[0] < EDGE or rect[1] < EDGE or rect[2] > W - EDGE or rect[3] > H - EDGE:
        return False
    if any(hit(rect, o) for o in obst[s]):
        return False
    if any(hit(rect, o) for o in placed[s]):
        return False
    for ref, b in bodies[s]:
        if ref == own and allow_own_body:
            continue
        if hit(rect, b, 0):
            return False
    return True

def candidates(bb, text, fs):
    cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
    for extra in (0, 10, 25, 45, 70, 100):
        g = GAP + 2 + extra
        for rot in (0, 90):
            tw = text_rect(0, 0, text, fs, rot)
            hw, hh = (tw[2] - tw[0]) / 2, (tw[3] - tw[1]) / 2
            base = [(cx, bb[3] + g + hh), (cx, bb[1] - g - hh), (bb[0] - g - hw, cy), (bb[2] + g + hw, cy),
                    (bb[0] + hw, bb[3] + g + hh), (bb[2] - hw, bb[3] + g + hh),
                    (bb[0] + hw, bb[1] - g - hh), (bb[2] - hw, bb[1] - g - hh)]
            for sh in (0, 20, -20, 40, -40, 60, -60, 85, -85):
                for (x, y) in base:
                    yield (x + (sh if rot == 0 else 0), y + (sh if rot == 90 else 0), rot)

def place_text(bb, text, fs, s, own):
    for x, y, rot in candidates(bb, text, fs):
        r = text_rect(x, y, text, fs, rot)
        if ok(r, s, own):
            placed[s].append(r); return (x, y, rot, 'ok')
    # fallback: inside own body
    cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
    for rot in (0, 90):
        r = text_rect(cx, cy, text, fs, rot)
        if ok(r, s, own, allow_own_body=True):
            placed[s].append(r); return (cx, cy, rot, 'body')
    return None

ops = []
fails = []
FORCE_BOTTOM = {'main': ['C9', 'C12', 'C13', 'R7', 'C11']}.get(board, [])
for c in D['comps']:
    if c['ref'] in FORCE_BOTTOM and c['des']:
        x, y = c['x'], c['y']
        r = text_rect(x, y, c['ref'], 28, 90)
        placed[4].append(r)
        ops.append(dict(kind='des', id=c['des']['id'], text=c['ref'], layer=4, x=x, y=y, rot=90, fs=28, mode='bottom-under-part'))
# 1) pin labels first (they must sit next to their pin)
for ref, labs in PIN_LABELS.items():
    c = next(x for x in D['comps'] if x['ref'] == ref)
    s = side_of(c['layer'])
    bb = (c['bb']['minX'], c['bb']['minY'], c['bb']['maxX'], c['bb']['maxY'])
    for p in c['pads']:
        if p['n'] not in labs:
            continue
        t = labs[p['n']]
        pr = pad_rect(p)
        got = None
        # try right below / above the pad (rotated 90 for tight pitch), then beside
        for rot in (90, 0):
            tr = text_rect(0, 0, t, FS, rot)
            hw, hh = (tr[2] - tr[0]) / 2, (tr[3] - tr[1]) / 2
            for (x, y) in [(p['x'], bb[1] - GAP - 2 - hh), (p['x'], bb[3] + GAP + 2 + hh), (p['x'], pr[1] - GAP - 2 - hh), (p['x'], pr[3] + GAP + 2 + hh),
                           (pr[2] + GAP + 2 + hw, p['y']), (pr[0] - GAP - 2 - hw, p['y'])]:
                r = text_rect(x, y, t, FS, rot)
                if ok(r, s, ref, allow_own_body=True):
                    got = (x, y, rot); placed[s].append(r); break
            if got:
                break
        if got:
            ops.append(dict(kind='str', text=t, layer=s, x=got[0], y=got[1], rot=got[2], fs=FS))
        else:
            fails.append(f'{ref}.{p["n"]}:{t}')

# 1b) legends reserved first
LEG_DONE = set()
for c in D['comps']:
    if c['ref'] in LEGENDS and c['bb']:
        s_ = side_of(c['layer'])
        bb_ = (c['bb']['minX'], c['bb']['minY'], c['bb']['maxX'], c['bb']['maxY'])
        lt, lx, py0, py1 = legend_for(c, s_)
        th = FS + LW
        for y in (py0 - GAP - 2 - th / 2, py1 + GAP + 2 + th / 2, bb_[1] - GAP - 2 - th / 2, bb_[3] + GAP + 2 + th / 2):
            r = text_rect(lx, y, lt, FS, 0)
            if ok(r, s_, c['ref'], allow_own_body=True):
                placed[s_].append(r); ops.append(dict(kind='str', text=lt, layer=s_, x=lx, y=y, rot=0, fs=FS)); LEG_DONE.add(c['ref']); break
        else:
            fails.append('LEGEND:' + lt)

# 2) designators (bigger parts first so small ones fill gaps), plus component labels right after
order = sorted(D['comps'], key=lambda c: -((c['bb']['maxX'] - c['bb']['minX']) * (c['bb']['maxY'] - c['bb']['minY'])) if c['bb'] else 0)
for c in order:
    if not c['des'] or not c['bb'] or c['ref'] in FORCE_BOTTOM:
        continue
    s = side_of(c['layer'])
    bb = (c['bb']['minX'], c['bb']['minY'], c['bb']['maxX'], c['bb']['maxY'])
    text = c['ref']
    fs = FS
    res = place_text(bb, text, FS, s, c['ref'])
    if res is None:
        fs = 28; res = place_text(bb, text, fs, s, c['ref'])
    if res is None and s == 3:
        fs = FS; res = place_text(bb, text, fs, 4, c['ref'])
        if res is not None:
            s = 4; res = (res[0], res[1], res[2], 'bottom-fallback')
    if res is None:
        fails.append(c['ref']); continue
    ops.append(dict(kind='des', id=c['des']['id'], text=text, layer=s, x=res[0], y=res[1], rot=res[2], fs=fs, mode=res[3]))
    if c['ref'] in COMP_LABELS:
        lt = COMP_LABELS[c['ref']]
        r2 = place_text(bb, lt, FS, s, c['ref'])
        if r2: ops.append(dict(kind='str', text=lt, layer=s, x=r2[0], y=r2[1], rot=r2[2], fs=FS))
        else: fails.append('LABEL:' + lt)
    if c['ref'] in LEGENDS and c['ref'] not in LEG_DONE:
        lt, lx, py0, py1 = legend_for(c, s)
        got = None
        th = FS + LW
        for y in (py0 - GAP - 2 - th / 2, py1 + GAP + 2 + th / 2, bb[1] - GAP - 2 - th / 2, bb[3] + GAP + 2 + th / 2):
            r = text_rect(lx, y, lt, FS, 0)
            if ok(r, s, c['ref'], allow_own_body=True):
                got = (lx, y); placed[s].append(r); break
        if got: ops.append(dict(kind='str', text=lt, layer=s, x=got[0], y=got[1], rot=0, fs=FS))
        else: fails.append('LEGEND:' + lt)

# 3) titles in free space
for text, s, fs in TITLES:
    if text in FIXED.get(text, {}) or text in FIXED:
        x, y, rot = FIXED[text]; x, y = x * MM, y * MM
        r = text_rect(x, y, text, fs, rot)
        placed[s].append(r)
        ops.append(dict(kind='str', text=text, layer=s, x=x, y=y, rot=rot, fs=fs)); continue
    done = False
    for rot in (0, 90):
        for gy in range(int(H) - 60, 40, -20):
            for gx in range(int(W) - 60, 40, -20):
                r = text_rect(gx, gy, text, fs, rot)
                if ok(r, s):
                    placed[s].append(r)
                    ops.append(dict(kind='str', text=text, layer=s, x=gx, y=gy, rot=rot, fs=fs)); done = True; break
            if done: break
        if done: break
    if not done:
        fails.append('TITLE:' + text)

json.dump(dict(ops=ops, fails=fails), open(os.path.join(HERE, f'silkops_{board}.json'), 'w', encoding='utf-8'), indent=1)
print(board, 'ops', len(ops), 'bottom-fallback', [o['text'] for o in ops if o.get('mode') == 'bottom-fallback'], 'FAILS', fails)

js = [f"await eda.dmt_EditorControl.openDocument('{DOC}'); await new Promise(r=>setTimeout(r,1200));",
      f"const ops = {json.dumps(ops)}; const errs=[];",
      """for (const o of ops) {
  try {
    if (o.kind==='des') await eda.pcb_PrimitiveAttribute.modify(o.id, {x:o.x, y:o.y, fontSize:o.fs, lineWidth:%d, alignMode:5, rotation:o.rot, layer:o.layer, mirror:o.layer===4, valueVisible:true});
    else await eda.pcb_PrimitiveString.create(o.layer, o.x, o.y, o.text, 'default', o.fs, %d, 5, o.rot, false, 0, o.layer===4, false);
  } catch(e) { errs.push(o.text+': '+e); }
}
return {n: ops.length, errs};""" % (LW, LW)]
open(os.path.join(HERE, f'silkapply_{board}.js'), 'w', encoding='utf-8').write('\n'.join(js))
