"""Insert 3D shell + entities into MainBoard source. usage: shell2.py spec.json -> shell_set.js"""
import json, sys, secrets
MIL = 1/0.0254
def m(v): return round(v*MIL, 3)
def rect(x0, y0, x1, y1): return [m(x0), m(y0), 'L', m(x1), m(y0), m(x1), m(y1), m(x0), m(y1), m(x0), m(y0)]
def circ(cx, cy, r): return ['CIRCLE', m(cx), m(cy), m(r)]
S = json.load(open(sys.argv[1], encoding='utf-8'))
base = open('main_src_backup.txt', encoding='utf-8').read()
L = base.rstrip('\n').split('\n')
i = next(k for k, l in enumerate(L) if '"type":"POLY"' in l and '"layerId":11' in l)
n = 0
def line(typ, d, id=None):
    global n; n += 1
    return json.dumps({'type': typ, 'ticket': 999, 'id': id or secrets.token_hex(8)}, separators=(',', ':')) + '||' + json.dumps(d, separators=(',', ':')) + '|'
sh = S['shell']; o = sh['off']
SHID = S.get('shell_id')
add = [line('SHELL', {'partitionId': '', 'groupId': 0, 'shellType': 'T&B', 'shellHeight': m(sh['height']), 'pcbHeight': m(sh['pcb_z']),
        'strokeWidth': 10, 'path': rect(-o, -o, 62 + o, 26 + o), 'thickness': m(sh['t']), 'bottomHeight': m(sh['bottom']),
        'topInnerHeight': m(sh['lip']), 'bottomInnerHeight': 0, 'locked': False, 'zIndex': 0.223}, SHID)]
for e in S.get('items', []):
    path = rect(*e['rect']) if 'rect' in e else circ(*e['circle']) if 'circle' in e else None
    if e['kind'] == 'post':
        add.append(line('SHELL_ENTITY', {'partitionId': '', 'groupId': 0, 'layerId': e['layer'], 'type': 'ENTITY', 'entityBelong': e['belong'],
            'depth': m(e['depth']), 'strokeWidth': 10, 'path': [path], 'locked': False, 'refs': ['']}))
    elif e['kind'] == 'oldent':
        add.append(line('SHELL_ENTITY', {'partitionId': '', 'groupId': 0, 'locked': False, 'zIndex': 0.15, 'layerId': e['layer'], 'booleanOperation': e['op'],
            'belong': e['belong'], 'depth': m(e['depth']), 'strokeWidth': 10, 'path': path}))
    elif e['kind'] == 'boss':
        add.append(line('BOSS', {'partitionId': '', 'groupId': 0, 'layerId': e['layer'], 'centerX': m(e['xy'][0]), 'centerY': m(e['xy'][1]),
            'specification': e.get('spec'), 'depth': m(e['depth']), 'thickness': m(e['t']), 'holeDiameter': m(e['hole']),
            'counterBore': None, 'stiffener': None, 'locked': False, 'zIndex': 0.3}))
    elif e['kind'] == 'slot':
        add.append(line('SHELL_ENTITY', {'partitionId': '', 'groupId': 0, 'layerId': e['layer'], 'type': 'SLOT', 'slotOptions': e.get('opts', ['OUTLINE', 'SCREW_PILLAR', 'ENTITY']),
            'depth': m(e['depth']), 'strokeWidth': 10, 'path': [path], 'locked': False, 'refs': ['']}))
    elif e['kind'] == 'cut':
        add.append(line('SHELLCUT', {'partitionId': '', 'groupId': 0, 'layerId': e['layer'], 'depth': m(e['depth']), 'strokeWidth': 0,
            'path': path, 'locked': False, 'refs': []}))
src = '\n'.join(L[:i+1] + add + L[i+1:]) + '\n'
pre = open('shell_pre.js', encoding='utf-8').read().strip()
open('shell_set.js', 'w', encoding='utf-8').write(pre + 'return await eda.sys_FileManager.setDocumentSource(' + json.dumps(src) + ');')
print('lines', len(add))
