import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
p=(_KILN_REPO + '/examples/user/kiln.cud')
s=open(p).read()
def rep(a,b):
    global s
    assert s.count(a)==1, (s.count(a), a)
    s=s.replace(a,b)

rep('''def centroid(o: u64, axis: u64) -> f64:
    s: f64 = 0.0
    v: u64 = 0
    n = onv[o]
    while v < n:
        s = s + ov[o * 78 + v * 3 + axis]
        v += 1
    return s / f64(n)''', '''def centroid(o: u64, axis: u64) -> f64:
# centre of the object's bounding box (the pivot for rotate and scale)
    v: u64 = 0
    n = onv[o]
    lo = ov[o * 78 + axis]
    hi = lo
    while v < n:
        x = ov[o * 78 + v * 3 + axis]
        if x < lo:
            lo = x
        if x > hi:
            hi = x
        v += 1
    return (lo + hi) / 2.0''')

rep('''    if append_line(p, n) != 0:
        replay(head)
        sel = nnames - 1
        q = u64(addr(status[0]))''', '''    if append_line(p, n) != 0:
        replay(head)
        sel = nnames - 1
        # place the new object beside the demo scene, on the grid, as its own journal entry
        spot = (added_n - 1) % 6
        px: f64 = 3.0
        pz: f64 = 0.0 - 2.6 + f64(spot) * 1.3
        if spot >= 3:
            px = 0.0 - 3.0
            pz = 0.0 - 2.6 + f64(spot - 3) * 1.3
        q2 = u64(addr(linebuf[0]))
        m2 = put_str(q2, 0, "move name=")
        m2 = put_str(q2, m2, name_ptr(sel))
        m2 = put_str(q2, m2, " dx=")
        m2 = put_num(q2, m2, px)
        m2 = put_str(q2, m2, " dy=0.7 dz=")
        m2 = put_num(q2, m2, pz)
        mem_set8(q2 + m2, 10)
        m2 += 1
        append_line(q2, m2)
        replay(head)
        q = u64(addr(status[0]))''')

rep('''    jcopy_in(loadbuf, r)
    parse_journal()''', '''    if r < JCAP:
        mem_set8(loadbuf + r, 0)
    jcopy_in(loadbuf, r)
    parse_journal()''')
open(p,'w').write(s)
print('ok')
