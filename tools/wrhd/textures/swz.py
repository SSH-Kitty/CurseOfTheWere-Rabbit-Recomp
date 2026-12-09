import numpy as np
def masks(w,h):
    mx=my=0;bit=1;lx=w.bit_length()-1;ly=h.bit_length()-1
    for i in range(max(lx,ly)):
        if i<lx: mx|=bit; bit<<=1
        if i<ly: my|=bit; bit<<=1
    return mx,my
def deposit(v,mask):
    r=np.zeros_like(v); bit=1; m=mask
    while m:
        low=m&-m; r|=np.where(v&bit,low,0); m&=m-1; bit<<=1
    return r
def order(w,h):
    mx,my=masks(w,h); y,x=np.mgrid[0:h,0:w]
    return (deposit(x,mx)|deposit(y,my)).reshape(-1)
def swizzle(px,w,h):  # px (h*w, c) linear -> swizzled bytes
    o=np.empty_like(px); o[order(w,h)]=px; return o
def unswizzle(px,w,h):
    return px[order(w,h)]
