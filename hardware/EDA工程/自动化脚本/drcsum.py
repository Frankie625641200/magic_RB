import json,sys,collections
sys.stdout.reconfigure(encoding='utf-8')
d=json.load(open(sys.argv[1],encoding='utf-8'))['result']
def walk(n,path):
    if isinstance(n,dict) and 'obj1' in n:
        yield path, n['obj1'].get('suffix',''), (n.get('obj2') or {}).get('suffix',''), n['explanation']['param'].get('minDistance','')
    elif isinstance(n,dict):
        for x in n.get('list',[]): yield from walk(x, path+[n.get('name','')])
    elif isinstance(n,list):
        for x in n: yield from walk(x,path)
rows=list(walk(d,[]))
print('total',len(rows))
c=collections.Counter('/'.join(r[0]) for r in rows); print(c)
for r in rows: print('/'.join(r[0][-1:]), '|', r[1], '<->', r[2], r[3])
