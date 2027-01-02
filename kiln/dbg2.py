import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
p=(_KILN_REPO + '/examples/user/kiln.cud')
s=open(p).read()
a='    out("kiln: jlen ")\n'
assert s.count(a)==1
b='''    q = u64(journal)
    qn: u64 = 0
    while mem_get8(q + qn) != 0 and qn < 5000:
        qn += 1
    out("kiln: literal len ")
    out_u64(qn)
    out(" byte67 ")
    out_u64(mem_get8(q + 67))
    out(" jbuf byte67 ")
    out_u64(mem_get8(jbuf + 67))
    out("\\n")
    flush()
'''
s=s.replace(a,b+a)
open(p,'w').write(s)
print('done')
