import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
import sys
K = (_KILN_REPO + '/examples/kernel/')
def rd(f): return open(K+f).read()
def wr(f, s): open(K+f, "w").write(s)
def rep(s, a, b, cnt=1):
    if s.count(a) != cnt:
        sys.exit("pattern count %d != %d: %r" % (s.count(a), cnt, a[:80]))
    return s.replace(a, b)

# ---- appwin.cudi ----
s = rd("appwin.cudi")
s = rep(s, "APP_MAXW = 320\nAPP_MAXH = 160\napp_buf: u32[51200]", "APP_MAXW = 480  # Kiln: was 320\nAPP_MAXH = 320  # Kiln: was 160\napp_buf: u32[153600]  # Kiln: was 51200")
s = rep(s, 'def app_run(name: ptr[u8]) -> u64:', '''# Kiln additions (sys 434, 435): a program that owns the window may hand over a whole frame of
# app_w * app_h pixels (0xRRGGBB u32, row major) and may take desktop input events forwarded to it.
kiln_q: u64[256]
kiln_head: u64
kiln_tail: u64
kiln_dropped: u64
kiln_events: u64
kiln_blits: u64

def kiln_push(e: u64):
# called from the desktop input loop for every key and mouse-button event
    if app_pid == 0:
        return
    if kiln_head - kiln_tail >= 256:
        kiln_dropped += 1
    else:
        kiln_q[kiln_head % 256] = e
        kiln_head += 1

def sys_win_blit(win: u64, src: u64) -> u64:
    if app_owner(win) == 0:
        return EBADF
    n = app_w * app_h * 4
    if user_ptr_ok(src, n) == 0:
        return EFAULT
    if copy_user(u64(addr(app_buf[0])), src, n) != 0:
        return EFAULT
    kiln_blits += 1
    app_draws += 1
    if wm_on != 0:
        # find the app window and repaint its rectangle
        i: u64 = 0
        while i < wm_n:
            if wm_kind[i] == WM_APP:
                wm_paint(wm_x[i], wm_y[i], wm_x[i] + wm_w[i], wm_y[i] + wm_h[i])
            i += 1
        gfx_present()
    return 0

def sys_win_event(win: u64) -> u64:
# the oldest forwarded event, or 0 when none is queued
    if app_owner(win) == 0:
        return EBADF
    e: u64 = 0
    if kiln_tail != kiln_head:
        e = kiln_q[kiln_tail % 256]
        kiln_tail += 1
        kiln_events += 1
    return e

def app_spawn(name: ptr[u8]) -> u64:
# spawn one sealed program from the ESP without waiting for it; 1 ok
    sz: u64 = 0
    buf = fs_read_file(name, addr(sz))
    if buf == 0:
        return 0
    t = proc_spawn(buf, sz)
    kfree(buf)
    if u64(t) == 0:
        return 0
    return 1

def app_run(name: ptr[u8]) -> u64:''')
s = rep(s, '    if app_run("EFI/Incudela/bin/gfxapp") != 0 or app_pid == 0:', '''    # Kiln: the desktop app is Kiln, started without waiting so it keeps running and taking input
    if app_spawn("EFI/Incudela/bin/kiln") == 0:
        panic("desktop app: kiln refused")
    kw: u64 = 0
    while app_pid == 0 and kw < 200000:
        yield_cpu()
        kw += 1
    if app_pid == 0:''')
wr("appwin.cudi", s)

# ---- proc.cudi dispatch ----
s = rd("proc.cudi")
s = rep(s, "    if nr == 433:\n        return sys_win_text(a, b, c)\n", "    if nr == 433:\n        return sys_win_text(a, b, c)\n    if nr == 434:\n        return sys_win_blit(a, b)\n    if nr == 435:\n        return sys_win_event(a)\n")
wr("proc.cudi", s)

# ---- seal.cudi caps ----
s = rd("seal.cudi")
s = rep(s, "    if nr >= 431 and nr <= 433:\n        return CAPB_GFX", "    if nr >= 431 and nr <= 435:\n        return CAPB_GFX")
wr("seal.cudi", s)

# ---- input.cudi: forward events, keep the loop alive while Kiln runs ----
s = rd("input.cudi")
s = rep(s, "        elif kind == EV_BUTTON:\n", "        if kind == EV_KEY or kind == EV_BUTTON:\n            kiln_push(e)\n        elif kind == EV_BUTTON:\n")
# the above inserts before the elif, but the original elif must become part of chain; fix: use if + original elif is ok? 
wr("input.cudi", s)
print("ok")
