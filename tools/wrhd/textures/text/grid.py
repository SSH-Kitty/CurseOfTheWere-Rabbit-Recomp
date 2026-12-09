# grid.py <src png> <out png>: the texture upright, enlarged to 1024, a line every 8 native px, labels every 16
import sys
from PIL import Image, ImageDraw
im=Image.open(sys.argv[1]).convert('RGBA').transpose(Image.FLIP_TOP_BOTTOM); w,h=im.size
k=1024//max(w,h); bg=Image.new('RGBA',(w*k,h*k),(110,110,110,255)); big=im.resize((w*k,h*k),Image.NEAREST); bg.alpha_composite(big)
d=ImageDraw.Draw(bg)
for x in range(0,w,8): d.line((x*k,0,x*k,h*k),fill=(0,255,255,90) if x%16 else (255,0,255,160))
for y in range(0,h,8): d.line((0,y*k,w*k,y*k),fill=(0,255,255,90) if y%16 else (255,0,255,160))
for x in range(0,w,16): d.text((x*k+2,2),str(x),fill=(255,0,255,255))
for y in range(16,h,16): d.text((2,y*k+2),str(y),fill=(255,0,255,255))
bg.convert('RGB').save(sys.argv[2])
