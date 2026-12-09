# Redraw library for text textures. Outline widths and shadow offsets are in 1/8 texel. Boxes are in the texture's own pixels, upright (the game stores sheets upside
# down; load and save flip). The upscaled pack image is the base; lettering is erased and set again in type.
import math, os, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import os; ROOT=os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../..'))  # repo root
TEX=ROOT+'/hd-backup/originals'  # src2/ = the extracted originals
PACK=ROOT+'/out/build/win/textures/packs/HD'
FD=ROOT+'/tools/wrhd/fonts/'
FONTS={'sans':'/usr/share/fonts/gsfonts/NimbusSans-Bold.otf','narrow':'/usr/share/fonts/gsfonts/NimbusSansNarrow-Bold.otf',
 'roman':'/usr/share/fonts/gsfonts/NimbusRoman-Regular.otf','romanb':'/usr/share/fonts/gsfonts/NimbusRoman-Bold.otf',
 'gothic':'/usr/share/fonts/gsfonts/URWGothic-Demi.otf','gothicb':'/usr/share/fonts/gsfonts/URWGothic-Book.otf',
 'heavy':'/usr/share/fonts/TTF/FiraSansCompressed-Heavy.ttf','xbold':'/usr/share/fonts/TTF/FiraSansCompressed-ExtraBold.ttf','cond':'/usr/share/fonts/TTF/FiraSansCondensed-Heavy.ttf',
 'condb':'/usr/share/fonts/TTF/FiraSansCondensed-Bold.ttf','oswald':FD+'Oswald.ttf','rye':FD+'Rye.ttf','ultra':FD+'Ultra.ttf',
 'slab':FD+'AlfaSlabOne.ttf','bowlby':FD+'BowlbyOne.ttf','fraktur':FD+'UnifrakturMaguntia-Regular.ttf','script':'/usr/share/fonts/gsfonts/Z003-MediumItalic.otf','bookit':'/usr/share/fonts/gsfonts/URWBookman-DemiItalic.otf'}
def BASE(name):
    # the plain upscale (never the redrawn pack image): a per-texture override in base/, else the batch outputs
    here=os.path.dirname(os.path.abspath(__file__))
    for d in (f'{here}/base',f'{here}/base_plain'):
        if os.path.exists(f'{d}/{name}'): return f'{d}/{name}'
    raise FileNotFoundError(name)
def font(name,size,weight=None):
    f=ImageFont.truetype(FONTS[name],max(4,int(size)))
    if name=='oswald': f.set_variation_by_axes([weight or 700])
    return f
class Tex:
    def __init__(s,name,scale=8,cap=2048):
        s.name=name; src=Image.open(f'{TEX}/src2/{name}').convert('RGBA').transpose(Image.FLIP_TOP_BOTTOM)
        s.w,s.h=src.size; s.K=min(scale,cap//max(s.w,s.h)); W,H=s.w*s.K,s.h*s.K
        up=Image.open(BASE(name)).convert('RGBA').transpose(Image.FLIP_TOP_BOTTOM).resize((W,H),Image.LANCZOS)
        s.img=np.asarray(up).astype(np.float32); s.layers=[]; s.alpha=np.asarray(src)[:,:,3].min()<255
    def box(s,b): return tuple(int(round(v*s.K)) for v in b)
    def mask(s,b,col,tol,grow=2):
        x0,y0,x1,y1=s.box(b); r=s.img[y0:y1,x0:x1,:3]
        m=np.sqrt(((r-np.array(col,np.float32))**2).sum(-1))<tol
        if s.alpha: m&=s.img[y0:y1,x0:x1,3]>40
        return np.asarray(Image.fromarray((m*255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2*grow*s.K//8*2+1)))>0
    def erase(s,b,col,tol=90,grow=2,m=None,cut=False):
        x0,y0,x1,y1=s.box(b); m=s.mask(b,col,tol,grow) if m is None else m
        if cut:  # decal sheet: the lettering is gone where it was
            s.img[y0:y1,x0:x1,3][m]=0; return
        r=s.img[y0:y1,x0:x1].copy(); known=(~m).astype(np.float32)
        # fill from the surroundings at a quarter size, then add back the region's own grain
        q=4; hh,ww=m.shape; sm=lambda a: np.asarray(Image.fromarray(a).resize((max(1,ww//q),max(1,hh//q)),Image.BOX))
        acc=np.stack([sm(np.ascontiguousarray(r[...,c]*known)) for c in range(4)],-1).astype(np.float32); w=sm(known).astype(np.float32)
        for _ in range(600):
            if (w>0.01).all(): break
            k=lambda a: np.roll(a,1,0)+np.roll(a,-1,0)+np.roll(a,1,1)+np.roll(a,-1,1)+a
            na=k(acc); nw=k(w); upd=(w<=0.01)&(nw>0.01); acc[upd]=na[upd]; w[upd]=nw[upd]
        fill=acc/np.maximum(w,1e-6)[...,None]
        fill=np.stack([np.asarray(Image.fromarray(fill[...,c]).resize((ww,hh),Image.BICUBIC)) for c in range(4)],-1)
        grain=r[...,:3]-np.stack([np.asarray(Image.fromarray(np.clip(r[...,c],0,255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3*s.K/8)),np.float32) for c in range(3)],-1)
        g=grain[~m]; g=g[np.abs(g).sum(1)<18]; rng=np.random.default_rng(1)  # only plain grain, not letter edges
        fill[...,:3]+=g[rng.integers(0,len(g),m.shape)] if len(g) else 0
        r[m]=fill[m]; s.img[y0:y1,x0:x1]=r
    def erase_bg(s,b,bg,tol=60,grow=2,cut=False):
        # erases everything in box b that is not near the background colour
        x0,y0,x1,y1=s.box(b); r=s.img[y0:y1,x0:x1,:3]
        m=np.sqrt(((r-np.array(bg,np.float32))**2).sum(-1))>tol
        m=np.asarray(Image.fromarray((m*255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2*grow*s.K//8*2+1)))>0
        s.erase(b,None,m=m,cut=cut)
    def clear(s,b,col):
        # decal sheet: box b made transparent, its colour set to the ink about to be drawn (no dark fringe when filtered)
        x0,y0,x1,y1=s.box(b); s.img[y0:y1,x0:x1,3]=0; s.img[y0:y1,x0:x1,:3]=col
    def orig(s,b):
        # box b from the original texture, enlarged smoothly: for print too small to read (nothing invented)
        x0,y0,x1,y1=s.box(b)
        src=Image.open(f'{TEX}/src2/{s.name}').convert('RGBA').transpose(Image.FLIP_TOP_BOTTOM)
        c=src.crop(tuple(int(v) for v in b)).resize((x1-x0,y1-y0),Image.LANCZOS).filter(ImageFilter.UnsharpMask(2,60,2))
        s.img[y0:y1,x0:x1,:3]=np.minimum(s.img[y0:y1,x0:x1,:3],np.asarray(c,np.float32)[...,:3])  # only its ink, on the paper
    def paint(s,b,col,noise=4):
        x0,y0,x1,y1=s.box(b); rng=np.random.default_rng(3)
        n=np.asarray(Image.fromarray(rng.normal(128,40,(y1-y0,x1-x0)).clip(0,255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(s.K/4)),np.float32)-128
        # soft edged, as painted: blended in over about a texel
        H,W=s.img.shape[:2]; m=Image.new('L',(W,H),0); ImageDraw.Draw(m).rectangle((x0,y0,x1-1,y1-1),fill=255)
        m=np.asarray(m.filter(ImageFilter.GaussianBlur(s.K*0.6)),np.float32)[y0:y1,x0:x1,None]/255
        new=np.concatenate([np.array(col,np.float32)+n[...,None]*noise/10,np.full((y1-y0,x1-x0,1),255,np.float32)],-1)
        s.img[y0:y1,x0:x1]=s.img[y0:y1,x0:x1]*(1-m)+new*m
    def glyphs(s,txt,f):
        l,t,r,b=f.getbbox(txt); im=Image.new('L',(r-l+8,b-t+8),0); ImageDraw.Draw(im).text((4-l,4-t),txt,font=f,fill=255)
        return im.crop(im.getbbox())
    def text(s,b,txt,fn,col,align='fill',weight=None,shadow=None,outline=None,rough=0,blur=0.7,angle=0,fit='box'):
        # fit 'box': the ink fills the box (squeezed or stretched); 'h': box height, width natural (centred/aligned)
        x0,y0,x1,y1=s.box(b); W,H=x1-x0,y1-y0
        g=s.glyphs(txt,font(fn,400,weight)); sz=400*H/g.height; g=s.glyphs(txt,font(fn,sz,weight))
        if fit=='box' or g.width>W: g=g.resize((W,H),Image.LANCZOS)
        else: g=g.resize((g.width,H),Image.LANCZOS)
        x=x0 if align=='l' else x1-g.width if align=='r' else x0+(W-g.width)//2
        if angle: g=g.rotate(angle,resample=Image.BICUBIC,expand=True); x-= (g.width-(x1-x0))//2 if align!='l' else 0; y0-=(g.height-H)//2
        s.layers.append(dict(m=g,x=x,y=y0,col=col,shadow=shadow,outline=outline,rough=rough,blur=blur))
    def arc(s,cx,cy,r,a0,a1,txt,fn,col,height,weight=None,outline=None,shadow=None,inner=False,rough=0):
        # letters along a circle (centre cx,cy radius r to the letters' middle, native px), angles in degrees
        # clockwise from 12 o'clock; inner: read along the bottom (letters' tops face the centre)
        K=s.K; f=font(fn,400,weight); hs=[s.glyphs(c,f) if c!=' ' else None for c in txt]
        cap=max(g.height for g in hs if g); sc=height*K/cap
        ws=[(g.width if g else f.getlength(' '))*sc+0.08*height*K for g in hs]; tot=sum(ws)
        span=math.radians(a1-a0); rr=r*K; need=tot/rr
        if need>abs(span):  # squeezed to the span, as text() squeezes to its box
            f2=abs(span)/need; hs=[g.resize((max(1,int(g.width*f2)),g.height),Image.LANCZOS) if g else None for g in hs]; ws=[w*f2 for w in ws]; tot=sum(ws); need=tot/rr
        a=math.radians(a0)+ (span-need)/2*(1 if span>0 else -1) if not inner else math.radians(a0)-(abs(span)-need)/2
        canvas=Image.new('L',(s.img.shape[1],s.img.shape[0]),0)
        for g,wd in zip(hs,ws):
            step=wd/rr; mid=a+(step/2 if not inner else -step/2)
            if g:
                gg=g.resize((max(1,int(g.width*sc)),max(1,int(g.height*sc))),Image.LANCZOS)
                rot=-math.degrees(mid) if not inner else 180-math.degrees(mid)
                gg=gg.rotate(rot,resample=Image.BICUBIC,expand=True)
                px=cx*K+rr*math.sin(mid); py=cy*K-rr*math.cos(mid)
                canvas.paste(255,(int(px-gg.width/2),int(py-gg.height/2)),gg) if False else canvas.paste(Image.new('L',gg.size,255),(int(px-gg.width/2),int(py-gg.height/2)),gg)
            a+= step if not inner else -step
        bb=canvas.getbbox()
        if bb: s.layers.append(dict(m=canvas.crop(bb),x=bb[0],y=bb[1],col=col,shadow=shadow,outline=outline,rough=rough,blur=0.7))
    def shape(s,fn,col,**kw):
        lay=Image.new('L',(s.img.shape[1],s.img.shape[0]),0); fn(ImageDraw.Draw(lay),s.K); bb=lay.getbbox()
        s.layers.append(dict(m=lay.crop(bb),x=bb[0],y=bb[1],col=col,shadow=kw.get('shadow'),outline=kw.get('outline'),rough=kw.get('rough',0),blur=0.7))
    def save(s,show=None):
        out=Image.fromarray(np.clip(s.img,0,255).astype(np.uint8),'RGBA')
        for L in s.layers:
            m=L['m']
            if L['rough']:  # worn paint: speckled holes
                gs=max(2,s.K//3); rng=np.random.default_rng(7); n=rng.random((m.height//gs+1,m.width//gs+1))
                n=np.asarray(Image.fromarray((n*255).astype(np.uint8)).resize(m.size,Image.BILINEAR).filter(ImageFilter.GaussianBlur(1)),np.float32)/255
                m=Image.fromarray((np.asarray(m,np.float32)*(n>L['rough'])).astype(np.uint8))
            m=m.filter(ImageFilter.GaussianBlur(L['blur']*s.K/8))
            def put(mask,x,y,c):
                full=Image.new('RGBA',mask.size,tuple(c)+(255,)); out.alpha_composite(Image.composite(full,Image.new('RGBA',mask.size,(0,0,0,0)),mask),(x,y))
                if s.alpha: pass
            pad=0
            if L['outline']:
                w,c=L['outline']; pad=int(w*s.K/8)+2
                big=Image.new('L',(m.width+2*pad,m.height+2*pad),0); big.paste(m,(pad,pad)); o=big.filter(ImageFilter.MaxFilter(2*int(w*s.K/8)+1))
                if L['shadow']: dx,dy,sc=L['shadow']; put(o,L['x']-pad+int(dx*s.K/8),L['y']-pad+int(dy*s.K/8),sc)
                put(o,L['x']-pad,L['y']-pad,c)
            elif L['shadow']: dx,dy,sc=L['shadow']; put(m,L['x']+int(dx*s.K/8),L['y']+int(dy*s.K/8),sc)
            put(m,L['x'],L['y'],L['col'])
        os.makedirs('out',exist_ok=True)
        if show: out.save(show)
        o=out.transpose(Image.FLIP_TOP_BOTTOM)
        (o if s.alpha else o.convert('RGB')).save('out/'+s.name)
        return out
