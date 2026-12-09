# usage: build_movie.py <src png dir> <upscaled jpg dir> <dest dir>
# dest: sig.bin = u32 nframes, then nframes*768 bytes (sig.py); fNNNNN.jpg recompressed at q90
import sys, glob, os, struct, numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(__file__))
from sig import sig
src, up, dest = sys.argv[1:4]
os.makedirs(dest, exist_ok=True)
files = sorted(glob.glob(src + '/f*.png'))
out = bytearray(struct.pack('<I', len(files)))
for i, f in enumerate(files):
    out += sig(np.array(Image.open(f).convert('RGB'))).tobytes()
    Image.open('%s/f%05d.jpg' % (up, i + 1)).convert('RGB').save('%s/f%05d.jpg' % (dest, i), quality=90)
open(dest + '/sig.bin', 'wb').write(out)
print(len(files), 'frames')
