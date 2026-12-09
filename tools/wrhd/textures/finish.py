# up/ (4x of the wrap-padded texture) -> pack: crop the padding, cap the long side, restore hard alpha edges where
# the original alpha was binary (DXT1 cut-outs, alpha-tested sprites), keep exact alpha 255 where the original was opaque
import glob, os, sys, numpy as np
from PIL import Image
out=sys.argv[1]; os.makedirs(out,exist_ok=True)
SRC=sys.argv[2] if len(sys.argv)>2 else 'src'; UP=sys.argv[3] if len(sys.argv)>3 else 'up'
CAP=2048
n=0
for f in sorted(glob.glob(UP+'/*.png')):
    name=os.path.basename(f); src=np.array(Image.open(SRC+'/'+name).convert('RGBA'))
    h,w=src.shape[:2]; p=max(4,min(w,h)//8)
    up=Image.open(f).convert('RGBA'); s=up.width//(w+2*p)
    up=up.crop((p*s,p*s,(p+w)*s,(p+h)*s))
    tw,th=w*s,h*s
    while max(tw,th)>CAP: tw//=2; th//=2
    if (tw,th)!=up.size: up=up.resize((tw,th),Image.LANCZOS)
    a=np.array(up)
    sa=src[:,:,3]; vals=np.unique(sa)
    if vals.size==1: a[:,:,3]=vals[0]
    elif set(vals.tolist())<={0,255}: a[:,:,3]=np.where(a[:,:,3]>=128,255,0)
    Image.fromarray(a).save(os.path.join(out,name),optimize=False,compress_level=6); n+=1
print('pack images',n)
