# Extracts every texture in a ZAP's OVL texture tables as PNG, named as the runtime keys them.
# Table: u32 bytes (8 + 16n), u32 2, u32 where, n x {fmt, w, h, mips}, u32 data size. where 0: the levels follow the
# table; where 1: they sit in the OVL's leading data area (from file offset 0x10), tables in file order, back to back.
import sys, os, io, struct, bisect, numpy as np
from PIL import Image
import tables, wrhash, swz, zap
FMT={18:(0x0C,'DXT1'),19:(0x0E,'DXT3'),2:(0x06,'A8R8G8B8')}
def lsz(f,w,h): return max(1,w//4)*max(1,h//4)*(8 if f==18 else 16) if f in (18,19) else w*h*4
def dds(fourcc,w,h,data):
    return struct.pack('<4s7I44x2I4s5I5I',b'DDS ',124,0x81007,h,w,len(data),0,1,32,4,fourcc,0,0,0,0,0,0x1000,0,0,0,0)+data
def decode(f,w,h,b):
    if f==2:
        px=swz.unswizzle(np.frombuffer(b,np.uint8).reshape(-1,4),w,h).reshape(h,w,4)
        return Image.fromarray(px[:,:,[2,1,0,3]].copy(),'RGBA')
    return Image.open(io.BytesIO(dds(b'DXT1' if f==18 else b'DXT3',w,h,b))).convert('RGBA')
def grid(f,w,h,b):
    # a rough per-4x4 colour grid: DXT block endpoint means, or the pixels' 4x4 means
    if f==2:
        px=swz.unswizzle(np.frombuffer(b,np.uint8).reshape(-1,4),w,h).reshape(h,w,4)[:,:,:3].astype(np.float32)
        return px.reshape(h//4,4,w//4,4,3).mean((1,3)) if w>=4 and h>=4 else None
    bs=8 if f==18 else 16
    a=np.frombuffer(b,np.uint8).reshape(-1,bs)[:,bs-8:bs-4].copy().view('<u2').astype(np.int32)
    c=np.stack([(a>>11)*255/31,((a>>5)&63)*255/63,(a&31)*255/31],-1).mean(1)
    return c.reshape(max(1,h//4),max(1,w//4),3)
def mips_agree(d,o,f,w,h):
    # level 1 is level 0 halved: true when the bytes at o look like this texture's first two levels
    if w<16 or h<16: return None
    s0=lsz(f,w,h); g0=grid(f,w,h,bytes(d[o:o+s0])); g1=grid(f,w//2,h//2,bytes(d[o+s0:o+s0+lsz(f,w//2,h//2)]))
    p=g0.reshape(g1.shape[0],2,g1.shape[1],2,3).mean((1,3))
    return g0.std()>4 and np.abs(p-g1).mean()<10
def find_start(d,cur,end,recs):
    probe=None; off=0
    for f,w,h,m in recs:
        if m>=2 and w>=16 and h>=16: probe=(off,f,w,h); break
        off+=sum(lsz(f,max(1,w>>l),max(1,h>>l)) for l in range(m))
    if not probe: return cur
    po,f,w,h=probe
    for s in range(cur,end,16):
        if mips_agree(d,s+po,f,w,h): return s
    return None
def textures(zapfile):
    base,_,e=zap.entries(zapfile); off=(base+0x1ff)&~0x1ff; starts=[]; files=[]
    for n,s in e: starts.append(off); files.append((off,s,n)); off=(off+s+0x1ff)&~0x1ff
    d=np.memmap(zapfile,np.uint8,'r'); cursor={}
    for toff,recs,size,data in tables.tables(zapfile):
        fi=bisect.bisect_right(starts,toff)-1; fo,fs,fn=files[fi]
        if struct.unpack_from('<I',d,toff+8)[0]==1:
            total=sum(lsz(f,max(1,w>>l),max(1,h>>l)) for f,w,h,m in recs for l in range(m))
            end=fo+0x10+struct.unpack_from('<I',d,fo+12)[0]
            o=find_start(d,cursor.get(fi,fo+0x10),end-total+1,recs)
            if o is None: print('no data for table',fn,hex(toff-fo),file=sys.stderr); continue
            cursor[fi]=o+total
        else: o=data
        for f,w,h,m in recs:
            yield fn,f,w,h,bytes(d[o:o+lsz(f,w,h)])
            o+=sum(lsz(f,max(1,w>>l),max(1,h>>l)) for l in range(m))
def main(zapfile,out):
    os.makedirs(out,exist_ok=True); n=0
    for fn,f,w,h,b in textures(zapfile):
        xf,name=FMT[f]; k=wrhash.key(xf,w,h,b)
        p=f'{out}/{w}x{h}_{k:016x}_{name}.png'
        if not os.path.exists(p): decode(f,w,h,b).save(p); n+=1
    print('written',n)
if __name__=='__main__': main(sys.argv[1],sys.argv[2])
