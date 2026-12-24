# usage: make_mids.py <src png dir> <work dir>   -> <work>/mid/fNNNNN.png: the frame between source frame i-1 and i
# RIFE doubles the frames (output 2i+1 is source i, 2i+2 the one after it). At a scene cut the in-between is just a copy of
# the frame before it: interpolating across a cut blends two pictures.
import sys, os, glob, shutil, subprocess, numpy as np
from PIL import Image
src, work = sys.argv[1:3]
R = os.path.expanduser('~/tools/rife/rife-ncnn-vulkan-20221029-ubuntu')
out = work + '/rife_out'; mid = work + '/mid'
shutil.rmtree(out, ignore_errors=True); shutil.rmtree(mid, ignore_errors=True); os.makedirs(out); os.makedirs(mid)
files = sorted(glob.glob(src + '/f*.png'))
if not files: sys.exit('no f*.png frames in ' + src)
subprocess.run([R + '/rife-ncnn-vulkan', '-i', src, '-o', out, '-m', R + '/rife-v4.6'], check=True, capture_output=True)
small = lambda p: np.array(Image.open(p).convert('L').resize((80, 60), Image.BOX)).astype(int)
prev = small(files[0]); cuts = 0
for i, f in enumerate(files):
    cur = small(files[i + 1]) if i + 1 < len(files) else prev
    cut = np.abs(cur - prev).mean() > 25
    cuts += cut
    shutil.copy(f if cut else '%s/%08d.png' % (out, 2 * i + 2), '%s/f%05d.png' % (mid, i + 1))
    prev = cur
print(len(files), 'frames,', cuts, 'cuts')
