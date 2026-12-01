#!/bin/bash
# exp.sh <docUuid> <outdir> <js-expression-returning-File>
cat > /tmp/mw/e.js <<JS
await eda.dmt_EditorControl.openDocument('$1'); await new Promise(r=>setTimeout(r,1500));
const f = await ($3);
if (!f) return {err:'no file'};
const b = new Uint8Array(await f.arrayBuffer()); let s=''; for (let i=0;i<b.length;i+=8192) s+=String.fromCharCode.apply(null, b.subarray(i,i+8192));
return {name:f.name, b64:btoa(s)};
JS
/tmp/mw/x.sh /tmp/mw/e.js > /tmp/mw/e.json
W=$(cygpath -m /tmp/mw)
python -I -c "
import json,base64,sys,os
d=json.load(open('$W/e.json',encoding='utf-8'))
r=d.get('result') or {}
if 'b64' not in r: print('FAIL',d); sys.exit(1)
p=os.path.join(sys.argv[1],r['name']); open(p,'wb').write(base64.b64decode(r['b64'])); print('saved',p,os.path.getsize(p))
" "$2"
