import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))

import sys
K = (_KILN_REPO + '/examples/kernel/')
def rd(f): return open(K+f).read()
def wr(f, s): open(K+f, "w").write(s)
def rep(s, a, b):
    if s.count(a) != 1:
        sys.exit("pattern count %d: %r" % (s.count(a), a[:90]))
    return s.replace(a, b)

s = rd("appwin.cudi")
s = rep(s, "def sys_win_event(win: u64) -> u64:", r'''# Kiln stage 2: saved journals on Incudela FS (the only writable filesystem; NVMe GPT partition).
# Crash-safe save: two slots, kiln_a.jnl and kiln_b.jnl. A record is a 32-byte header
# ("KILNJR2", generation, length, FNV-1a checksum, reserved) followed by the journal text.
# A save writes the slot that does not hold the newest valid record, so a crash or power loss
# during the write leaves the previous record intact. Load returns the newest valid record.
KSAVE_MAX = 32768
ksave_buf: u8[32800]
kslot_gen: u64[2]
kslot_ok: u64[2]
kslot_len: u64[2]

def kfnv(p: u64, n: u64) -> u64:
    h: u64 = 14695981039346656037
    i: u64 = 0
    while i < n:
        h = (h ^ mem_get8(p + i)) * 1099511628211
        i += 1
    return h

def kslot_name(i: u64) -> ptr[u8]:
    if i == 0:
        return "kiln_a.jnl"
    return "kiln_b.jnl"

def kslot_scan():
    i: u64 = 0
    while i < 2:
        kslot_ok[i] = 0
        kslot_gen[i] = 0
        kslot_len[i] = 0
        slot = ffs_find(kslot_name(i))
        if slot != FFS_NI:
            size = ffs_it[slot * 8 + 5]
            if size >= 32 and size <= KSAVE_MAX + 32:
                n = ffs_kread(slot, 0, ksave_buf[0:size])
                b = u64(addr(ksave_buf[0]))
                if n == size and mem_get8(b) == 75 and mem_get8(b + 1) == 73 and mem_get8(b + 2) == 76 and mem_get8(b + 3) == 78:
                    gen = load64(b + 8)
                    ln = load64(b + 16)
                    ck = load64(b + 24)
                    if ln + 32 == size and kfnv(b + 32, ln) == ck:
                        kslot_ok[i] = 1
                        kslot_gen[i] = gen
                        kslot_len[i] = ln
        i += 1

def kslot_newest() -> u64:
# 0 or 1, or 2 when neither slot holds a valid record
    if kslot_ok[0] != 0 and (kslot_ok[1] == 0 or kslot_gen[0] >= kslot_gen[1]):
        return 0
    if kslot_ok[1] != 0:
        return 1
    return 2

def sys_kiln_save(win: u64, src: u64, n: u64) -> u64:
    if app_owner(win) == 0:
        return EBADF
    if ffs_ok == 0:
        return EROFS
    if n == 0 or n > KSAVE_MAX:
        return EINVAL
    if user_ptr_ok(src, n) == 0:
        return EFAULT
    b = u64(addr(ksave_buf[0]))
    if copy_user(b + 32, src, n) != 0:
        return EFAULT
    ffs_lock()
    kslot_scan()
    newest = kslot_newest()
    target: u64 = 0
    gen: u64 = 1
    if newest != 2:
        target = 1 - newest
        gen = kslot_gen[newest] + 1
    mem_set8(b, 75)
    mem_set8(b + 1, 73)
    mem_set8(b + 2, 76)
    mem_set8(b + 3, 78)
    mem_set8(b + 4, 74)
    mem_set8(b + 5, 82)
    mem_set8(b + 6, 50)
    mem_set8(b + 7, 0)
    store64(b + 8, gen)
    store64(b + 16, n)
    store64(b + 24, kfnv(b + 32, n))
    total = n + 32
    slot = ffs_find(kslot_name(target))
    ok: u64 = 1
    if slot == FFS_NI:
        if ffs_create(kslot_name(target), total, 0, ptr[u8](b)) == 0:
            ok = 0
    else:
        if ffs_grow(slot, total) == 0:
            ok = 0
        elif ffs_kwrite(slot, 0, ksave_buf[0:total]) != total:
            ok = 0
        elif ffs_commit() == 0:
            ok = 0
    ffs_unlock()
    if ok == 0:
        return EIO
    return gen

def sys_kiln_load(win: u64, dst: u64, max: u64) -> u64:
# copies the newest valid journal into the user buffer; returns its length, 0 when nothing is saved
    if app_owner(win) == 0:
        return EBADF
    if ffs_ok == 0:
        return EROFS
    ffs_lock()
    kslot_scan()
    newest = kslot_newest()
    if newest == 2:
        ffs_unlock()
        return 0
    slot = ffs_find(kslot_name(newest))
    ln = kslot_len[newest]
    if ln > max:
        ffs_unlock()
        return EINVAL
    size = ln + 32
    n = ffs_kread(slot, 0, ksave_buf[0:size])
    ffs_unlock()
    if n != size:
        return EIO
    if ln == 0:
        return 0
    if user_ptr_ok(dst, ln) == 0:
        return EFAULT
    if copy_user(dst, u64(addr(ksave_buf[0])) + 32, ln) != 0:
        return EFAULT
    return ln

def sys_win_event(win: u64) -> u64:''')
wr("appwin.cudi", s)

s = rd("proc.cudi")
s = rep(s, "    if nr == 435:\n        return sys_win_event(a)\n", "    if nr == 435:\n        return sys_win_event(a)\n    if nr == 436:\n        return sys_kiln_save(a, b, c)\n    if nr == 437:\n        return sys_kiln_load(a, b, c)\n")
wr("proc.cudi", s)

s = rd("seal.cudi")
s = rep(s, "    if nr >= 431 and nr <= 435:\n        return CAPB_GFX", "    if nr >= 431 and nr <= 437:\n        return CAPB_GFX")
wr("seal.cudi", s)

s = rd("wm.cudi")
s = rep(s, "wm_add(WM_APP, 600, 420, app_w + 2, app_h + WM_TB + 1)", "wm_add(WM_APP, 536, 384, app_w + 2, app_h + WM_TB + 1)  # Kiln stage 2: fully on screen above the taskbar")
wr("wm.cudi", s)

s = rd("input.cudi")
s = rep(s, "        if kind == EV_KEY or kind == EV_BUTTON:\n            kiln_push(e)\n",
"        if kind == EV_KEY or kind == EV_BUTTON or kind == EV_MOVE:\n            kiln_push(kiln_pack(e))\n")
s = rep(s, "def desktop_input():", """def kiln_pack(e: u64) -> u64:
# button events carry the cursor position so an app can hit-test clicks
    if (e & 0xFF) == EV_BUTTON:
        return (e & 0xFFFFFFFF) | ((cur_x & 0xFFFF) << 32) | ((cur_y & 0xFFFF) << 48)
    return e

def desktop_input():""")
wr("input.cudi", s)
print("ok")
