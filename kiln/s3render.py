import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
import sys
p=(_KILN_REPO + '/examples/user/kiln.cud')
s=open(p).read()
def rep(a,b,cnt=1):
    global s
    if s.count(a)!=cnt: sys.exit('count %d: %r'%(s.count(a),a[:90]))
    s=s.replace(a,b)
rep('SW = 960\nSH = 640\n','SW = 480   # stage 3: render at native resolution; antialiasing is a post-process\nSH = 320\n')
# downsample -> copy + edge-aware smoothing
a=s.index('@unsafe\ndef downsample():')
b=s.index('@unsafe\ndef render():')
s=s[:a]+'''@unsafe
def downsample():
# copy the frame, then smooth only pixels that sit on an edge (differ from a neighbour by more than a threshold)
    fp: ptr[u32] = ptr[u32](fb)
    sp2: ptr[u32] = ptr[u32](ss)
    i: u64 = 0
    while i < KW * KH:
        fp[i] = sp2[i]
        i += 1
    if aa_on == 0:
        return
    y: u64 = 1
    while y < KH - 1:
        x: u64 = 1
        while x < KW - 1:
            c = u64(sp2[y * KW + x])
            l = u64(sp2[y * KW + x - 1])
            r = u64(sp2[y * KW + x + 1])
            u = u64(sp2[(y - 1) * KW + x])
            d = u64(sp2[(y + 1) * KW + x])
            edge: u64 = 0
            if cdiff(c, l) > 28 or cdiff(c, r) > 28 or cdiff(c, u) > 28 or cdiff(c, d) > 28:
                edge = 1
            if edge != 0:
                rr = (((c >> 16) & 255) * 4 + ((l >> 16) & 255) + ((r >> 16) & 255) + ((u >> 16) & 255) + ((d >> 16) & 255)) / 8
                gg = (((c >> 8) & 255) * 4 + ((l >> 8) & 255) + ((r >> 8) & 255) + ((u >> 8) & 255) + ((d >> 8) & 255)) / 8
                bb = ((c & 255) * 4 + (l & 255) + (r & 255) + (u & 255) + (d & 255)) / 8
                fp[y * KW + x] = u32((rr << 16) | (gg << 8) | bb)
            x += 1
        y += 1

def cdiff(a: u64, b: u64) -> u64:
    d: u64 = 0
    s1: i64 = 0
    sh: u64 = 0
    while sh <= 16:
        va = i64((a >> sh) & 255)
        vb = i64((b >> sh) & 255)
        dd = va - vb
        if dd < 0:
            dd = 0 - dd
        if u64(dd) > d:
            d = u64(dd)
        sh += 8
    return d

'''+s[b:]
# incremental triangle rasterizer
a=s.index('@unsafe\ndef tri(')
b=s.index('\nview_yaw: f64')
s=s[:a]+'''@unsafe
def tri(ax: f64, ay: f64, az: f64, bx: f64, by: f64, bz: f64, cx: f64, cy: f64, cz: f64):
# incremental edge functions: three additions per pixel instead of recomputing the edge equations
    area: f64 = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    if area == 0.0:
        return
    minx: i64 = i64(ax)
    if i64(bx) < minx:
        minx = i64(bx)
    if i64(cx) < minx:
        minx = i64(cx)
    maxx: i64 = i64(ax) + 1
    if i64(bx) + 1 > maxx:
        maxx = i64(bx) + 1
    if i64(cx) + 1 > maxx:
        maxx = i64(cx) + 1
    miny: i64 = i64(ay)
    if i64(by) < miny:
        miny = i64(by)
    if i64(cy) < miny:
        miny = i64(cy)
    maxy: i64 = i64(ay) + 1
    if i64(by) + 1 > maxy:
        maxy = i64(by) + 1
    if i64(cy) + 1 > maxy:
        maxy = i64(cy) + 1
    if minx < 0:
        minx = 0
    if miny < 0:
        miny = 0
    if maxx > i64(SW):
        maxx = i64(SW)
    if maxy > i64(SH):
        maxy = i64(SH)
    if minx >= maxx or miny >= maxy:
        return
    px0: f64 = f64(minx) + 0.5
    py0: f64 = f64(miny) + 0.5
    # w0 tests edge b->c, w1 edge c->a, w2 edge a->b
    r0: f64 = (cx - bx) * (py0 - by) - (cy - by) * (px0 - bx)
    r1: f64 = (ax - cx) * (py0 - cy) - (ay - cy) * (px0 - cx)
    r2: f64 = (bx - ax) * (py0 - ay) - (by - ay) * (px0 - ax)
    sx0: f64 = 0.0 - (cy - by)
    sy0: f64 = cx - bx
    sx1: f64 = 0.0 - (ay - cy)
    sy1: f64 = ax - cx
    sx2: f64 = 0.0 - (by - ay)
    sy2: f64 = bx - ax
    ia: f64 = 1.0 / area
    y = miny
    while y < maxy:
        w0 = r0
        w1 = r1
        w2 = r2
        x = minx
        while x < maxx:
            inside: u64 = 0
            if area > 0.0 and w0 >= 0.0 and w1 >= 0.0 and w2 >= 0.0:
                inside = 1
            if area < 0.0 and w0 <= 0.0 and w1 <= 0.0 and w2 <= 0.0:
                inside = 1
            if inside != 0:
                z: f64 = (w0 * az + w1 * bz + w2 * cz) * ia
                put_px(u64(x), u64(y), tri_col, z)
            w0 = w0 + sx0
            w1 = w1 + sx1
            w2 = w2 + sx2
            x += 1
        r0 = r0 + sy0
        r1 = r1 + sy1
        r2 = r2 + sy2
        y += 1
'''+s[b:]
open(p,'w').write(s)
print('ok')
