"""Generate EDA bridge JS for one page step.
usage: python gen.py <page> <step> [refs...]
step: place | wire | notes
"""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from design import LIB, DEV, PAGES, SPEC, NOTES, POWER_NETS, GND_NETS

page, step = sys.argv[1], sys.argv[2]
refs = set(sys.argv[3:])
parts = [p for p in SPEC[page] if not refs or p['ref'] in refs]
for p in parts:
    p['uuid'], p['mpn'], p['lcsc'] = DEV[p['dev']]

head = f"""
const LIB='{LIB}'; const PAGE='{PAGES[page]}';
const cur = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!cur || cur.uuid !== PAGE) {{ await eda.dmt_EditorControl.openDocument(PAGE); await new Promise(r=>setTimeout(r,1200)); }}
const parts = {json.dumps(parts, ensure_ascii=False)};
const POWER = {json.dumps(sorted(POWER_NETS))}; const GNDS = {json.dumps(sorted(GND_NETS))};
const t0 = Date.now(); const done=[]; const errs=[];
const existing = {{}};
for (const c of await eda.sch_PrimitiveComponent.getAll('part')) existing[c.designator]=c;
"""

place = """
for (const p of parts) {
  if (Date.now()-t0 > 24000) break;
  if (existing[p.ref]) { done.push(p.ref+'(exists)'); continue; }
  try {
    const c = await eda.sch_PrimitiveComponent.create({libraryUuid:LIB, uuid:p.uuid}, p.x, p.y, '', p.rot, false, p.bom, p.pcb);
    await eda.sch_PrimitiveComponent.modify(c.primitiveId, {designator:p.ref, name:p.value, addIntoBom:p.bom, addIntoPcb:p.pcb});
    done.push(p.ref);
  } catch(e) { errs.push(p.ref+': '+e); }
}
return {done, errs, left: parts.filter(p=>!done.some(d=>d.startsWith(p.ref+'(')||d===p.ref)).map(p=>p.ref)};
"""

wire = """
globalThis.__mwWired = globalThis.__mwWired || {};
const W = globalThis.__mwWired;
const DIR = {0:[1,0], 90:[0,1], 180:[-1,0], 270:[0,-1]};
const L = 20;
for (const p of parts) {
  const c = existing[p.ref]; if (!c) { errs.push(p.ref+': missing'); continue; }
  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId);
  for (const pin of pins) {
    if (Date.now()-t0 > 24000) return {done, errs, timeout:true};
    const key = PAGE+':'+p.ref+':'+pin.pinNumber;
    if (W[key]) continue;
    const net = p.nets[pin.pinNumber];
    if (!net) continue;
    try {
      if (net === 'NC') { await eda.sch_PrimitivePin.modify(pin.primitiveId, {noConnected:true}); W[key]=1; continue; }
      const r = ((Math.round(pin.rotation)%360)+360)%360;
      const d = DIR[r] || [0,0];
      const x0 = Math.round(pin.x*100)/100, y0 = Math.round(pin.y*100)/100;
      const x1 = x0 + d[0]*L, y1 = y0 + d[1]*L;
      if (GNDS.includes(net)) {
        await eda.sch_PrimitiveWire.create([x0,y0,x1,y1]);
        const rot = d[1]===-1?0 : d[1]===1?180 : d[0]===-1?270 : 90;
        await eda.sch_PrimitiveComponent.createNetFlag('Ground', net, x1, y1, rot, false);
      } else if (POWER.includes(net)) {
        await eda.sch_PrimitiveWire.create([x0,y0,x1,y1]);
        const rot = d[1]===1?0 : d[1]===-1?180 : d[0]===-1?90 : 270;
        await eda.sch_PrimitiveComponent.createNetFlag('Power', net, x1, y1, rot, false);
      } else {
        await eda.sch_PrimitiveWire.create([x0,y0,x1,y1], net);
      }
      W[key]=1;
    } catch(e) { errs.push(key+': '+e); }
  }
  done.push(p.ref);
}
return {done, errs};
"""

notes = "const notes = " + json.dumps(NOTES.get(page, []), ensure_ascii=False) + """;
for (const [x,y,t] of notes) await eda.sch_PrimitiveText.create(x, y, t, 0, null, null, 7);
return {n: notes.length};
"""

fixval = '''
for (const p of parts) {
  if (Date.now()-t0 > 24000) return {done, errs, timeout:true};
  const c = existing[p.ref]; if (!c) continue;
  try {
    const dv = await eda.lib_Device.get(p.uuid, LIB);
    const lv = dv?.property?.otherProperty?.Value;
    const op = Object.assign({}, c.otherProperty||{}, {Note:p.note||''});
    op.Value = (lv && String(lv).length) ? lv : p.value;
    await eda.sch_PrimitiveComponent.modify(c.primitiveId, {name:'={Manufacturer Part}', otherProperty:op});
    done.push(p.ref);
  } catch(e) { errs.push(p.ref+': '+e); }
}
return {done, errs};
'''
body = {'place': place, 'wire': wire, 'notes': notes, 'fixval': fixval}[step]
sys.stdout.reconfigure(encoding='utf-8')
print(head + body)
