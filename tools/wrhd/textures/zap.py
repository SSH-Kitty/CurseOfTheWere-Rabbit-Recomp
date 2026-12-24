import struct,sys
def entries(path):
    with open(path,'rb') as f:
        h=f.read(16); data=f.read(4<<20)  # ponytail: the directory must fit in the first 4 MB (it does in ovldata.zap)
    magic,ver,count,x=struct.unpack('<4sIII',h)
    p=0; out=[]; d=[]
    for i in range(count):
        assert data[p:p+2]==b'\r\n',(i,p,data[p:p+8]); p+=2
        size,nl=struct.unpack_from('<IH',data,p); p+=6
        n=data[p:p+nl-1].decode('latin1'); p+=nl
        if n=='..':
            if d: d.pop()
            continue
        if n.endswith('/'): d.append(n); continue
        out.append((''.join(d)+n,size))
    return 16+p,x,out
if __name__=='__main__':
    base,x,e=entries(sys.argv[1]); print(base,hex(x),len(e),sum(s for n,s in e))
    for n in e[:int(sys.argv[2])]: print(n)
