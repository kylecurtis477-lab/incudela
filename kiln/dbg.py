import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
p=(_KILN_REPO + '/examples/user/kiln.cud')
s=open(p).read()
a='    jtext = jbuf\n    parse_journal()\n    if err_line != 0:'
print(s.count(a))
b='''    jtext = jbuf
    out("kiln: jlen ")
    out_u64(jlen)
    out(" bytes:")
    di: u64 = 0
    while di < jlen and di < 80:
        out_u64(mem_get8(jbuf + di))
        out(" ")
        di += 1
    out("\\n")
    flush()
    parse_journal()
    if err_line != 0:'''
s=s.replace(a,b)
open(p,'w').write(s)
