import zipfile,io,struct,numpy as np,sys
def load(b):
    if b[:5]==b'solid' and b'facet' in b[:300]:
        v=[list(map(float,l.split()[1:4])) for l in b.decode().splitlines() if l.strip().startswith('vertex')]
        return np.array(v).reshape(-1,3,3)
    n=struct.unpack('<I',b[80:84])[0]; a=np.frombuffer(b[84:84+n*50],dtype=np.dtype([('n','<3f4'),('v','<9f4'),('a','<u2')]))
    return a['v'].reshape(-1,3,3).astype(float)
def info(name,t):
    p=t.reshape(-1,3); mn,mx=p.min(0),p.max(0)
    vol=np.sum(np.einsum('ij,ij->i',t[:,0],np.cross(t[:,1],t[:,2])))/6
    print(f'{name}: tris={len(t)} min={mn.round(2)} max={mx.round(2)} size={(mx-mn).round(2)} vol={vol/1000:.2f} cm3')
if __name__=='__main__':
    z=zipfile.ZipFile(sys.argv[1] if len(sys.argv)>1 else 'shell_raw.bin')
    for n in z.namelist(): info(n,load(z.read(n)))
