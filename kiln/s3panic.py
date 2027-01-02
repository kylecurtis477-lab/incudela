import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
import sys
K=(_KILN_REPO + '/examples/kernel/')
def rep(f,a,b):
    s=open(K+f).read()
    if s.count(a)!=1: sys.exit('count %d in %s: %r'%(s.count(a),f,a[:80]))
    open(K+f,'w').write(s.replace(a,b))
rep('appwin.cudi', '''    # Kiln: the desktop app is Kiln, started without waiting so it keeps running and taking input
    if app_spawn("EFI/Incudela/bin/kiln") == 0:
        panic("desktop app: kiln refused")
    kw: u64 = 0
    while app_pid == 0 and kw < 200000:
        yield_cpu()
        kw += 1
    if app_pid == 0:
        panic("desktop app: gfxapp failed")
''', '''    # Kiln stage 3: Kiln is started later, by kiln_late_start() after the boot-time console check,
    # so its startup output (which grows when a saved scene is restored) cannot race that check.
''')
s=open(K+'appwin.cudi').read()
s += '''
def kiln_late_start():
# Kiln stage 3: start Kiln after the console consistency check and before the compositor lays out windows
    if app_spawn("EFI/Incudela/bin/kiln") == 0:
        panic("desktop app: kiln refused")
    kw: u64 = 0
    while app_pid == 0 and kw < 2000000:
        yield_cpu()
        kw += 1
    if app_pid == 0:
        panic("desktop app: gfxapp failed")
'''
open(K+'appwin.cudi','w').write(s)
rep('gfx.cudi', '''    wm_start()
''', '''    if desktop_wanted() != 0:
        kiln_late_start()
    wm_start()
''')
print('ok')
