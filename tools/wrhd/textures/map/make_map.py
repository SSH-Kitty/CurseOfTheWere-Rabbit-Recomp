# From sources.csv: index.csv (texture, size, format, OVL files, status) and sheets/<group>.png contact sheets, each
# thumbnail labelled with its number in the sheet's .txt list. Status: redrawn (hand), anime (cartoon-model base),
# upscaled (plain), skipped (too small).
import csv, os, re, glob, collections
from PIL import Image, ImageDraw, ImageFont
here=os.path.dirname(os.path.abspath(__file__)); T=os.path.dirname(here)
import os; ROOT=os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../..'))  # repo root
O=ROOT+'/hd-backup/originals/src2'
PACK=ROOT+'/out/build/win/textures/packs/HD'
redrawn=set()
for f in glob.glob(T+'/text/*.py'):
    redrawn|=set(re.findall(r"Tex\('([^']+)\.png'",open(f).read()))
redrawn|={'256x256_ac2c549dd19354e3_DXT1'}
redrawn|={f'256x256_{k}_DXT1' for k in re.findall(r"'([0-9a-f]{16})'",open(T+'/signs/signs.py').read())}
anime={os.path.basename(f)[:-4] for f in glob.glob(T+'/text/base/*.png')}
rows=list(csv.DictReader(open(os.path.join(here,'sources.csv'))))
inpack={os.path.basename(f)[:-4] for f in glob.glob(PACK+'/*.png')}
def status(n):
    if n in redrawn: return 'redrawn'
    if n not in inpack: return 'skipped'
    return 'anime' if n in anime else 'upscaled'
with open(os.path.join(here,'index.csv'),'w',newline='') as fh:
    w=csv.writer(fh); w.writerow(['texture','width','height','format','status','ovl_files'])
    for r in rows: w.writerow([r['texture'],r['width'],r['height'],r['format'],status(r['texture']),r['ovl_files']])
# group by the level (first folder of the OVL path), a texture listed under every level that loads it
groups=collections.defaultdict(list)
for r in rows:
    for o in r['ovl_files'].split(';'): groups[o.split('/')[0]].append(r['texture'])
os.makedirs(os.path.join(here,'sheets'),exist_ok=True)
font=ImageFont.truetype('/usr/share/fonts/TTF/FiraSansCondensed-Bold.ttf',13)
def sheet(name,items):
    items=sorted(set(items)); TS=128; cols=12
    m=Image.new('RGB',(cols*TS,((len(items)+cols-1)//cols)*(TS+16)),(48,48,48)); d=ImageDraw.Draw(m)
    for i,n in enumerate(items):
        im=Image.open(f'{O}/{n}.png').convert('RGBA').transpose(Image.FLIP_TOP_BOTTOM); s=(TS-4)/max(im.size)
        im=im.resize((max(1,int(im.width*s)),max(1,int(im.height*s))),Image.LANCZOS)
        x,y=(i%cols)*TS,(i//cols)*(TS+16); bg=Image.new('RGBA',im.size,(90,90,90,255)); bg.alpha_composite(im)
        m.paste(bg.convert('RGB'),(x+2,y+2)); d.text((x+2,y+TS),f'{i} {n.split("_")[1][:6]} {status(n)[0]}',font=font,fill=(235,235,235))
    m.save(os.path.join(here,'sheets',name+'.png'))
    with open(os.path.join(here,'sheets',name+'.txt'),'w') as fh:
        for i,n in enumerate(items): fh.write(f'{i}\t{n}\t{status(n)}\n')
for g,items in groups.items(): sheet(g,items)
# text-heavy textures: bright, contrasty, the signs and posters
import numpy as np
text=[]
for r in rows:
    n=r['texture']
    if int(r['width'])<64: continue
    a=np.asarray(Image.open(f'{O}/{n}.png').convert('L').resize((64,64)),np.float32)
    if a.std()>45: text.append(n)
sheet('_signs_and_posters',text)
print(len(rows),'textures,',len(groups),'level sheets,',len(text),'in _signs_and_posters')
