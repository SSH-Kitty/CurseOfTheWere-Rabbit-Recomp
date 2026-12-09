# pads each texture by wrapping (so tiled textures upscale without seams) into pad/; skips tiny ones
import glob, os, numpy as np
from PIL import Image
os.makedirs('pad',exist_ok=True)
n=0
for f in glob.glob('src/*.png'):
    im=np.array(Image.open(f).convert('RGBA')); h,w=im.shape[:2]
    if min(w,h)<16: continue
    p=max(4,min(w,h)//8)
    a=np.pad(im,((p,p),(p,p),(0,0)),mode='wrap')
    Image.fromarray(a).save('pad/'+os.path.basename(f)); n+=1
print(n)
