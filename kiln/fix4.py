import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
p=(_KILN_REPO + '/examples/user/kiln.cud')
s=open(p).read()
a='''            quad(o, k, k2, CYL_N + k2, CYL_N + k, base)
            emit(o, CYL_N + k, CYL_N + k2, CYL_N, base)
            emit(o, k2, k, 0, base)'''
assert s.count(a)==1
s=s.replace(a,'''            quad(o, k, CYL_N + k, CYL_N + k2, k2, base)
            emit(o, CYL_N + k, CYL_N + k2, CYL_N, base)
            emit(o, k, k2, 0, base)''')
open(p,'w').write(s)
print('ok')
