const pages=['fce1060276f7df1a','744cf43298f450e0','a6ad56d5efd63fdb','86823c88eb453da0'];
const res={};
for (const pg of pages) {
  await eda.dmt_EditorControl.openDocument(pg); await new Promise(r=>setTimeout(r,800));
  const fixed=[];
  for (const c of await eda.sch_PrimitiveComponent.getAll('part')) {
    for (const a of await eda.sch_PrimitiveAttribute.getAll(c.primitiveId)) {
      if (a.x===null || a.x===undefined || a.y===null) continue;
      if (Math.abs(a.y - c.y) > 200) { await eda.sch_PrimitiveAttribute.modify(a.primitiveId, {x:a.x, y:-a.y}); fixed.push(c.designator+'.'+a.key+':'+a.y); }
    }
  }
  res[pg]=fixed;
}
await eda.sch_Document.save();
return res;
