# Builds map/index.csv: every texture in ovldata.zap with the OVL files it comes from. Slow (~15 min): run once.
import sys, os, csv, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import extract, wrhash
import os; ROOT=os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../..'))  # repo root
Z=ROOT+'/assets/resource/ovldata.zap'
where=collections.defaultdict(set); info={}
for fn,f,w,h,b in extract.textures(Z):
    xf,name=extract.FMT[f]; k=wrhash.key(xf,w,h,b)
    nm=f'{w}x{h}_{k:016x}_{name}'
    where[nm].add(fn); info[nm]=(w,h,name)
out=os.path.join(os.path.dirname(os.path.abspath(__file__)),'sources.csv')
with open(out,'w',newline='') as fh:
    wr=csv.writer(fh); wr.writerow(['texture','width','height','format','ovl_files'])
    for nm in sorted(info): wr.writerow([nm,*info[nm],';'.join(sorted(where[nm]))])
print('textures',len(info))
