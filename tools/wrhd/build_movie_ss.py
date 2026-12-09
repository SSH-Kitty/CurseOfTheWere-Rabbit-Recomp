# usage: build_movie_ss.py <src png dir> <dest dir> [batch]
# 4x model, Lanczos down to 2x (supersampling: smoother edges), light unsharp, q92 jpg. Batches keep the 4x PNGs small.
import sys, glob, os, shutil, subprocess
from PIL import Image, ImageFilter
src, dest = sys.argv[1:3]; batch = int(sys.argv[3]) if len(sys.argv) > 3 else 150
exe = os.path.expanduser('~/tools/realesrgan/realesrgan-ncnn-vulkan')
os.makedirs(dest, exist_ok=True)
files = sorted(glob.glob(src + '/f*.png'))
tmp = os.path.join(os.path.dirname(os.path.abspath(dest)), 'ss_tmp')
for s in range(0, len(files), batch):
    shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp + '/in'); os.makedirs(tmp + '/out')
    for f in files[s:s+batch]: shutil.copy(f, tmp + '/in/' + os.path.basename(f))
    subprocess.run([exe, '-i', tmp + '/in', '-o', tmp + '/out', '-n', 'realesr-animevideov3', '-s', '4', '-f', 'png'], check=True, capture_output=True)
    for i, f in enumerate(files[s:s+batch]):
        im = Image.open(tmp + '/out/' + os.path.basename(f)).convert('RGB').resize((1280, 960), Image.LANCZOS)
        im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2)).save('%s/f%05d.jpg' % (dest, s + i), quality=92)
    print(s + len(files[s:s+batch]), '/', len(files), flush=True)
shutil.rmtree(tmp, ignore_errors=True)
