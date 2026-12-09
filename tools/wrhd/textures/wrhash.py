import struct
M=(1<<64)-1
k0=0x9E3779B97F4A7C15; k1=0xE7037ED1A0B428DB
def mix(a,b):
    r=a*b; return (r&M)^(r>>64)
def H(b,h=1469598103934665603):
    n=len(b); seed=h^k0; i=0
    for i in range(0,n-n%16,16):
        x,y=struct.unpack_from('<QQ',b,i); seed=mix(x^k1,y^seed)
    i=n-n%16
    r=n-i
    if r:
        if r>=8: x=struct.unpack_from('<Q',b,i)[0]; y=struct.unpack_from('<Q',b,n-8)[0]
        else: x=int.from_bytes(b[i:n],'little'); y=0
        seed=mix(x^k1,y^seed^r)
    return mix(seed^k0,n^k1)
def key(fmt,w,h,level0,palette=None):
    k=H(level0,H(struct.pack('<III',fmt,w,h)))
    if palette: k=H(palette,k)
    return k or 1
