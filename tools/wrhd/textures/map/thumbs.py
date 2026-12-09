# Precomputes map/thumbs.npz: every original texture upright, colour, longest side 40 px (find.py searches these).
import glob, os, numpy as np
from PIL import Image
import os; ROOT=os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../..'))  # repo root
O=ROOT+'/hd-backup/originals/src2'
names=[]; arrs=[]
for f in sorted(glob.glob(O+'/*.png')):
    im=Image.open(f).convert('RGB').transpose(Image.FLIP_TOP_BOTTOM)
    if min(im.size)<16: continue
    s=40/max(im.size); im=im.resize((max(4,round(im.width*s)),max(4,round(im.height*s))),Image.BOX)
    names.append(os.path.basename(f)[:-4]); arrs.append(np.asarray(im,np.float32))
np.savez_compressed(os.path.join(os.path.dirname(os.path.abspath(__file__)),'thumbs.npz'),names=np.array(names),**{f'a{i}':a for i,a in enumerate(arrs)})
print(len(names))
