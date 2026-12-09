# Hand redraw of the town poster sheet (256x256_ac2c549dd19354e3_DXT1): the upscaled art as the base, the lettering
# erased and set again in crisp type. Coordinates are in the 1024 view of the sheet flipped upright (orig_big.png).
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps
S=2  # 2048 output
base=Image.open('up_f.png').convert('RGB').resize((1024*S,1024*S),Image.LANCZOS)
img=np.asarray(base).astype(np.float32)
F={'heavy':'/usr/share/fonts/TTF/FiraSansCompressed-Heavy.ttf','xbold':'/usr/share/fonts/TTF/FiraSansCompressed-ExtraBold.ttf',
   'cond':'/usr/share/fonts/TTF/FiraSansCondensed-Heavy.ttf','condb':'/usr/share/fonts/TTF/FiraSansCondensed-Bold.ttf',
   'gothic':'/usr/share/fonts/gsfonts/URWGothic-Demi.otf','narrow':'/usr/share/fonts/gsfonts/NimbusSansNarrow-Bold.otf',
   'serif':'/usr/share/fonts/gsfonts/URWBookman-Demi.otf'}
def box(b): return tuple(int(v*S) for v in b)
def inpaint(b,mask):
    # fills masked pixels of box b from their surroundings (repeated neighbour averaging)
    global img
    x0,y0,x1,y1=box(b); r=img[y0:y1,x0:x1].copy(); m=mask.copy()
    known=(~m).astype(np.float32)
    acc=r*known[...,None]; w=known.copy()
    for _ in range(400):
        if w.min()>0: break
        k=lambda a: (np.roll(a,1,0)+np.roll(a,-1,0)+np.roll(a,1,1)+np.roll(a,-1,1)+a)
        na=k(acc); nw=k(w)
        upd=(w==0)&(nw>0)
        acc[upd]=na[upd]; w[upd]=nw[upd]
    fill=acc/np.maximum(w,1e-6)[...,None]
    r[m]=fill[m]; img[y0:y1,x0:x1]=r
def textmask(b,col,tol,grow=3):
    x0,y0,x1,y1=box(b); r=img[y0:y1,x0:x1]
    d=np.sqrt(((r-np.array(col,np.float32))**2).sum(-1)); m=d<tol
    mi=Image.fromarray((m*255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2*grow+1))
    return np.asarray(mi)>0
def erase(b,col,tol=90,grow=3): inpaint(b,textmask(b,col,tol,grow))
def fill(b,col,noise=6,seed=0):
    x0,y0,x1,y1=box(b); rng=np.random.default_rng(seed)
    n=rng.normal(0,noise,(y1-y0,x1-x0,1)).astype(np.float32)
    n=np.asarray(Image.fromarray(np.clip(n[...,0]+128,0,255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2)),np.float32)[...,None]-128
    img[y0:y1,x0:x1]=np.array(col,np.float32)+n*2
layers=[]
def text(b,s,font,col,align='c',shadow=None,stretch=True,spacing=0):
    # s fitted into box b (1024 coords): height first, then squeezed to the width when too wide
    x0,y0,x1,y1=box(b); W,H=x1-x0,y1-y0
    f=ImageFont.truetype(F[font],200); l,t,r,bt=f.getbbox(s); tw,th=r-l,bt-t
    size=int(200*H/th); f=ImageFont.truetype(F[font],size); l,t,r,bt=f.getbbox(s); tw,th=r-l,bt-t
    lay=Image.new('L',(tw+8,th+8),0); ImageDraw.Draw(lay).text((4-l,4-t),s,font=f,fill=255)
    if tw>W or (stretch and align=='fill'): lay=lay.resize((W,lay.height),Image.LANCZOS); tw=W
    x=x0+(W-tw)//2 if align in('c','fill') else x0 if align=='l' else x1-tw
    layers.append((lay,x-4,y0-4,col,shadow))
def compose():
    out=Image.fromarray(np.clip(img,0,255).astype(np.uint8))
    for lay,x,y,col,shadow in layers:
        lay=lay.filter(ImageFilter.GaussianBlur(0.8))  # painted, not printed
        if shadow:
            dx,dy,sc=shadow; out.paste(Image.new('RGB',lay.size,sc),(x+dx*S,y+dy*S),lay)
        out.paste(Image.new('RGB',lay.size,col),(x,y),lay)
    return out

# KNOW YOUR ENEMY!  white on the dark banner
erase((518,4,1012,76),(235,235,230),110,4)
text((528,12,1002,66),'KNOW YOUR ENEMY!','heavy',(236,234,226),'fill')

# COME TO THE HOP!  the paper is painted anew, the two photos kept
ph=[box((556,214,622,288)),box((655,214,722,288))]
keep=[np.asarray(base.crop(p)) for p in ph]
fill((516,90,762,395),(242,240,232),4,1)
for p,k in zip(ph,keep): img[p[1]:p[3],p[0]:p[2]]=k
BLUE=(52,88,176); RED=(214,58,44); GREY=(120,120,120)
text((526,96,752,116),'COME TO THE HOP!','gothic',BLUE,'fill')
text((556,122,722,131),'2 Shows 7.30 & 10.30 P.M.','condb',RED)
text((576,134,712,162),'SEPT. 18th','cond',BLUE)
text((548,195,612,203),'BUDDY CAULIE','condb',GREY); text((664,195,728,203),'THE COURGETTES','condb',GREY)
import math
def star(cx,cy,r,col):
    pts=[(cx*S+math.sin(k*math.pi/5)*(r if k%2==0 else r*0.45)*S, cy*S-math.cos(k*math.pi/5)*(r if k%2==0 else r*0.45)*S) for k in range(10)]
    lay=Image.new('L',(1024*S,1024*S),0); ImageDraw.Draw(lay).polygon(pts,fill=255)
    bb=lay.getbbox(); layers.append((lay.crop(bb),bb[0],bb[1],col,None))
for cx in (537,640,743): star(cx,240,7,RED)
text((557,292,615,314),'ELVIS','cond',BLUE); text((538,318,636,342),'PARSLEY','cond',BLUE)
text((660,292,720,314),'PAUL','cond',BLUE); text((654,318,728,342),'OKRA','cond',BLUE)
text((540,356,632,364),'BUDDY CAULIE','condb',RED); text((650,356,736,364),'THE COURGETTES','condb',RED)

# SUMMER IN THE COUNTRY / BY TRAIN  white on the poster's sky and dark foot
erase((790,104,990,162),(225,230,240),70,3)
text((812,108,968,128),'SUMMER IN','condb',(240,240,236))
text((800,136,980,158),'THE COUNTRY','condb',(240,240,236))
erase((835,342,945,372),(230,226,215),90,3)
text((845,348,935,368),'BY TRAIN','condb',(236,232,222))

# TELL A WARDEN ... NOW!
erase((516,422,762,468),(20,20,25),120,3)
text((522,428,756,464),'TELL A WARDEN','heavy',(22,22,26),'fill')
erase((540,615,735,712),(15,15,15),130,4)
text((548,622,726,706),'NOW!','heavy',(18,18,18),'fill')

# EAT! EAT! EAT!  yellow with a red edge
erase((776,408,1016,458),(240,220,40),120,3); erase((776,408,1016,458),(200,40,40),90,2)
text((782,412,1012,452),'EAT! EAT! EAT!','heavy',(246,222,46),'fill',shadow=(2,2,(176,36,32)))

# DO NOT FEED THE SQUIRRELS / DO NOT FEED  white on the green signs
erase((215,528,492,655),(235,235,230),150,3)
text((262,537,436,566),'DO NOT','gothic',(238,238,232))
text((242,574,456,604),'FEED THE','gothic',(238,238,232))
text((228,612,476,644),'SQUIRRELS','gothic',(238,238,232),'fill')
erase((345,712,485,785),(225,225,215),120,3)
text((352,718,478,746),'DO NOT','gothic',(232,232,224))
text((368,752,462,778),'FEED','gothic',(232,232,224))

# BEWARE! THEY ARE THERE.
erase((42,528,196,628),(30,25,20),110,2)
text((46,532,192,566),'BEWARE!','heavy',(30,26,22),'fill')
text((90,572,192,596),'THEY ARE','xbold',(30,26,22),'r')
text((108,600,192,624),'THERE.','xbold',(30,26,22),'r')

# FASTER VEG DELIVERY
erase((18,955,186,1022),(40,80,170),110,3)
text((40,960,164,982),'FASTER','cond',(44,84,168))
text((22,986,182,1004),'VEG DELIVERY','cond',(44,84,168))
text((52,1008,152,1020),'CALL 4835','condb',(44,84,168))

ORIG=Image.open('orig.png').convert('RGB').transpose(Image.FLIP_TOP_BOTTOM).resize((1024*S,1024*S),Image.LANCZOS).filter(ImageFilter.UnsharpMask(2,60,2))
# rows too small to read: the original enlarged, its ink only (darken), nothing invented
for b in [(540,165,738,192),(600,340,680,350),(524,376,754,390)]:
    x0,y0,x1,y1=box(b); img[y0:y1,x0:x1]=np.minimum(img[y0:y1,x0:x1],np.asarray(ORIG.crop((x0,y0,x1,y1)),np.float32))
out=compose()
out.save('redrawn_f.png')
ImageOps.flip(out).save('256x256_ac2c549dd19354e3_DXT1.png')
