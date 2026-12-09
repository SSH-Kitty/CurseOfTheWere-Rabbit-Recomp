import extract, tables, zap, struct, bisect, numpy as np, sys
import os; ROOT=os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../..'))  # repo root
Z=ROOT+'/assets/resource/ovldata.zap'
base,_,e=zap.entries(Z); off=(base+0x1ff)&~0x1ff; starts=[]; files=[]
for n,s in e: starts.append(off); files.append((off,s,n)); off=(off+s+0x1ff)&~0x1ff
d=np.memmap(Z,np.uint8,'r'); cursor={}; bad=0; tot=0
for toff,recs,size,data in tables.tables(Z):
    fi=bisect.bisect_right(starts,toff)-1; fo,fs,fn=files[fi]
    if struct.unpack_from('<I',d,toff+8)[0]!=1: continue
    total=sum(extract.lsz(f,max(1,w>>l),max(1,h>>l)) for f,w,h,m in recs for l in range(m))
    end=fo+0x10+struct.unpack_from('<I',d,fo+12)[0]
    o=extract.find_start(d,cursor.get(fi,fo+0x10),end-total+1,recs)
    if o is None: continue
    cursor[fi]=o+total; tot+=1
    p=o; ok=0; chk=0
    for f,w,h,m in recs:
        if m>=2 and w>=16 and h>=16:
            chk+=1; ok+=bool(extract.mips_agree(d,p,f,w,h))
        p+=sum(extract.lsz(f,max(1,w>>l),max(1,h>>l)) for l in range(m))
    if chk and ok<chk: bad+=1; print(fn,hex(toff-fo),f'{ok}/{chk}',hex(o-fo))
print('tables',tot,'bad',bad)
