import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
p=(_KILN_REPO + '/examples/user/kiln.cud')
s=open(p).read()
a='            emit(o, CYL_N + k, CYL_N + k2, CYL_N * 2 + 1, base)\n            emit(o, k2, k, CYL_N * 2, base)\n'
b='            emit(o, CYL_N + k2, CYL_N + k, CYL_N * 2 + 1, base)\n            emit(o, k, k2, CYL_N * 2, base)\n'
assert s.count(a)==1
open(p,'w').write(s.replace(a,b))
print('flipped')
