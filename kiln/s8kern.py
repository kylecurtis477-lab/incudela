import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
import sys

def rep(path, a, b):
    s = open(path).read()
    c = s.count(a)
    if c != 1:
        sys.exit(f'count {c} in {path}: {a[:100]!r}')
    open(path, 'w').write(s.replace(a, b, 1))

AW = (_KILN_REPO + '/examples/kernel/appwin.cudi')
PR = (_KILN_REPO + '/examples/kernel/proc.cudi')

rep(AW,
'''def kslot_name(i: u64) -> ptr[u8]:
    if i == 0:
        return "kiln_a.jnl"
    return "kiln_b.jnl"

@unsafe
def kslot_scan():
    i: u64 = 0
    while i < 2:
        kslot_ok[i] = 0
        kslot_gen[i] = 0
        kslot_len[i] = 0
        slot = ffs_find(kslot_name(i))''',
'''def kslot_name(doc: u64, i: u64) -> ptr[u8]:
    if doc == 1:
        if i == 0:
            return "kiln2a.jnl"
        return "kiln2b.jnl"
    if doc == 2:
        if i == 0:
            return "kiln3a.jnl"
        return "kiln3b.jnl"
    if doc == 3:
        if i == 0:
            return "kiln4a.jnl"
        return "kiln4b.jnl"
    if i == 0:
        return "kiln_a.jnl"
    return "kiln_b.jnl"

@unsafe
def kslot_scan(doc: u64):
    i: u64 = 0
    while i < 2:
        kslot_ok[i] = 0
        kslot_gen[i] = 0
        kslot_len[i] = 0
        slot = ffs_find(kslot_name(doc, i))''')

rep(AW,
'''@unsafe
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
    vstore8(b, 75)
    vstore8(b + 1, 73)
    vstore8(b + 2, 76)
    vstore8(b + 3, 78)
    vstore8(b + 4, 74)
    vstore8(b + 5, 82)
    vstore8(b + 6, 50)
    vstore8(b + 7, 0)
    vstore64(b + 8, gen)
    vstore64(b + 16, n)
    vstore64(b + 24, kfnv(b + 32, n))
    total = n + 32
    slot = ffs_find(kslot_name(target))
    ok: u64 = 1
    if slot == FFS_NI:
        if ffs_create(kslot_name(target), total, 0, ptr[u8](b)) == 0:
            ok = 0''',
'''@unsafe
def sys_kiln_save(win: u64, src: u64, n: u64, doc: u64) -> u64:
    if app_owner(win) == 0:
        return EBADF
    if ffs_ok == 0:
        return EROFS
    if n == 0 or n > KSAVE_MAX or doc > 3:
        return EINVAL
    if user_ptr_ok(src, n) == 0:
        return EFAULT
    b = u64(addr(ksave_buf[0]))
    if copy_user(b + 32, src, n) != 0:
        return EFAULT
    ffs_lock()
    kslot_scan(doc)
    newest = kslot_newest()
    target: u64 = 0
    gen: u64 = 1
    if newest != 2:
        target = 1 - newest
        gen = kslot_gen[newest] + 1
    vstore8(b, 75)
    vstore8(b + 1, 73)
    vstore8(b + 2, 76)
    vstore8(b + 3, 78)
    vstore8(b + 4, 74)
    vstore8(b + 5, 82)
    vstore8(b + 6, 50)
    vstore8(b + 7, 0)
    vstore64(b + 8, gen)
    vstore64(b + 16, n)
    vstore64(b + 24, kfnv(b + 32, n))
    total = n + 32
    slot = ffs_find(kslot_name(doc, target))
    ok: u64 = 1
    if slot == FFS_NI:
        if ffs_create(kslot_name(doc, target), total, 0, ptr[u8](b)) == 0:
            ok = 0''')

rep(AW,
'''@unsafe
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
    slot = ffs_find(kslot_name(newest))''',
'''@unsafe
def sys_kiln_load(win: u64, dst: u64, max: u64, doc: u64) -> u64:
# copies the newest valid journal for slot doc (0..3) into the user buffer; returns its length, 0 when nothing is saved
    if app_owner(win) == 0:
        return EBADF
    if ffs_ok == 0:
        return EROFS
    if doc > 3:
        return EINVAL
    ffs_lock()
    kslot_scan(doc)
    newest = kslot_newest()
    if newest == 2:
        ffs_unlock()
        return 0
    slot = ffs_find(kslot_name(doc, newest))''')

rep(PR,
'''        return sys_kiln_save(a, b, c)
    if num == 437:
        return sys_kiln_load(a, b, c)''',
'''        return sys_kiln_save(a, b, c, d)
    if num == 437:
        return sys_kiln_load(a, b, c, d)''')

print('stage 8 kernel multi-slot patch ok')
