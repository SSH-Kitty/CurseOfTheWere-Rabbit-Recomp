# usage: logo.py <src logo png> <dest png> [scale] [shift_x_fraction]
# The game stretches the logo texture over a quad, and the texture is stored upside down: the screen top is the
# canvas bottom. So the logo is shrunk, kept at the quad's top (canvas bottom) and nudged to the window centre.
import sys, numpy as np
from PIL import Image
src, dest = sys.argv[1:3]; k = float(sys.argv[3]) if len(sys.argv) > 3 else 0.62; shift = float(sys.argv[4]) if len(sys.argv) > 4 else 0.033
im = Image.open(src).convert('RGBA'); W, H = im.size
s = im.convert('RGBa').resize((int(W * k), int(H * k)), Image.LANCZOS).convert('RGBA')
out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
out.paste(s, (int(W / 2 + shift * W - s.width / 2), H - s.height))
a = np.array(out)
# colour bleed: transparent texels take the colour of their opaque neighbours, so filtering leaves no dark fringe
rgb, al = a[..., :3].astype(np.float32), a[..., 3]
known = al > 0
for _ in range(12):
    w = known.astype(np.float32)
    pad = lambda x: np.pad(x, ((1, 1), (1, 1)) + ((0, 0),) * (x.ndim - 2), mode='edge')
    sm = sum(np.roll(np.roll(pad(rgb * w[..., None]), dy, 0), dx, 1)[1:-1, 1:-1] for dy in (-1, 0, 1) for dx in (-1, 0, 1))
    sw = sum(np.roll(np.roll(pad(w), dy, 0), dx, 1)[1:-1, 1:-1] for dy in (-1, 0, 1) for dx in (-1, 0, 1))
    new = ~known & (sw > 0)
    rgb[new] = sm[new] / sw[new][:, None]
    known |= new
a[..., :3] = rgb.astype(np.uint8)
Image.fromarray(a).save(dest)
print(W, H, 'logo', s.size)
