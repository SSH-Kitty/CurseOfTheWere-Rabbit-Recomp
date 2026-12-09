# find.py <image> [n]: the textures that contain <image> (a screenshot crop of a poster or sign, any size).
# Matches the crop's layout against map/thumbs.npz at several sizes and both vertical orientations; seconds, not minutes.
import sys, os, numpy as np
from PIL import Image, ImageOps
from numpy.lib.stride_tricks import sliding_window_view as sw
here=os.path.dirname(os.path.abspath(__file__))
d=np.load(os.path.join(here,'thumbs.npz')); names=d['names']
q=ImageOps.autocontrast(Image.open(sys.argv[1]).convert('RGB')); n=int(sys.argv[2]) if len(sys.argv)>2 else 8
res=[]
for i,name in enumerate(names):
    a0=d[f'a{i}']; best=-1
    for a in (a0,a0[::-1]):
        H,W=a.shape[:2]
        for frac in (1.0,0.66,0.5,0.4,0.33,0.25):
            tw=max(6,round(W*frac)); th=round(tw*q.height/q.width)
            if th>H or th<6:
                th=max(6,round(H*frac)); tw=round(th*q.width/q.height)
                if tw>W or tw<6: continue
            if th>H or tw>W or th<6 or tw<6: continue
            tq=np.asarray(q.resize((tw,th),Image.BOX),np.float32); acc=0
            for ch in range(3):  # correlation per colour channel, averaged
                t=tq[...,ch]; t=(t-t.mean())/(t.std()+1e-6)
                win=sw(a[...,ch],(th,tw)); m=win.mean((2,3)); sd=win.std((2,3))+1e-6
                acc=acc+((win-m[...,None,None])*t).mean((2,3))/sd
            c=(acc/3).max()
            best=max(best,float(c))
    res.append((best,str(name)))
res.sort(reverse=True)
for c,nm in res[:n]: print(f'{c:.2f}  {nm}')
