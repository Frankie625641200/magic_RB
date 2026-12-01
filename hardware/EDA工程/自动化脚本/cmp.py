import json,sys
sys.path.insert(0,sys.argv[2]); from design import SPEC
sys.stdout.reconfigure(encoding='utf-8')
d=json.load(open(sys.argv[1],encoding='utf-8'))['result']
pages=sys.argv[3].split(',')
bad=0; n=0
for pg in pages:
  for p in SPEC[pg]:
    if not p['pcb']: continue
    c=d.get(p['ref'])
    if not c: print('MISSING',p['ref']); bad+=1; continue
    for num,net in c['pads']:
      exp=p['nets'].get(num)
      if exp is None: continue
      exp='' if exp=='NC' else exp
      n+=1
      if exp!=net: print('MISMATCH',p['ref'],num,'pcb=',net,'exp=',exp); bad+=1
print('checked pads:',n,'problems:',bad, 'pcb comps:',len(d))
