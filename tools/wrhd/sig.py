# 32x24 luma signature of 640x480 frames: Y=(R+2G+B)>>2 per pixel, mean of each 20x20 block (u8). Runtime must match.
import numpy as np, subprocess
def sig(rgb):  # (480,640,3) uint8
    r,g,b=[rgb[...,i].astype(np.uint32) for i in range(3)]
    y=(r+2*g+b)>>2
    return (y.reshape(24,20,32,20).sum((1,3))//400).astype(np.uint8).ravel()
def frames(path):
    p=subprocess.Popen(['ffmpeg','-v','error','-i',path,'-an','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
    n=640*480*3
    try:
        while True:
            b=p.stdout.read(n)
            if len(b)<n: break
            yield np.frombuffer(b,np.uint8).reshape(480,640,3)
    finally:  # also when the caller stops early, so ffmpeg never lingers
        p.stdout.close()
        p.wait()
    if p.returncode: raise RuntimeError(f'ffmpeg failed on {path}')
