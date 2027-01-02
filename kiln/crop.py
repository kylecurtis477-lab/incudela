import struct, zlib, sys
def load(p):
    d=open(p,'rb').read(); pos=8; idat=b''
    while pos < len(d):
        n=struct.unpack('>I',d[pos:pos+4])[0]; t=d[pos+4:pos+8]
        if t==b'IHDR': w,h=struct.unpack('>II',d[pos+8:pos+16])
        if t==b'IDAT': idat+=d[pos+8:pos+8+n]
        pos+=12+n
    return w,h,zlib.decompress(idat)
def crop(src,dst,x0,y0,x1,y1,s=2):
    w,h,raw=load(src); stride=w*3+1; rows=[]
    for y in range(y0,y1):
        line=raw[y*stride+1:(y+1)*stride]; seg=line[x0*3:x1*3]
        big=b''.join(seg[i*3:i*3+3]*s for i in range(x1-x0))
        rows += [b'\x00'+big]*s
    W=(x1-x0)*s; H=(y1-y0)*s
    def chunk(t,b): return struct.pack('>I',len(b))+t+b+struct.pack('>I',zlib.crc32(t+b)&0xffffffff)
    open(dst,'wb').write(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',W,H,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(rows),9))+chunk(b'IEND',b''))
for n in sys.argv[1:]:
    crop('shots/kiln-incudela-%s.png'%n,'shots/kiln-incudela-%s-crop.png'%n,600,420,1024,740)
