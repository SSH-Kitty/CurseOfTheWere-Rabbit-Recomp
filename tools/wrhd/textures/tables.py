import numpy as np, struct, sys, collections
def tables(path):
    d=np.fromfile(path,np.uint8); out=[]
    for a in range(4):
        n=(len(d)-a)//4; u=d[a:a+n*4].view('<u4')
        W=u[1:-2];H=u[2:-1];Mp=u[3:]
        ok=np.zeros(n,bool)
        ok[:-3]=(W>0)&(W<=4096)&((W&(W-1))==0)&(H>0)&(H<=4096)&((H&(H-1))==0)&(Mp>=1)&(Mp<=13)&(u[:-3]<0x100)
        hd=u[:-6]
        cand=np.nonzero((hd>=24)&(hd<200000)&((hd-8)%16==0)&(u[1:-5]==2)&(u[2:-4]<=1)&ok[3:-3])[0]
        for i in cand:
            c=(int(u[i])-8)//16; j=i+3
            if j+4*c>=n or not ok[j:j+4*c:4].all(): continue
            recs=u[j:j+4*c].reshape(c,4).tolist()
            out.append((a+4*i,recs,int(u[j+4*c]),a+4*(j+4*c+1)))
    out.sort(); return out
if __name__=='__main__':
    t=tables(sys.argv[1]); print(len(t), sum(len(x[1]) for x in t))
    fm=collections.Counter(r[0] for x in t for r in x[1]); print(fm)
    for x in t[:6]: print(hex(x[0]),len(x[1]),x[1][:3],hex(x[2]),hex(x[3]))
