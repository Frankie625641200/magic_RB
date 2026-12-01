const P=(await eda.pcb_PrimitivePour.getAll()).map(p=>p.primitiveId); if (P.length) await eda.pcb_PrimitivePour.delete(P);
const L=(await eda.pcb_PrimitiveLine.getAll()).filter(l=>l.layer===1||l.layer===2).map(l=>l.primitiveId);
for (let i=0;i<L.length;i+=100) await eda.pcb_PrimitiveLine.delete(L.slice(i,i+100));
const V=(await eda.pcb_PrimitiveVia.getAll()).map(v=>v.primitiveId); if (V.length) await eda.pcb_PrimitiveVia.delete(V);
const k=1/0.0254;

globalThis.__ar="running"; eda.pcb_Document.autoRouting({}).then(r=>{globalThis.__ar=r}).catch(e=>{globalThis.__ar="ERR "+e});
return 1;
