"""Emit JS to apply route_<page>.json to EDA. usage: python apply.py <page> clear|move|draw|check"""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from design import PAGES
HERE = os.path.dirname(os.path.abspath(__file__))
page, step = sys.argv[1], sys.argv[2]
R = json.load(open(os.path.join(HERE, f'route_{page}.json'), encoding='utf-8'))
head = f"""
const PAGE='{PAGES[page]}';
const cur = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!cur || cur.uuid !== PAGE) {{ await eda.dmt_EditorControl.openDocument(PAGE); await new Promise(r=>setTimeout(r,1200)); }}
const t0 = Date.now();
"""
if step == 'clear':
    body = """
const ws = await eda.sch_PrimitiveWire.getAllPrimitiveId();
if (ws.length) await eda.sch_PrimitiveWire.delete(ws);
const fl = (await eda.sch_PrimitiveComponent.getAll()).filter(c=>c.componentType!=='part'&&c.componentType!=='sheet').map(c=>c.primitiveId);
if (fl.length) await eda.sch_PrimitiveComponent.delete(fl);
globalThis.__draw = globalThis.__draw || {}; globalThis.__draw[PAGE] = 0;
return {wires: ws.length, flags: fl.length};
"""
elif step == 'move':
    body = f"""
const lay = {json.dumps(R['comps'])};
const out = [];
for (const c of await eda.sch_PrimitiveComponent.getAll('part')) {{
  const p = lay[c.designator]; if (!p) {{ out.push('nolayout '+c.designator); continue; }}
  await eda.sch_PrimitiveComponent.modify(c.primitiveId, {{x:p.x, y:p.y, rotation:(360-p.a)%360}});
}}
return out;
"""
elif step == 'draw':
    items = [['w', w['pts'], w['name'], w.get('lab')] for w in R['wires']] + [['f'] + list(f) for f in R['flags']]
    body = f"""
const items = {json.dumps(items)};
globalThis.__draw = globalThis.__draw || {{}};
let i = globalThis.__draw[PAGE] || 0; const errs=[];
for (; i < items.length; i++) {{
  if (Date.now()-t0 > 24000) break;
  const it = items[i];
  try {{
    if (it[0]==='w') {{
      const flat = it[1].flat();
      const w = it[2] ? await eda.sch_PrimitiveWire.create(flat, it[2]) : await eda.sch_PrimitiveWire.create(flat);
      if (it[3] && w) {{
        const at = (await eda.sch_PrimitiveAttribute.getAll(w.primitiveId)).find(a=>a.key==='Name');
        if (at) await eda.sch_PrimitiveAttribute.modify(at.primitiveId, {{x:it[3][0], y:it[3][1], rotation:it[3][2]}});
      }}
    }}
    else await eda.sch_PrimitiveComponent.createNetFlag(it[1], it[2], it[3], it[4], it[5], false);
  }} catch(e) {{ errs.push(i+': '+e); }}
}}
globalThis.__draw[PAGE] = i;
return {{done:i, total:items.length, errs}};
"""
elif step == 'check':
    exp = {}
    sys.path.insert(0, HERE)
    import schroute as S
    comps = S.build(page)
    for ref, c in comps.items():
        for p in c['pins']:
            exp[f"{ref}.{p['num']}"] = [p['x'], p['y']]
    body = f"""
const exp = {json.dumps(exp)}; const bad=[];
for (const c of await eda.sch_PrimitiveComponent.getAll('part')) {{
  for (const p of await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId)) {{
    const e = exp[c.designator+'.'+p.pinNumber]; if (!e) continue;
    if (Math.abs(e[0]-p.x)>0.5 || Math.abs(e[1]-p.y)>0.5) bad.push([c.designator,p.pinNumber,p.x,p.y,e[0],e[1],p.noConnected]);
  }}
}}
return {{bad: bad.slice(0,40), n: bad.length}};
"""
sys.stdout.reconfigure(encoding='utf-8')
print(head + body)
