import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
p=(_KILN_REPO + '/examples/user/kiln.cud')
s=open(p).read()
a='''    hw = text_w(hint)
    draw_text(KW - 6 - hw, KH - STATUS_H + 6, hint, C_DIM)'''
assert s.count(a)==1
s=s.replace(a,'''    hw = text_w(hint)
    if 6 + text_w(addr(status[0])) + 12 < KW - 6 - hw:
        draw_text(KW - 6 - hw, KH - STATUS_H + 6, hint, C_DIM)''')
open(p,'w').write(s)
print('ok')
