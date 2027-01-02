import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
import sys

def rep(path, a, b):
    s = open(path).read()
    c = s.count(a)
    if c != 1:
        sys.exit(f'count {c} in {path}: {a[:90]!r}')
    open(path, 'w').write(s.replace(a, b, 1))

K = (_KILN_REPO + '/examples/kernel/')

# 1. input.cudi: window-relative cursor coords in kiln_pack
rep(K + 'input.cudi',
'''def kiln_pack(e: u64) -> u64:
# button events carry the cursor position so an app can hit-test clicks
    if (e & 0xFF) == EV_BUTTON:
        return (e & 0xFFFFFFFF) | ((cur_x & 0xFFFF) << 32) | ((cur_y & 0xFFFF) << 48)
    return e''',
'''def kiln_pack(e: u64) -> u64:
# button events carry window-relative signed 16-bit cursor coords so clicks stay accurate after dragging
    if (e & 0xFF) == EV_BUTTON:
        wx: u64 = 0
        wy: u64 = 0
        i: u64 = 0
        while i < wm_n:
            if wm_kind[i] == WM_APP:
                wx = wm_x[i] + 1
                wy = wm_y[i] + WM_TB
                break
            i += 1
        rx = (cur_x - wx) & 0xFFFF
        ry = (cur_y - wy) & 0xFFFF
        return (e & 0xFFFFFFFF) | (rx << 32) | (ry << 48)
    return e''')

# 2. appwin.cudi: sys_kiln_export (syscall 438: kind 0 = kiln.obj, kind 1 = kiln.stl)
rep(K + 'appwin.cudi',
'''def sys_win_event(win: u64) -> u64:''',
'''@unsafe
def sys_kiln_export(win: u64, src: u64, n: u64, kind: u64) -> u64:
# Kiln stage 5: write raw exported mesh bytes to kiln.obj (kind=0) or kiln.stl (kind=1) on Incudela FS
    if app_owner(win) == 0:
        return EBADF
    if ffs_ok == 0:
        return EROFS
    if n == 0 or n > KSAVE_MAX:
        return EINVAL
    if user_ptr_ok(src, n) == 0:
        return EFAULT
    b = u64(addr(ksave_buf[0]))
    if copy_user(b, src, n) != 0:
        return EFAULT
    nm: ptr[u8] = "kiln.obj"
    if kind == 1:
        nm = "kiln.stl"
    ffs_lock()
    slot = ffs_find(nm)
    ok: u64 = 1
    if slot == FFS_NI:
        if ffs_create(nm, n, 0, ptr[u8](b)) == 0:
            ok = 0
    else:
        if n > ffs_it[slot * 8 + 5]:
            if ffs_grow(slot, n) == 0:
                ok = 0
        if ok != 0:
            if ffs_kwrite(slot, 0, ksave_buf[0:n]) != n:
                ok = 0
            else:
                ffs_it[slot * 8 + 5] = n
                if ffs_commit() == 0:
                    ok = 0
    ffs_unlock()
    if ok == 0:
        return EIO
    return n

def sys_win_event(win: u64) -> u64:''')

# 3. proc.cudi & seal.cudi: dispatch and allow syscall 438 under CAPB_GFX
rep(K + 'proc.cudi',
'''    if nr == 437:
        return sys_kiln_load(a, b, c)''',
'''    if nr == 437:
        return sys_kiln_load(a, b, c)
    if nr == 438:
        return sys_kiln_export(a, b, c, d)''')

rep(K + 'seal.cudi',
'''    if nr >= 431 and nr <= 437:''',
'''    if nr >= 431 and nr <= 438:''')

# 4. kiln.cud: all Stage 5 features
P = (_KILN_REPO + '/examples/user/kiln.cud')

# 4a. Journal arrays for op_x, op_y, op_z and op kind 10 (color)
rep(P,
'''# kinds: 1 add_box, 2 move, 3 rotate, 4 scale, 5 camera, 6 disable, 7 delete, 8 add_pyramid, 9 add_cylinder
MAXOPS = 2048
MAXOBJ = 256
MAXV = 26
op_kind: u64[2048]
op_obj: u64[256 * 8]''' if False else '''# kinds: 1 add_box, 2 move, 3 rotate, 4 scale, 5 camera, 6 disable, 7 delete, 8 add_pyramid, 9 add_cylinder
MAXOPS = 2048
MAXOBJ = 256
MAXV = 26
op_kind: u64[2048]
op_obj: u64[2048]
op_a: f64[2048]
op_b: f64[2048]
op_c: f64[2048]
op_d: f64[2048]''',
'''# kinds: 1 add_box, 2 move, 3 rotate, 4 scale, 5 camera, 6 disable, 7 delete, 8 add_pyramid, 9 add_cylinder, 10 color
MAXOPS = 2048
MAXOBJ = 256
MAXV = 26
op_kind: u64[2048]
op_obj: u64[2048]
op_a: f64[2048]
op_b: f64[2048]
op_c: f64[2048]
op_d: f64[2048]
op_x: f64[2048]
op_y: f64[2048]
op_z: f64[2048]''')

rep(P,
'''            elif tok_is("add_cylinder") != 0:
                kind = 9''',
'''            elif tok_is("add_cylinder") != 0:
                kind = 9
            elif tok_is("color") != 0:
                kind = 10''')

rep(P,
'''            a: f64 = 0.0
            b: f64 = 0.0
            c: f64 = 0.0
            d: f64 = 0.0
            seen: u64 = 0''',
'''            a: f64 = 0.0
            b: f64 = 0.0
            c: f64 = 0.0
            d: f64 = 0.0
            px_: f64 = 0.0
            py_: f64 = 0.0
            pz_: f64 = 0.0
            seen: u64 = 0''')

rep(P,
'''                elif kl == 1 and k0 == 110:
                    kid = 15''',
'''                elif kl == 1 and k0 == 110:
                    kid = 15
                elif kl == 1 and k0 == 120:
                    kid = 16
                elif kl == 1 and k0 == 121:
                    kid = 17
                elif kl == 1 and k0 == 122:
                    kid = 18
                elif kl == 1 and k0 == 99:
                    kid = 19''')

rep(P,
'''                    if kid == 2 or kid == 5 or kid == 8 or kid == 12 or kid == 15:
                        a = num_val
                    elif kid == 3 or kid == 6 or kid == 9 or kid == 13:
                        b = num_val
                    elif kid == 4 or kid == 7 or kid == 10 or kid == 14:
                        c = num_val
                    elif kid == 11:
                        d = num_val''',
'''                    if kid == 2 or kid == 5 or kid == 8 or kid == 12 or kid == 15 or kid == 19:
                        a = num_val
                    elif kid == 3 or kid == 6 or kid == 9 or kid == 13:
                        b = num_val
                    elif kid == 4 or kid == 7 or kid == 10 or kid == 14:
                        c = num_val
                    elif kid == 11:
                        d = num_val
                    elif kid == 16:
                        px_ = num_val
                    elif kid == 17:
                        py_ = num_val
                    elif kid == 18:
                        pz_ = num_val''')

rep(P,
'''                if is_add != 0 or (kind >= 2 and kind <= 4) or kind == 7:''',
'''                if is_add != 0 or (kind >= 2 and kind <= 4) or kind == 7 or kind == 10:''')

rep(P,
'''                op_c[nops] = c
                op_d[nops] = d
                op_line[nops] = line''',
'''                op_c[nops] = c
                op_d[nops] = d
                op_x[nops] = px_
                op_y[nops] = py_
                op_z[nops] = pz_
                op_line[nops] = line''')

# 4b. 8-color palette + ocol_idx + replay support for x/y/z on add and color op
rep(P,
'''ocol: u64[256]
obj_on: u64[256]''',
'''ocol: u64[256]
ocol_idx: u64[256]
obj_on: u64[256]''')

rep(P,
'''def box_col(i: u64) -> u64:
    k = i % 6
    if k == 0:
        return 0xD47A4A
    if k == 1:
        return 0x5A9BD4
    if k == 2:
        return 0x6AB46A
    if k == 3:
        return 0xDCC25A
    if k == 4:
        return 0xB47AD4
    return 0xD46A8A''',
'''def box_col(i: u64) -> u64:
    k = i % 8
    if k == 0:
        return 0xD47A4A
    if k == 1:
        return 0x5A9BD4
    if k == 2:
        return 0x6AB46A
    if k == 3:
        return 0xDCC25A
    if k == 4:
        return 0xB47AD4
    if k == 5:
        return 0xD46A8A
    if k == 6:
        return 0x4AB8B8
    return 0x9BA6B8''')

rep(P,
'''                make_prim(o, t, op_a[i], op_b[i], op_c[i])
                ocol[o] = box_col(o)
                obj_on[o] = 1
                nobj += 1
                live_ops += 1''',
'''                make_prim(o, t, op_a[i], op_b[i], op_c[i])
                if op_x[i] != 0.0 or op_y[i] != 0.0 or op_z[i] != 0.0:
                    v0: u64 = 0
                    while v0 < onv[o]:
                        setv(o, v0, gx(o, v0) + op_x[i], gy(o, v0) + op_y[i], gz(o, v0) + op_z[i])
                        v0 += 1
                ocol_idx[o] = o % 8
                ocol[o] = box_col(ocol_idx[o])
                obj_on[o] = 1
                nobj += 1
                live_ops += 1
            elif k == 10 and obj_on[o] != 0:
                ci: u64 = u64(op_a[i]) % 8
                ocol_idx[o] = ci
                ocol[o] = box_col(ci)
                live_ops += 1''')

# 4c. Single-entry add_prim with x= y= z=
rep(P,
'''    if kind == 1:
        n = put_str(p, n, " sx=1 sy=1 sz=1\\n")
    elif kind == 8:
        n = put_str(p, n, " sx=1.2 sy=1.4 sz=1.2\\n")
    else:
        n = put_str(p, n, " sx=1 sy=1.4 sz=1\\n")
    if append_line(p, n) != 0:
        replay(head)
        sel = nnames - 1
        # place the new object beside the demo scene, on the grid, as its own journal entry
        spot = (added_n - 1) % 6
        px: f64 = 0.0 - 2.4 + f64(spot) * 1.2
        pz: f64 = 2.6
        if spot >= 3:
            px = 0.0 - 2.4 + f64(spot - 3) * 1.2
            pz = 0.0 - 2.8
        q2 = u64(addr(linebuf[0]))
        m2 = put_str(q2, 0, "move name=")
        m2 = put_str(q2, m2, name_ptr(sel))
        m2 = put_str(q2, m2, " dx=")
        m2 = put_num(q2, m2, px)
        m2 = put_str(q2, m2, " dy=0.7 dz=")
        m2 = put_num(q2, m2, pz)
        mem_set8(q2 + m2, 10)
        m2 += 1
        append_line(q2, m2)
        replay(head)
        q = u64(addr(status[0]))
        m = put_str(q, 0, "Added ")
        m = put_str(q, m, name_ptr(sel))
        mem_set8(q + m, 0)''',
'''    spot = (added_n - 1) % 6
    px: f64 = 0.0 - 2.4 + f64(spot) * 1.2
    pz: f64 = 2.6
    if spot >= 3:
        px = 0.0 - 2.4 + f64(spot - 3) * 1.2
        pz = 0.0 - 2.8
    if kind == 1:
        n = put_str(p, n, " sx=1 sy=1 sz=1 x=")
    elif kind == 8:
        n = put_str(p, n, " sx=1.2 sy=1.4 sz=1.2 x=")
    else:
        n = put_str(p, n, " sx=1 sy=1.4 sz=1 x=")
    n = put_num(p, n, px)
    n = put_str(p, n, " y=0.7 z=")
    n = put_num(p, n, pz)
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        replay(head)
        sel = nnames - 1
        q = u64(addr(status[0]))
        m = put_str(q, 0, "Added ")
        m = put_str(q, m, name_ptr(sel))
        mem_set8(q + m, 0)''')

# 4d. Better directional+ambient Lambert shading + smooth Gouraud shading on cylinder sides
rep(P,
'''    key: f64 = nx * lit_lx + ny * lit_ly + nz * lit_lz
    if key < 0.0:
        key = 0.0
    fill: f64 = 0.0 - (nx * lit_lx + nz * lit_lz) * 0.5 + ny * 0.1
    if fill < 0.0:
        fill = 0.0
    l: f64 = 0.30 + 0.62 * key + 0.18 * fill
    # slight sky term: upward faces brighter
    if ny > 0.0:
        l = l + 0.06 * ny
    return l''',
'''    return dir_light(nx, ny, nz)''')

rep(P,
'''def face_light(o: u64, i0: u64, i1: u64, i2: u64) -> f64:''',
'''def dir_light(nx: f64, ny: f64, nz: f64) -> f64:
# directional key light + ambient + subtle opposite fill and sky bounce
    key: f64 = nx * lit_lx + ny * lit_ly + nz * lit_lz
    if key < 0.0:
        key = 0.0
    fill: f64 = (0.0 - nx * lit_lx - nz * lit_lz) * 0.45 + ny * 0.12
    if fill < 0.0:
        fill = 0.0
    l: f64 = 0.24 + 0.72 * key + 0.14 * fill
    if ny > 0.0:
        l = l + 0.06 * ny
    return l

def face_light(o: u64, i0: u64, i1: u64, i2: u64) -> f64:''')

rep(P,
'''@unsafe
def emit(o: u64, i0: u64, i1: u64, i2: u64, base: u64):''',
'''vl: f64[26]

@unsafe
def tri_gouraud(ax: f64, ay: f64, az: f64, la: f64, bx: f64, by: f64, bz: f64, lb: f64, cx: f64, cy: f64, cz: f64, lc: f64, base: u64):
# smooth Gouraud-shaded triangle using incremental edge functions (used for cylinder sides)
    area: f64 = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    if area == 0.0:
        return
    minx: i64 = i64(ax)
    if i64(bx) < minx:
        minx = i64(bx)
    if i64(cx) < minx:
        minx = i64(cx)
    maxx: i64 = i64(ax) + 1
    if i64(bx) + 1 > maxx:
        maxx = i64(bx) + 1
    if i64(cx) + 1 > maxx:
        maxx = i64(cx) + 1
    miny: i64 = i64(ay)
    if i64(by) < miny:
        miny = i64(by)
    if i64(cy) < miny:
        miny = i64(cy)
    maxy: i64 = i64(ay) + 1
    if i64(by) + 1 > maxy:
        maxy = i64(by) + 1
    if i64(cy) + 1 > maxy:
        maxy = i64(cy) + 1
    if minx < i64(PANEL):
        minx = i64(PANEL)
    if miny < i64(TOPBAR):
        miny = i64(TOPBAR)
    if maxx > i64(SW):
        maxx = i64(SW)
    if maxy > i64(SH - STATUS_H):
        maxy = i64(SH - STATUS_H)
    if minx >= maxx or miny >= maxy:
        return
    br: f64 = f64((base >> 16) & 255)
    bg: f64 = f64((base >> 8) & 255)
    bb: f64 = f64(base & 255)
    px0: f64 = f64(minx) + 0.5
    py0: f64 = f64(miny) + 0.5
    r0: f64 = (cx - bx) * (py0 - by) - (cy - by) * (px0 - bx)
    r1: f64 = (ax - cx) * (py0 - cy) - (ay - cy) * (px0 - cx)
    r2: f64 = (bx - ax) * (py0 - ay) - (by - ay) * (px0 - ax)
    sx0: f64 = 0.0 - (cy - by)
    sy0: f64 = cx - bx
    sx1: f64 = 0.0 - (ay - cy)
    sy1: f64 = ax - cx
    sx2: f64 = 0.0 - (by - ay)
    sy2: f64 = bx - ax
    ia: f64 = 1.0 / area
    y = miny
    while y < maxy:
        w0 = r0
        w1 = r1
        w2 = r2
        x = minx
        while x < maxx:
            inside: u64 = 0
            if area > 0.0 and w0 >= 0.0 and w1 >= 0.0 and w2 >= 0.0:
                inside = 1
            if area < 0.0 and w0 <= 0.0 and w1 <= 0.0 and w2 <= 0.0:
                inside = 1
            if inside != 0:
                z: f64 = (w0 * az + w1 * bz + w2 * cz) * ia
                lv: f64 = (w0 * la + w1 * lb + w2 * lc) * ia
                rr: f64 = br * lv
                gg: f64 = bg * lv
                bl: f64 = bb * lv
                if rr > 255.0:
                    rr = 255.0
                if gg > 255.0:
                    gg = 255.0
                if bl > 255.0:
                    bl = 255.0
                put_px(u64(x), u64(y), (u64(rr) << 16) | (u64(gg) << 8) | u64(bl), z)
            w0 = w0 + sx0
            w1 = w1 + sx1
            w2 = w2 + sx2
            x += 1
        r0 = r0 + sy0
        r1 = r1 + sy1
        r2 = r2 + sy2
        y += 1

@unsafe
def emit_smooth(i0: u64, i1: u64, i2: u64, base: u64):
    ar: f64 = (pvx[i1] - pvx[i0]) * (pvy[i2] - pvy[i0]) - (pvy[i1] - pvy[i0]) * (pvx[i2] - pvx[i0])
    if pvz[i0] <= 0.1 or pvz[i1] <= 0.1 or pvz[i2] <= 0.1:
        return
    if ar >= 0.0:
        return
    tri_gouraud(pvx[i0], pvy[i0], pvz[i0], vl[i0], pvx[i1], pvy[i1], pvz[i1], vl[i1], pvx[i2], pvy[i2], pvz[i2], vl[i2], base)
    tris_drawn += 1

@unsafe
def emit(o: u64, i0: u64, i1: u64, i2: u64, base: u64):''')

rep(P,
'''        k: u64 = 0
        while k < CYL_N:
            k2 = (k + 1) % CYL_N
            quad(o, k, CYL_N + k, CYL_N + k2, k2, base)
            emit(o, CYL_N + k2, CYL_N + k, CYL_N * 2 + 1, base)
            emit(o, k, k2, CYL_N * 2, base)
            k += 1''',
'''        # per-vertex radial normals for smooth cylinder side shading
        bx0 = gx(o, CYL_N * 2)
        by0 = gy(o, CYL_N * 2)
        bz0 = gz(o, CYL_N * 2)
        tx0 = gx(o, CYL_N * 2 + 1)
        ty0 = gy(o, CYL_N * 2 + 1)
        tz0 = gz(o, CYL_N * 2 + 1)
        k: u64 = 0
        while k < CYL_N:
            nx = gx(o, k) - bx0
            ny = gy(o, k) - by0
            nz = gz(o, k) - bz0
            nl = sqrt(nx * nx + ny * ny + nz * nz)
            if nl > 0.0:
                vl[k] = dir_light(nx / nl, ny / nl, nz / nl)
            else:
                vl[k] = 0.5
            nx = gx(o, CYL_N + k) - tx0
            ny = gy(o, CYL_N + k) - ty0
            nz = gz(o, CYL_N + k) - tz0
            nl = sqrt(nx * nx + ny * ny + nz * nz)
            if nl > 0.0:
                vl[CYL_N + k] = dir_light(nx / nl, ny / nl, nz / nl)
            else:
                vl[CYL_N + k] = 0.5
            k += 1
        k = 0
        while k < CYL_N:
            k2 = (k + 1) % CYL_N
            emit_smooth(k, CYL_N + k, CYL_N + k2, base)
            emit_smooth(k, CYL_N + k2, k2, base)
            emit(o, CYL_N + k2, CYL_N + k, CYL_N * 2 + 1, base)
            emit(o, k, k2, CYL_N * 2, base)
            k += 1''')

# 4e. Export OBJ + STL & cycle_color
rep(P,
'''def kiln_load(buf: u64, cap: u64) -> u64:
    return syscall3(437, win, buf, cap)''',
'''def kiln_load(buf: u64, cap: u64) -> u64:
    return syscall3(437, win, buf, cap)

def kiln_export(buf: u64, n: u64, kind: u64) -> u64:
    return syscall4(438, win, buf, n, kind)

@unsafe
def put_num4(p: u64, n: u64, v: f64) -> u64:
    if v < 0.0:
        mem_set8(p + n, 45)
        n += 1
        v = 0.0 - v
    iv: u64 = u64(v * 10000.0 + 0.5)
    n = put_dec(p, n, iv / 10000)
    mem_set8(p + n, 46)
    n += 1
    fr = iv % 10000
    mem_set8(p + n, u8(48 + (fr / 1000) % 10))
    mem_set8(p + n + 1, u8(48 + (fr / 100) % 10))
    mem_set8(p + n + 2, u8(48 + (fr / 10) % 10))
    mem_set8(p + n + 3, u8(48 + fr % 10))
    return n + 4

@unsafe
def obj_f3(p: u64, n: u64, a: u64, b: u64, c: u64) -> u64:
    n = put_str(p, n, "f ")
    n = put_dec(p, n, a)
    mem_set8(p + n, 32)
    n += 1
    n = put_dec(p, n, b)
    mem_set8(p + n, 32)
    n += 1
    n = put_dec(p, n, c)
    mem_set8(p + n, 10)
    return n + 1

@unsafe
def obj_f4(p: u64, n: u64, a: u64, b: u64, c: u64, d: u64) -> u64:
    n = put_str(p, n, "f ")
    n = put_dec(p, n, a)
    mem_set8(p + n, 32)
    n += 1
    n = put_dec(p, n, b)
    mem_set8(p + n, 32)
    n += 1
    n = put_dec(p, n, c)
    mem_set8(p + n, 32)
    n += 1
    n = put_dec(p, n, d)
    mem_set8(p + n, 10)
    return n + 1

@unsafe
def stl_tri(p: u64, n: u64, o: u64, i0: u64, i1: u64, i2: u64) -> u64:
    if n + 240 >= JCAP:
        return n
    ax = gx(o, i1) - gx(o, i0)
    ay = gy(o, i1) - gy(o, i0)
    az = gz(o, i1) - gz(o, i0)
    bx = gx(o, i2) - gx(o, i0)
    by = gy(o, i2) - gy(o, i0)
    bz = gz(o, i2) - gz(o, i0)
    nx = ay * bz - az * by
    ny = az * bx - ax * bz
    nz = ax * by - ay * bx
    nl = sqrt(nx * nx + ny * ny + nz * nz)
    if nl > 0.0:
        nx = nx / nl
        ny = ny / nl
        nz = nz / nl
    n = put_str(p, n, "facet normal ")
    n = put_num4(p, n, nx)
    mem_set8(p + n, 32)
    n += 1
    n = put_num4(p, n, ny)
    mem_set8(p + n, 32)
    n += 1
    n = put_num4(p, n, nz)
    n = put_str(p, n, "\\nouter loop\\nvertex ")
    n = put_num4(p, n, gx(o, i0))
    mem_set8(p + n, 32)
    n += 1
    n = put_num4(p, n, gy(o, i0))
    mem_set8(p + n, 32)
    n += 1
    n = put_num4(p, n, gz(o, i0))
    n = put_str(p, n, "\\nvertex ")
    n = put_num4(p, n, gx(o, i1))
    mem_set8(p + n, 32)
    n += 1
    n = put_num4(p, n, gy(o, i1))
    mem_set8(p + n, 32)
    n += 1
    n = put_num4(p, n, gz(o, i1))
    n = put_str(p, n, "\\nvertex ")
    n = put_num4(p, n, gx(o, i2))
    mem_set8(p + n, 32)
    n += 1
    n = put_num4(p, n, gy(o, i2))
    mem_set8(p + n, 32)
    n += 1
    n = put_num4(p, n, gz(o, i2))
    return put_str(p, n, "\\nendloop\\nendfacet\\n")

@unsafe
def do_export():
    replay(head)
    p = loadbuf
    n: u64 = put_str(p, 0, "# Kiln OBJ export\\n")
    vbase: u64 = 1
    o: u64 = 0
    while o < nnames and n + 512 < JCAP:
        if obj_on[o] != 0:
            n = put_str(p, n, "o ")
            n = put_str(p, n, name_ptr(o))
            mem_set8(p + n, 10)
            n += 1
            v: u64 = 0
            while v < onv[o] and n + 64 < JCAP:
                n = put_str(p, n, "v ")
                n = put_num4(p, n, gx(o, v))
                mem_set8(p + n, 32)
                n += 1
                n = put_num4(p, n, gy(o, v))
                mem_set8(p + n, 32)
                n += 1
                n = put_num4(p, n, gz(o, v))
                mem_set8(p + n, 10)
                n += 1
                v += 1
            t = otype[o]
            if t == 1:
                f: u64 = 0
                while f < 6:
                    n = obj_f4(p, n, vbase + faces[f * 4], vbase + faces[f * 4 + 1], vbase + faces[f * 4 + 2], vbase + faces[f * 4 + 3])
                    f += 1
            elif t == 2:
                n = obj_f3(p, n, vbase + 0, vbase + 1, vbase + 4)
                n = obj_f3(p, n, vbase + 1, vbase + 2, vbase + 4)
                n = obj_f3(p, n, vbase + 2, vbase + 3, vbase + 4)
                n = obj_f3(p, n, vbase + 3, vbase + 0, vbase + 4)
                n = obj_f4(p, n, vbase + 0, vbase + 3, vbase + 2, vbase + 1)
            else:
                k: u64 = 0
                while k < CYL_N:
                    k2 = (k + 1) % CYL_N
                    n = obj_f4(p, n, vbase + k, vbase + CYL_N + k, vbase + CYL_N + k2, vbase + k2)
                    n = obj_f3(p, n, vbase + CYL_N + k2, vbase + CYL_N + k, vbase + CYL_N * 2 + 1)
                    n = obj_f3(p, n, vbase + k, vbase + k2, vbase + CYL_N * 2)
                    k += 1
            vbase += onv[o]
        o += 1
    r1 = kiln_export(p, n, 0)
    if r1 >= 0x8000000000000000:
        if r1 == 0xFFFFFFFFFFFFFFE2:
            set_status("Export failed: no writable disk", 1)
        else:
            set_status("Export OBJ failed", 1)
        out("kiln: export obj failed rc ")
        out_u64(r1)
        out("\\n")
        flush()
        return
    # ASCII STL export
    n2: u64 = put_str(p, 0, "solid kiln\\n")
    o = 0
    while o < nnames and n2 + 512 < JCAP:
        if obj_on[o] != 0:
            t = otype[o]
            if t == 1:
                f = 0
                while f < 6:
                    n2 = stl_tri(p, n2, o, faces[f * 4], faces[f * 4 + 1], faces[f * 4 + 2])
                    n2 = stl_tri(p, n2, o, faces[f * 4], faces[f * 4 + 2], faces[f * 4 + 3])
                    f += 1
            elif t == 2:
                n2 = stl_tri(p, n2, o, 0, 1, 4)
                n2 = stl_tri(p, n2, o, 1, 2, 4)
                n2 = stl_tri(p, n2, o, 2, 3, 4)
                n2 = stl_tri(p, n2, o, 3, 0, 4)
                n2 = stl_tri(p, n2, o, 0, 3, 2)
                n2 = stl_tri(p, n2, o, 0, 2, 1)
            else:
                k = 0
                while k < CYL_N:
                    k2 = (k + 1) % CYL_N
                    n2 = stl_tri(p, n2, o, k, CYL_N + k, CYL_N + k2)
                    n2 = stl_tri(p, n2, o, k, CYL_N + k2, k2)
                    n2 = stl_tri(p, n2, o, CYL_N + k2, CYL_N + k, CYL_N * 2 + 1)
                    n2 = stl_tri(p, n2, o, k, k2, CYL_N * 2)
                    k += 1
        o += 1
    n2 = put_str(p, n2, "endsolid kiln\\n")
    r2 = kiln_export(p, n2, 1)
    set_status("Exported kiln.obj and kiln.stl", 0)
    out("kiln: exported obj ")
    out_u64(r1)
    out(" stl ")
    out_u64(r2)
    out(" bytes\\n")
    flush()

@unsafe
def cycle_color():
    if ensure_sel() == 0:
        return
    nc = (ocol_idx[sel] + 1) % 8
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "color name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " c=")
    n = put_dec(p, n, nc)
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        replay(head)
        q = u64(addr(status[0]))
        m = put_str(q, 0, "Recolored ")
        m = put_str(q, m, name_ptr(sel))
        mem_set8(q + m, 0)''')

# 4f. Add Color (13) and Export (14) panel buttons (14 buttons total) + adjust SELECTED / OBJECTS y
rep(P,
'''# panel buttons: x, y, w=80, h=24, id
NB = 12
BTN_W = 80
BTN_H = 24
btn_x: u64[12] = [10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98]
btn_y: u64[12] = [58, 58, 88, 88, 140, 140, 170, 170, 222, 222, 252, 252]
btn_id: u64[12] = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]''',
'''# panel buttons: x, y, w=80, h=24, id
NB = 14
BTN_W = 80
BTN_H = 24
btn_x: u64[14] = [10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98]
btn_y: u64[14] = [56, 56, 84, 84, 134, 134, 162, 162, 212, 212, 240, 240, 268, 268]
btn_id: u64[14] = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14]''')

rep(P,
'''    if id == 11:
        return "Save"
    return "Load"''',
'''    if id == 11:
        return "Save"
    if id == 12:
        return "Load"
    if id == 13:
        return "Color"
    return "Export"''')

rep(P,
'''    draw_text(10, 44, "ADD / SELECT", C_DIM)
    draw_text(10, 126, "TRANSFORM", C_DIM)
    draw_text(10, 208, "HISTORY / FILE", C_DIM)''',
'''    draw_text(10, 42, "ADD / SELECT", C_DIM)
    draw_text(10, 120, "TRANSFORM", C_DIM)
    draw_text(10, 198, "HISTORY / FILE", C_DIM)''')

rep(P,
'''    rect(10, 288, PANEL - 20, 1, C_LINE)
    draw_text(10, 298, "SELECTED", C_DIM)
    if sel != 999 and sel < nnames and obj_on[sel] != 0:
        draw_text(10, 314, name_ptr(sel), C_ACCENT)
        p = u64(addr(tbuf[0]))
        n = put_str(p, 0, "centre ")
        n = put_num(p, n, centroid(sel, 0))
        mem_set8(p + n, 32)
        n += 1
        n = put_num(p, n, centroid(sel, 1))
        mem_set8(p + n, 32)
        n += 1
        n = put_num(p, n, centroid(sel, 2))
        mem_set8(p + n, 0)
        draw_text(10, 328, addr(tbuf[0]), C_TEXT)
    else:
        draw_text(10, 314, "none", C_DIM)
    rect(10, 346, PANEL - 20, 1, C_LINE)
    draw_text(10, 356, "OBJECTS", C_DIM)
    p = u64(addr(tbuf[0]))
    n = put_dec(p, 0, live_count())
    mem_set8(p + n, 0)
    draw_text(70, 356, addr(tbuf[0]), C_TEXT)
    # list up to 10 live objects, scrolled so the selection is visible
    live: u64[256]
    nl: u64 = 0
    selpos: u64 = 0
    o: u64 = 0
    while o < nnames:
        if obj_on[o] != 0:
            if o == sel:
                selpos = nl
            live[nl] = o
            nl += 1
        o += 1
    first: u64 = 0
    if sel != 999 and selpos >= 10:
        first = selpos - 9
    y: u64 = 374
    shown: u64 = 0
    li = first
    while li < nl and shown < 10:
        o = live[li]
        col2 = C_TEXT
        if o == sel:
            col2 = C_ACCENT
            rect(8, y - 3, PANEL - 16, 13, 0x333D58)
        draw_text(14, y, name_ptr(o), col2)
        y += 15
        shown += 1
        li += 1
    if first > 0:
        draw_text(PANEL - 18, 356, "^", C_DIM)''',
'''    rect(10, 302, PANEL - 20, 1, C_LINE)
    draw_text(10, 312, "SELECTED", C_DIM)
    if sel != 999 and sel < nnames and obj_on[sel] != 0:
        rect(PANEL - 28, 310, 16, 11, ocol[sel])
        draw_text(10, 328, name_ptr(sel), C_ACCENT)
        p = u64(addr(tbuf[0]))
        n = put_str(p, 0, "centre ")
        n = put_num(p, n, centroid(sel, 0))
        mem_set8(p + n, 32)
        n += 1
        n = put_num(p, n, centroid(sel, 1))
        mem_set8(p + n, 32)
        n += 1
        n = put_num(p, n, centroid(sel, 2))
        mem_set8(p + n, 0)
        draw_text(10, 342, addr(tbuf[0]), C_TEXT)
    else:
        draw_text(10, 328, "none", C_DIM)
    rect(10, 358, PANEL - 20, 1, C_LINE)
    draw_text(10, 368, "OBJECTS", C_DIM)
    p = u64(addr(tbuf[0]))
    n = put_dec(p, 0, live_count())
    mem_set8(p + n, 0)
    draw_text(70, 368, addr(tbuf[0]), C_TEXT)
    # list up to 9 live objects, scrolled so the selection is visible
    live: u64[256]
    nl: u64 = 0
    selpos: u64 = 0
    o: u64 = 0
    while o < nnames:
        if obj_on[o] != 0:
            if o == sel:
                selpos = nl
            live[nl] = o
            nl += 1
        o += 1
    first: u64 = 0
    if sel != 999 and selpos >= 9:
        first = selpos - 8
    y: u64 = 386
    shown: u64 = 0
    li = first
    while li < nl and shown < 9:
        o = live[li]
        col2 = C_TEXT
        if o == sel:
            col2 = C_ACCENT
            rect(8, y - 3, PANEL - 16, 13, 0x333D58)
        rect(12, y, 6, 7, ocol[o])
        draw_text(22, y, name_ptr(o), col2)
        y += 15
        shown += 1
        li += 1
    if first > 0:
        draw_text(PANEL - 18, 368, "^", C_DIM)''')

rep(P,
'''    elif id == 12:
        request_load()''',
'''    elif id == 12:
        request_load()
    elif id == 13:
        cycle_color()
    elif id == 14:
        do_export()''')

rep(P,
'''    elif e == 0 and code == 0x26:
        request_load()''',
'''    elif e == 0 and code == 0x26:
        request_load()
    elif e == 0 and code == 0x25:
        cycle_color()
    elif e == 0 and code == 0x12:
        do_export()''')

# 4g. Window-relative mouse coords in handle_button (no hardcoded WIN_X / WIN_Y)
rep(P,
'''# mouse: screen coords -> window content coords (window at 180,148; border 1, titlebar 16)
WIN_X = 181
WIN_Y = 165''',
'''# mouse: button events arrive with window-relative signed 16-bit coords from kiln_pack()''')

rep(P,
'''    b = (ev >> 8) & 0xFF
    sx: i64 = i64((ev >> 32) & 0xFFFF)
    sy: i64 = i64((ev >> 48) & 0xFFFF)
    mx = sx - WIN_X
    my = sy - WIN_Y''',
'''    b = (ev >> 8) & 0xFF
    mx = ev_s16(ev >> 32)
    my = ev_s16(ev >> 48)''')

print('stage 5 patch applied ok')
