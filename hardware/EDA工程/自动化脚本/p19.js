const PAGE='744cf43298f450e0';
const cur = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!cur || cur.uuid !== PAGE) { await eda.dmt_EditorControl.openDocument(PAGE); await new Promise(r=>setTimeout(r,1200)); }
const u1=(await eda.sch_PrimitiveComponent.getAll('part')).find(c=>c.designator==='U1');
const pins=await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(u1.primitiveId);
const p=pins.find(q=>q.pinNumber==='19');
const before={x:p.x,y:p.y,rot:p.rotation,nc:p.noConnected,name:p.pinName,len:p.pinLength};
await eda.sch_PrimitivePin.modify(p.primitiveId,{x:p.x,y:p.y,noConnected:false});
const r=((Math.round(p.rotation)%360)+360)%360; const D={0:[1,0],90:[0,1],180:[-1,0],270:[0,-1]}[r];
const x0=Math.round(p.x*100)/100, y0=Math.round(p.y*100)/100;
const w=await eda.sch_PrimitiveWire.create([x0,y0,x0+D[0]*40,y0+D[1]*40],'IMU_EN');
const after=(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(u1.primitiveId)).find(q=>q.pinNumber==='19');
return {before, after:{x:after.x,y:after.y,nc:after.noConnected}, wire:!!w, dir:D};
