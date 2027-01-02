import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
import sys
p=(_KILN_REPO + '/examples/user/kiln.cud')
s=open(p).read()
a='''    c_full = checksum()
    saved = head'''
assert s.count(a)==1
b='''    pt0 = rdtsc()
    pi: u64 = 0
    while pi < 5:
        clear_ss()
        pi += 1
    pt1 = rdtsc()
    pi = 0
    while pi < 5:
        draw_grid()
        pi += 1
    pt2 = rdtsc()
    pi = 0
    while pi < 5:
        downsample()
        pi += 1
    pt3 = rdtsc()
    out("kiln: profile clear ")
    out_u64((pt1 - pt0) / 5)
    out(" grid ")
    out_u64((pt2 - pt1) / 5)
    out(" downsample ")
    out_u64((pt3 - pt2) / 5)
    out("\\n")
    flush()
    render()
''' + a
s=s.replace(a,b)
open(p,'w').write(s)
print('ok')
