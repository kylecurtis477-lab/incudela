import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
p=(_KILN_REPO + '/examples/user/kiln.cud')
L=open(p).read().split('\n')
out=[]
skip=0
i=0
# remove debug blocks by markers
s='\n'.join(L)
import re
# remove after-copy debug
s=s.replace('''    out("kiln: after copy jlen ")
    out_u64(jlen)
    out("\\n")
    flush()
''','')
start=s.index('    out("kiln: literal len ")')
end=s.index('    out("kiln: jlen ")')
s=s[:start]+s[end:]
start=s.index('    out("kiln: jlen ")')
end=s.index('    parse_journal()\n    if err_line != 0:')
s=s[:start]+s[end:]
s=s.replace('''    parser_tests()
    jtext = jbuf
''','''    parser_tests()
    jtext = jbuf
    jlen = 0
    while mem_get8(jbuf + jlen) != 0:
        jlen += 1
''')
open(p,'w').write(s)
print('ok')
