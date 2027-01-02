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
# cylinder centres
rep('''            setv(o, CYL_N + v, hx * kcos(ang), hy, hz * ksin(ang))
            v += 1
        onv[o] = CYL_N * 2''','''            setv(o, CYL_N + v, hx * kcos(ang), hy, hz * ksin(ang))
            v += 1
        setv(o, CYL_N * 2, 0.0, 0.0 - hy, 0.0)
        setv(o, CYL_N * 2 + 1, 0.0, hy, 0.0)
        onv[o] = CYL_N * 2 + 2''')
rep('''            emit(o, CYL_N + k, CYL_N + k2, CYL_N, base)
            emit(o, k, k2, 0, base)''','''            emit(o, CYL_N + k, CYL_N + k2, CYL_N * 2 + 1, base)
            emit(o, k2, k, CYL_N * 2, base)''')
# project centres: cylinder caps included, bbox centre unaffected
# spawn in view
rep('''        spot = (added_n - 1) % 6
        px: f64 = 3.0
        pz: f64 = 0.0 - 2.6 + f64(spot) * 1.3
        if spot >= 3:
            px = 0.0 - 3.0
            pz = 0.0 - 2.6 + f64(spot - 3) * 1.3''','''        spot = (added_n - 1) % 6
        px: f64 = 0.0 - 2.4 + f64(spot) * 1.2
        pz: f64 = 2.6
        if spot >= 3:
            px = 0.0 - 2.4 + f64(spot - 3) * 1.2
            pz = 0.0 - 2.8''')
# pick scale
rep('''            sx = proj_x(centroid(o, 0), centroid(o, 1), centroid(o, 2)) / 2.0
            sy = proj_y(centroid(o, 0), centroid(o, 1), centroid(o, 2)) / 2.0''','''            sx = proj_x(centroid(o, 0), centroid(o, 1), centroid(o, 2))
            sy = proj_y(centroid(o, 0), centroid(o, 1), centroid(o, 2))''')
# object list follows selection
a=s.index('    # list up to 5 live objects')
b=s.index('    # status bar')
s=s[:a]+'''    # list up to 5 live objects, scrolled so the selection is visible
    live: u64[256]
    nl: u64 = 0
    selpos: u64 = 0
    o: u64 = 0
    while o < nnames:
        if obj_on[o] != 0:
            if o == sel:
                selpos = nl
            live[nl] = o
            nl += 1
        o += 1
    first: u64 = 0
    if sel != 999 and selpos >= 5:
        first = selpos - 4
    y: u64 = 239
    shown: u64 = 0
    li = first
    while li < nl and shown < 5:
        o = live[li]
        col2 = C_TEXT
        if o == sel:
            col2 = C_ACCENT
            rect(4, y - 1, PANEL - 8, 9, 0x303850)
        draw_text(8, y, name_ptr(o), col2)
        y += 10
        shown += 1
        li += 1
    if first > 0:
        draw_text(PANEL - 14, 228, "^", C_DIM)
'''+s[b:]
# load confirmation
rep('''@unsafe
def do_load(quiet: u64) -> u64:''','''load_armed: u64

@unsafe
def request_load():
    if dirty != 0 and load_armed == 0:
        load_armed = 1
        set_status("Unsaved changes: load again to discard", 1)
        return
    load_armed = 0
    do_load(0)

@unsafe
def do_load(quiet: u64) -> u64:''')
rep('''        do_load(0)
    elif e == 0 and (code == 0x0C''','''        request_load()
    elif e == 0 and (code == 0x0C''')
rep('''    elif id == 12:
        do_load(0)''','''    elif id == 12:
        request_load()''')
# any other key cancels the pending confirmation
rep('''    if pressed == 0:
        return
    changed: u64 = 1
''','''    if pressed == 0:
        return
    if not (e == 0 and code == 0x26):
        load_armed = 0
    changed: u64 = 1
''')
open(p,'w').write(s)
print('ok')
