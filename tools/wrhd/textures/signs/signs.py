# Hand redraw of the four town name signs at 2048x2048: speckled cream paper, ruled lines and Times-style bold
# lettering placed on the originals' measured boxes (256 space, sheet flipped upright). Output flipped back.
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
N=2048; K=N/256
FONT='/usr/share/fonts/gsfonts/NimbusRoman-Bold.otf'
PAPER=np.array([243,243,191],np.float32); INK=(51,50,18)
RULES={  # (y0,y1,x0,x1)
 '7771433d63ed38ea':[(26,31,12,240),(215,220,10,240),(232,237,10,240)],
 '8f773ff5152784ba':[(55,60,12,240),(171,176,11,242),(188,193,12,242)],
 'cf2b20ceb59f6758':[(55,60,12,240),(171,176,11,242),(188,193,12,242)],
 'fdb51a1fa027b0f9':[(12,17,13,240),(217,222,12,242),(234,239,12,242)]}
TEXT={  # (word, y0,y1,x0,x1) ink box incl. descenders
 '7771433d63ed38ea':[('Tottington',69,112,21,230),('Hall',148,180,83,170)],
 '8f773ff5152784ba':[('Bogsea',91,144,36,213)],
 'cf2b20ceb59f6758':[('Skagbridge',98,141,10,241)],
 'fdb51a1fa027b0f9':[('Town',54,95,56,193),('Centre',132,173,39,211)]}
def paper(seed):
    r=np.random.default_rng(seed)
    coarse=np.asarray(Image.fromarray(np.clip(r.normal(128,40,(512,512)),0,255).astype(np.uint8)).resize((N,N),Image.BICUBIC),np.float32)-128
    fine=r.normal(0,5,(N,N)).astype(np.float32)
    n=(coarse*0.38+fine)[...,None]*np.array([1,1,1.25],np.float32)
    return PAPER+n
def word(s,y0,y1,x0,x1):
    f=ImageFont.truetype(FONT,400); l,t,r,b=f.getbbox(s)
    im=Image.new('L',(r-l+20,b-t+20),0); ImageDraw.Draw(im).text((10-l,10-t),s,font=f,fill=255)
    im=im.crop(im.getbbox())
    W,H=int((x1-x0)*K),int((y1-y0)*K)
    return im.resize((W,H),Image.LANCZOS),(int(x0*K),int(y0*K))
for i,(k,rules) in enumerate(RULES.items()):
    img=paper(i)
    mask=Image.new('L',(N,N),0); d=ImageDraw.Draw(mask)
    for y0,y1,x0,x1 in rules: d.rectangle((x0*K,y0*K,x1*K-1,y1*K-1),fill=255)
    for s,*bx in TEXT[k]:
        im,pos=word(s,*bx); mask.paste(im,pos,im)
    m=np.asarray(mask.filter(ImageFilter.GaussianBlur(1.2)),np.float32)[...,None]/255
    out=img*(1-m)+np.array(INK,np.float32)*m
    o=Image.fromarray(np.clip(out,0,255).astype(np.uint8))
    o.transpose(Image.FLIP_TOP_BOTTOM).save(f'out/256x256_{k}_DXT1.png')
    o.save(f'view_{k}.png')
