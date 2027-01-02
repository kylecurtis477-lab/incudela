import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
K = (_KILN_REPO + '/examples/kernel/')
p1 = K + 'gfx.cudi'
s1 = open(p1).read()
a1 = '    sti()  # Kiln stage 4: kernel.cud calls cli() before fb_consistent(); re-enable IRQs on cpu0 so NVMe MSI-X wakes sleeping reads\n'
assert s1.count(a1) == 1
open(p1, 'w').write(s1.replace(a1, ''))

p2 = K + 'kernel.cud'
s2 = open(p2).read()
a2 = '    if desktop_wanted() != 0:\n        desktop_show()'
b2 = '    if desktop_wanted() != 0:\n        sti()  # Kiln stage 4: re-enable IRQs on cpu0 after fb_consistent() so NVMe MSI-X wakes sleeping reads\n        desktop_show()'
assert s2.count(a2) == 1
open(p2, 'w').write(s2.replace(a2, b2, 1))
print('moved sti to kernel.cud')
