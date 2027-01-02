import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
p=(_KILN_REPO + '/examples/user/kiln.cud')
s=open(p).read()
a='    parser_tests()\n'
assert s.count(a)==1
b='''    out("kiln: after copy jlen ")
    out_u64(jlen)
    out("\\n")
    flush()
'''
s=s.replace(a,b+a)
open(p,'w').write(s)
