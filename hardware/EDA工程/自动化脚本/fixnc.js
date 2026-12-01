const pages=['fce1060276f7df1a','744cf43298f450e0','a6ad56d5efd63fdb','86823c88eb453da0'];
const res={};
for (const pg of pages) {
  await eda.dmt_EditorControl.openDocument(pg); await new Promise(r=>setTimeout(r,1000));
  let n=0, bad=[];
  for (const c of await eda.sch_PrimitiveComponent.getAll('part')) {
    for (const p of (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId))||[]) {
      if (Math.abs(p.y-c.y)>150 || Math.abs(p.x-c.x)>150) {
        await eda.sch_PrimitivePin.modify(p.primitiveId, {x:p.x, y:-p.y, noConnected:p.noConnected});
        n++;
      }
    }
  }
  res[pg]=n;
}
await eda.sch_Document.save();
return res;
