#!/usr/bin/env python3
import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
from pathlib import Path

# 1. Patch appwin.cudi to support seq00.ppm..seq03.ppm (kind & 16)
appwin_p = Path((_KILN_REPO + '/examples/kernel/appwin.cudi'))
appwin = appwin_p.read_text()
old_nm = '''    nm: ptr[u8] = "kiln.obj"
    if (kind & 8) != 0:
        nm = "render.ppm"'''
new_nm = '''    nm: ptr[u8] = "kiln.obj"
    if (kind & 16) != 0:
        sq = (kind >> 5) & 3
        if sq == 0:
            nm = "seq00.ppm"
        elif sq == 1:
            nm = "seq01.ppm"
        elif sq == 2:
            nm = "seq02.ppm"
        else:
            nm = "seq03.ppm"
    elif (kind & 8) != 0:
        nm = "render.ppm"'''
if 'seq00.ppm' not in appwin:
    assert old_nm in appwin, "appwin.cudi nm block not found"
    appwin = appwin.replace(old_nm, new_nm, 1)
    appwin_p.write_text(appwin)
    print("Patched appwin.cudi OK")
else:
    print("appwin.cudi already patched")

# 2. Patch kiln.cud
kiln_p = Path((_KILN_REPO + '/examples/user/kiln.cud'))
src = kiln_p.read_text()

def rep(old, new, label):
    global src
    assert old in src, f"Missing anchor: {label}"
    assert src.count(old) == 1, f"Ambiguous anchor ({src.count(old)}): {label}"
    src = src.replace(old, new, 1)
    print(f"OK: {label}")

# 2a. Parse new opcodes 55..58
rep('''            elif tok_is("knife") != 0:
                kind = 54''',
'''            elif tok_is("knife") != 0:
                kind = 54
            elif tok_is("parent") != 0:
                kind = 55
            elif tok_is("set_light_mode") != 0:
                kind = 56
            elif tok_is("set_uv_proj") != 0:
                kind = 57
            elif tok_is("smooth_brush") != 0:
                kind = 58''', "parse_line opcodes 55..58")

rep('''if is_add != 0 or (kind >= 2 and kind <= 4) or kind == 7 or (kind >= 10 and kind <= 32) or (kind >= 37 and kind <= 54):''',
'''if is_add != 0 or (kind >= 2 and kind <= 4) or kind == 7 or (kind >= 10 and kind <= 32) or (kind >= 37 and kind <= 58):''',
    "parse_line name= validation up to 58")

# 2b. Add Stage 16 global arrays right after ocam_fov / olit_int
rep('''ocam_fov: f64[64]
olit_int: f64[64]''',
'''ocam_fov: f64[64]
olit_int: f64[64]
olit_mode: u8[64]
opar: u64[64]
ouv_mode: u8[64]
otex_sc: f64[64]
nlits: u64
lt_px: f64[3]
lt_py: f64[3]
lt_pz: f64[3]
lt_cr: f64[3]
lt_cg: f64[3]
lt_cb: f64[3]
lt_int: f64[3]
lt_pnt: u8[3]
sb_sx: f64[256]
sb_sy: f64[256]
sb_sz: f64[256]
sb_cnt: u64[256]''', "Stage 16 globals")

# 2c. Add math helpers (katan2, kasin), hierarchy helper (is_descendant), UV projection helper (eval_uv_tri), and smooth brush (do_smooth_brush_obj) right after do_knife_obj
rep('''def apply_anim_frame(fr: u64):''',
'''def katan2(y: f64, x: f64) -> f64:
    ax = kabs(x)
    ay = kabs(y)
    if ax < 1.0e-9 and ay < 1.0e-9:
        return 0.0
    mn = ax
    mx = ay
    if ay < ax:
        mn = ay
        mx = ax
    a = mn / mx
    s = a * a
    r = ((0.0 - 0.0464964749 * s + 0.15931422) * s - 0.327622764) * s * a + a
    if ay > ax:
        r = 1.5707963267948966 - r
    if x < 0.0:
        r = 3.141592653589793 - r
    if y < 0.0:
        r = 0.0 - r
    return r

def kasin(v: f64) -> f64:
    if v < -1.0:
        v = -1.0
    if v > 1.0:
        v = 1.0
    return katan2(v, sqrt(1.0 - v * v + 1.0e-12))

def is_descendant(c: u64, p: u64) -> u64:
    cur = opar[c]
    st: u64 = 0
    while cur != 999 and st < 64:
        if cur == p:
            return 1
        cur = opar[cur]
        st += 1
    return 0

def do_smooth_brush_obj(o: u64):
    nv = onv[o]
    if nv == 0 or nv > 256:
        return
    v: u64 = 0
    while v < nv:
        sb_sx[v] = 0.0
        sb_sy[v] = 0.0
        sb_sz[v] = 0.0
        sb_cnt[v] = 0
        v += 1
    f: u64 = 0
    nf = onf[o]
    while f < nf:
        fn = gfn(o, f)
        q: u64 = 0
        while q < fn:
            a = gfv(o, f, q)
            b = gfv(o, f, (q + 1) % fn)
            if a < nv and b < nv:
                sb_sx[a] = sb_sx[a] + gx(o, b)
                sb_sy[a] = sb_sy[a] + gy(o, b)
                sb_sz[a] = sb_sz[a] + gz(o, b)
                sb_cnt[a] = sb_cnt[a] + 1
                sb_sx[b] = sb_sx[b] + gx(o, a)
                sb_sy[b] = sb_sy[b] + gy(o, a)
                sb_sz[b] = sb_sz[b] + gz(o, a)
                sb_cnt[b] = sb_cnt[b] + 1
            q += 1
        f += 1
    v = 0
    while v < nv:
        if sb_cnt[v] > 0:
            inv = 1.0 / f64(sb_cnt[v])
            ox = gx(o, v)
            oy = gy(o, v)
            oz = gz(o, v)
            setv(o, v, ox + 0.35 * (sb_sx[v] * inv - ox), oy + 0.35 * (sb_sy[v] * inv - oy), oz + 0.35 * (sb_sz[v] * inv - oz))
        v += 1

def eval_uv_tri(o: u64, f: u64, i0: u64, i1: u64, i2: u64, q0: u64, q1: u64, q2: u64):
    um = u64(ouv_mode[o])
    sc = otex_sc[o]
    if um == 0:
        tri_u0 = gu(o, f, q0) * sc
        tri_v0 = gv(o, f, q0) * sc
        tri_u1 = gu(o, f, q1) * sc
        tri_v1 = gv(o, f, q1) * sc
        tri_u2 = gu(o, f, q2) * sc
        tri_v2 = gv(o, f, q2) * sc
        return
    cx = centroid(o, 0)
    cy = centroid(o, 1)
    cz = centroid(o, 2)
    x0 = gx(o, i0) - cx
    y0 = gy(o, i0) - cy
    z0 = gz(o, i0) - cz
    x1 = gx(o, i1) - cx
    y1 = gy(o, i1) - cy
    z1 = gz(o, i1) - cz
    x2 = gx(o, i2) - cx
    y2 = gy(o, i2) - cy
    z2 = gz(o, i2) - cz
    if um == 1:
        ax = x1 - x0
        ay = y1 - y0
        az = z1 - z0
        bx = x2 - x0
        by = y2 - y0
        bz = z2 - z0
        nx = kabs(ay * bz - az * by)
        ny = kabs(az * bx - ax * bz)
        nz = kabs(ax * by - ay * bx)
        if nx >= ny and nx >= nz:
            tri_u0 = (0.5 + z0 * 0.5) * sc
            tri_v0 = (0.5 + y0 * 0.5) * sc
            tri_u1 = (0.5 + z1 * 0.5) * sc
            tri_v1 = (0.5 + y1 * 0.5) * sc
            tri_u2 = (0.5 + z2 * 0.5) * sc
            tri_v2 = (0.5 + y2 * 0.5) * sc
        elif ny >= nx and ny >= nz:
            tri_u0 = (0.5 + x0 * 0.5) * sc
            tri_v0 = (0.5 + z0 * 0.5) * sc
            tri_u1 = (0.5 + x1 * 0.5) * sc
            tri_v1 = (0.5 + z1 * 0.5) * sc
            tri_u2 = (0.5 + x2 * 0.5) * sc
            tri_v2 = (0.5 + z2 * 0.5) * sc
        else:
            tri_u0 = (0.5 + x0 * 0.5) * sc
            tri_v0 = (0.5 + y0 * 0.5) * sc
            tri_u1 = (0.5 + x1 * 0.5) * sc
            tri_v1 = (0.5 + y1 * 0.5) * sc
            tri_u2 = (0.5 + x2 * 0.5) * sc
            tri_v2 = (0.5 + y2 * 0.5) * sc
        return
    u0 = 0.5 + katan2(z0, x0) * 0.15915494309189535
    u1 = 0.5 + katan2(z1, x1) * 0.15915494309189535
    u2 = 0.5 + katan2(z2, x2) * 0.15915494309189535
    if u1 - u0 > 0.5:
        u1 = u1 - 1.0
    elif u0 - u1 > 0.5:
        u1 = u1 + 1.0
    if u2 - u0 > 0.5:
        u2 = u2 - 1.0
    elif u0 - u2 > 0.5:
        u2 = u2 + 1.0
    if um == 2:
        r0 = sqrt(x0 * x0 + y0 * y0 + z0 * z0) + 1.0e-9
        r1 = sqrt(x1 * x1 + y1 * y1 + z1 * z1) + 1.0e-9
        r2 = sqrt(x2 * x2 + y2 * y2 + z2 * z2) + 1.0e-9
        v0 = 0.5 - kasin(y0 / r0) * 0.3183098861837907
        v1 = 0.5 - kasin(y1 / r1) * 0.3183098861837907
        v2 = 0.5 - kasin(y2 / r2) * 0.3183098861837907
    else:
        v0 = 0.5 + y0 * 0.5
        v1 = 0.5 + y1 * 0.5
        v2 = 0.5 + y2 * 0.5
    tri_u0 = u0 * sc
    tri_v0 = v0 * sc
    tri_u1 = u1 * sc
    tri_v1 = v1 * sc
    tri_u2 = u2 * sc
    tri_v2 = v2 * sc

def apply_anim_frame(fr: u64):''', "Stage 16 helpers")

# 2d. Propagate parent animation to descendants in apply_anim_frame
rep('''                    setv(o, v, tx + x, ty + y, tz + z)
                    v += 1
        o += 1''',
'''                    setv(o, v, tx + x, ty + y, tz + z)
                    v += 1
                ch: u64 = 0
                while ch < nnames:
                    if obj_on[ch] != 0 and is_descendant(ch, o) != 0:
                        cv: u64 = 0
                        cnv = onv[ch]
                        while cv < cnv:
                            x = (gx(ch, cv) - cx) * dsx
                            y = (gy(ch, cv) - cy) * dsy
                            z = (gz(ch, cv) - cz) * dsz
                            if kabs(dry) > 0.00001:
                                nx = x * csy + z * sny
                                nz = z * csy - x * sny
                                x = nx
                                z = nz
                            if kabs(drx) > 0.00001:
                                ny = y * csx - z * snx
                                nz = y * snx + z * csx
                                y = ny
                                z = nz
                            if kabs(drz) > 0.00001:
                                nx = x * csz - y * snz
                                ny = x * snz + y * csz
                                x = nx
                                y = ny
                            setv(ch, cv, tx + x, ty + y, tz + z)
                            cv += 1
                    ch += 1
        o += 1''', "apply_anim_frame parent-child propagation")

# 2e. Initialize Stage 16 arrays in replay()
rep('''        ocam_fov[i] = 1.25
        olit_int[i] = 1.0''',
'''        ocam_fov[i] = 1.25
        olit_int[i] = 1.0
        olit_mode[i] = 0
        opar[i] = 999
        ouv_mode[i] = 0
        otex_sc[i] = 1.0''', "replay array init")

# 2f. Execute ops 55..58 and propagate parent-child transforms in replay() ops 2, 3, 4
rep('''            elif k == 54 and obj_on[o] != 0:
                do_knife_obj(o, u64(op_d[i]))
                live_ops += 1
            elif k == 2 and obj_on[o] != 0:
                v: u64 = 0
                while v < onv[o]:
                    setv(o, v, gx(o, v) + op_a[i], gy(o, v) + op_b[i], gz(o, v) + op_c[i])
                    v += 1
                live_ops += 1
            elif k == 3 and obj_on[o] != 0:
                cx = centroid(o, 0)
                cy = centroid(o, 1)
                cz = centroid(o, 2)
                r = op_d[i] * 3.141592653589793 / 180.0
                cs = kcos(r)
                sn = ksin(r)
                v = 0
                while v < onv[o]:
                    x = gx(o, v) - cx
                    y = gy(o, v) - cy
                    z = gz(o, v) - cz
                    if op_b[i] != 0.0:
                        setv(o, v, cx + x * cs + z * sn, cy + y, cz + z * cs - x * sn)
                    elif op_a[i] != 0.0:
                        setv(o, v, cx + x, cy + y * cs - z * sn, cz + y * sn + z * cs)
                    else:
                        setv(o, v, cx + x * cs - y * sn, cy + x * sn + y * cs, cz + z)
                    v += 1
                if op_b[i] != 0.0:
                    ob_ry[o] = ob_ry[o] + op_d[i]
                elif op_a[i] != 0.0:
                    ob_rx[o] = ob_rx[o] + op_d[i]
                else:
                    ob_rz[o] = ob_rz[o] + op_d[i]
                live_ops += 1
            elif k == 4 and obj_on[o] != 0:
                cx = centroid(o, 0)
                cy = centroid(o, 1)
                cz = centroid(o, 2)
                v = 0
                while v < onv[o]:
                    setv(o, v, cx + (gx(o, v) - cx) * op_a[i], cy + (gy(o, v) - cy) * op_b[i], cz + (gz(o, v) - cz) * op_c[i])
                    v += 1''',
'''            elif k == 54 and obj_on[o] != 0:
                do_knife_obj(o, u64(op_d[i]))
                live_ops += 1
            elif k == 55 and obj_on[o] != 0:
                tp = u64(addr(rnames[0])) + op_rname[i] * 64
                if mem_get8(tp) == 110 and mem_get8(tp + 1) == 111 and mem_get8(tp + 2) == 110 and mem_get8(tp + 3) == 101 and mem_get8(tp + 4) == 0:
                    opar[o] = 999
                else:
                    po = find_dname(tp)
                    if po == 999:
                        po = find_name(tp)
                    if po != 999 and po != o and obj_on[po] != 0 and is_descendant(po, o) == 0:
                        opar[o] = po
                live_ops += 1
            elif k == 56 and obj_on[o] != 0:
                if op_a[i] != 0.0:
                    olit_mode[o] = 1
                else:
                    olit_mode[o] = 0
                live_ops += 1
            elif k == 57 and obj_on[o] != 0:
                um_ = u64(op_a[i])
                if um_ > 3:
                    um_ = 0
                ouv_mode[o] = u8(um_)
                sc_ = op_c[i]
                if sc_ < 0.25:
                    sc_ = 1.0
                if sc_ > 8.0:
                    sc_ = 8.0
                otex_sc[o] = sc_
                live_ops += 1
            elif k == 58 and obj_on[o] != 0:
                do_smooth_brush_obj(o)
                live_ops += 1
            elif k == 2 and obj_on[o] != 0:
                v: u64 = 0
                while v < onv[o]:
                    setv(o, v, gx(o, v) + op_a[i], gy(o, v) + op_b[i], gz(o, v) + op_c[i])
                    v += 1
                ch: u64 = 0
                while ch < nnames:
                    if obj_on[ch] != 0 and is_descendant(ch, o) != 0:
                        cv: u64 = 0
                        while cv < onv[ch]:
                            setv(ch, cv, gx(ch, cv) + op_a[i], gy(ch, cv) + op_b[i], gz(ch, cv) + op_c[i])
                            cv += 1
                    ch += 1
                live_ops += 1
            elif k == 3 and obj_on[o] != 0:
                cx = centroid(o, 0)
                cy = centroid(o, 1)
                cz = centroid(o, 2)
                r = op_d[i] * 3.141592653589793 / 180.0
                cs = kcos(r)
                sn = ksin(r)
                v = 0
                while v < onv[o]:
                    x = gx(o, v) - cx
                    y = gy(o, v) - cy
                    z = gz(o, v) - cz
                    if op_b[i] != 0.0:
                        setv(o, v, cx + x * cs + z * sn, cy + y, cz + z * cs - x * sn)
                    elif op_a[i] != 0.0:
                        setv(o, v, cx + x, cy + y * cs - z * sn, cz + y * sn + z * cs)
                    else:
                        setv(o, v, cx + x * cs - y * sn, cy + x * sn + y * cs, cz + z)
                    v += 1
                ch = 0
                while ch < nnames:
                    if obj_on[ch] != 0 and is_descendant(ch, o) != 0:
                        cv = 0
                        while cv < onv[ch]:
                            x = gx(ch, cv) - cx
                            y = gy(ch, cv) - cy
                            z = gz(ch, cv) - cz
                            if op_b[i] != 0.0:
                                setv(ch, cv, cx + x * cs + z * sn, cy + y, cz + z * cs - x * sn)
                            elif op_a[i] != 0.0:
                                setv(ch, cv, cx + x, cy + y * cs - z * sn, cz + y * sn + z * cs)
                            else:
                                setv(ch, cv, cx + x * cs - y * sn, cy + x * sn + y * cs, cz + z)
                            cv += 1
                    ch += 1
                if op_b[i] != 0.0:
                    ob_ry[o] = ob_ry[o] + op_d[i]
                elif op_a[i] != 0.0:
                    ob_rx[o] = ob_rx[o] + op_d[i]
                else:
                    ob_rz[o] = ob_rz[o] + op_d[i]
                live_ops += 1
            elif k == 4 and obj_on[o] != 0:
                cx = centroid(o, 0)
                cy = centroid(o, 1)
                cz = centroid(o, 2)
                v = 0
                while v < onv[o]:
                    setv(o, v, cx + (gx(o, v) - cx) * op_a[i], cy + (gy(o, v) - cy) * op_b[i], cz + (gz(o, v) - cz) * op_c[i])
                    v += 1
                ch = 0
                while ch < nnames:
                    if obj_on[ch] != 0 and is_descendant(ch, o) != 0:
                        cv = 0
                        while cv < onv[ch]:
                            setv(ch, cv, cx + (gx(ch, cv) - cx) * op_a[i], cy + (gy(ch, cv) - cy) * op_b[i], cz + (gz(ch, cv) - cz) * op_c[i])
                            cv += 1
                    ch += 1''', "replay ops 55..58 and parent-child propagation")

# 2g. Inverse-Z (1/z) perspective-correct depth buffer in put_px, clear_ss, tri_gouraud_rgb, tri_smap
rep('''@unsafe
def put_px(x: u64, y: u64, c: u64, z: f64):
    idx = y * SW + x
    zp: ptr[f64] = ptr[f64](zb)
    if z < zp[idx]:
        zp[idx] = z
        fp: ptr[u32] = ptr[u32](ss)
        fp[idx] = u32(c)''',
'''@unsafe
def put_px(x: u64, y: u64, c: u64, z: f64):
    if z <= 0.1:
        return
    iz = 1.0 / z
    idx = y * SW + x
    zp: ptr[f64] = ptr[f64](zb)
    if iz > zp[idx]:
        zp[idx] = iz
        fp: ptr[u32] = ptr[u32](ss)
        fp[idx] = u32(c)''', "put_px inverse-Z")

rep('''            zp[row + x] = 1.0e30
            zp[row + x + 1] = 1.0e30''',
'''            zp[row + x] = 0.0
            zp[row + x + 1] = 0.0''', "clear_ss inverse-Z")

# tri_gouraud_rgb inverse-Z
rep('''    zr: f64 = (e0f * az + e1f * bz + e2f * cz) * ia
    dzx: f64 = fx0 * az + fx1 * bz + fx2 * cz
    dzy: f64 = fy0 * az + fy1 * bz + fy2 * cz
    rr0: i64 = i64(((e0f * r0v + e1f * r1v + e2f * r2v) * ia) * 65536.0)''',
'''    iz0: f64 = 1.0 / az
    iz1: f64 = 1.0 / bz
    iz2: f64 = 1.0 / cz
    izr: f64 = (e0f * iz0 + e1f * iz1 + e2f * iz2) * ia
    dizx: f64 = fx0 * iz0 + fx1 * iz1 + fx2 * iz2
    dizy: f64 = fy0 * iz0 + fy1 * iz1 + fy2 * iz2
    rr0: i64 = i64(((e0f * r0v + e1f * r1v + e2f * r2v) * ia) * 65536.0)''', "tri_gouraud_rgb iz setup")

rep('''    if tri_tex != 0:
        iz0: f64 = 1.0 / az
        iz1: f64 = 1.0 / bz
        iz2: f64 = 1.0 / cz
        uz0: f64 = tu0 * iz0
        uz1: f64 = tu1 * iz1
        uz2: f64 = tu2 * iz2
        vz0: f64 = tv0 * iz0
        vz1: f64 = tv1 * iz1
        vz2: f64 = tv2 * iz2
        izr: f64 = (e0f * iz0 + e1f * iz1 + e2f * iz2) * ia
        dizx: f64 = fx0 * iz0 + fx1 * iz1 + fx2 * iz2
        dizy: f64 = fy0 * iz0 + fy1 * iz1 + fy2 * iz2''',
'''    if tri_tex != 0:
        uz0: f64 = tu0 * iz0
        uz1: f64 = tu1 * iz1
        uz2: f64 = tu2 * iz2
        vz0: f64 = tv0 * iz0
        vz1: f64 = tv1 * iz1
        vz2: f64 = tv2 * iz2''', "tri_gouraud_rgb tex reuse iz")

# Replace z -> iz in tri_gouraud_rgb's 3 loops
# Branch 1 (tex)
rep('''            w2 = r2
            z = zr
            cr = rr0
            cg = gr0
            cb = br0
            iz = izr''',
'''            w2 = r2
            cr = rr0
            cg = gr0
            cb = br0
            iz = izr''', "tri_gouraud_rgb tex loop init")

rep('''                    idx = row + u64(x)
                    if z > 0.1 and z < zp[idx]:
                        zp[idx] = z
                        ri = cr >> 16
                        gi = cg >> 16
                        bi = cb >> 16
                        if ri < 0:
                            ri = 0
                        elif ri > 255:
                            ri = 255
                        if gi < 0:
                            gi = 0
                        elif gi > 255:
                            gi = 255
                        if bi < 0:
                            bi = 0
                        elif bi > 255:
                            bi = 255
                        invw: f64 = 65536.0 / iz''',
'''                    idx = row + u64(x)
                    if iz > 0.0 and iz < 10.0 and iz > zp[idx]:
                        zp[idx] = iz
                        ri = cr >> 16
                        gi = cg >> 16
                        bi = cb >> 16
                        if ri < 0:
                            ri = 0
                        elif ri > 255:
                            ri = 255
                        if gi < 0:
                            gi = 0
                        elif gi > 255:
                            gi = 255
                        if bi < 0:
                            bi = 0
                        elif bi > 255:
                            bi = 255
                        invw: f64 = 65536.0 / iz''', "tri_gouraud_rgb tex depth test")

rep('''                w2 += sx2
                z = z + dzx
                cr += drx
                cg += dgx
                cb += dbx
                iz = iz + dizx''',
'''                w2 += sx2
                cr += drx
                cg += dgx
                cb += dbx
                iz = iz + dizx''', "tri_gouraud_rgb tex x step")

rep('''            r2 += sy2
            zr = zr + dzy
            rr0 += dry
            gr0 += dgy
            br0 += dby
            izr = izr + dizy''',
'''            r2 += sy2
            rr0 += dry
            gr0 += dgy
            br0 += dby
            izr = izr + dizy''', "tri_gouraud_rgb tex y step")

# Branch 2 (shadowed untextured) and Branch 3 (unshadowed untextured) in tri_gouraud_rgb
# Let's do them with exact context
rep('''            w2 = r2
            z = zr
            cr = rr0
            cg = gr0
            cb = br0
            lu = ur''',
'''            w2 = r2
            iz = izr
            cr = rr0
            cg = gr0
            cb = br0
            lu = ur''', "tri_gouraud_rgb smap loop init")

rep('''                    idx = row + u64(x)
                    if z > 0.1 and z < zp[idx]:
                        zp[idx] = z
                        ri = cr >> 16
                        gi = cg >> 16
                        bi = cb >> 16
                        if ri < 0:
                            ri = 0
                        elif ri > 255:
                            ri = 255
                        if gi < 0:
                            gi = 0
                        elif gi > 255:
                            gi = 255
                        if bi < 0:
                            bi = 0
                        elif bi > 255:
                            bi = 255
                        su = lu >> 16''',
'''                    idx = row + u64(x)
                    if iz > 0.0 and iz < 10.0 and iz > zp[idx]:
                        zp[idx] = iz
                        ri = cr >> 16
                        gi = cg >> 16
                        bi = cb >> 16
                        if ri < 0:
                            ri = 0
                        elif ri > 255:
                            ri = 255
                        if gi < 0:
                            gi = 0
                        elif gi > 255:
                            gi = 255
                        if bi < 0:
                            bi = 0
                        elif bi > 255:
                            bi = 255
                        su = lu >> 16''', "tri_gouraud_rgb smap depth test")

rep('''                w2 += sx2
                z = z + dzx
                cr += drx
                cg += dgx
                cb += dbx
                lu += dux''',
'''                w2 += sx2
                iz = iz + dizx
                cr += drx
                cg += dgx
                cb += dbx
                lu += dux''', "tri_gouraud_rgb smap x step")

rep('''            r2 += sy2
            zr = zr + dzy
            rr0 += dry
            gr0 += dgy
            br0 += dby
            ur += duy''',
'''            r2 += sy2
            izr = izr + dizy
            rr0 += dry
            gr0 += dgy
            br0 += dby
            ur += duy''', "tri_gouraud_rgb smap y step")

rep('''            w2 = r2
            z = zr
            cr = rr0
            cg = gr0
            cb = br0
            row = u64(y) * SW''',
'''            w2 = r2
            iz = izr
            cr = rr0
            cg = gr0
            cb = br0
            row = u64(y) * SW''', "tri_gouraud_rgb noshad loop init")

rep('''                    idx = row + u64(x)
                    if z > 0.1 and z < zp[idx]:
                        zp[idx] = z
                        ri = cr >> 16
                        gi = cg >> 16
                        bi = cb >> 16
                        if ri < 0:
                            ri = 0
                        elif ri > 255:
                            ri = 255
                        if gi < 0:
                            gi = 0
                        elif gi > 255:
                            gi = 255
                        if bi < 0:
                            bi = 0
                        elif bi > 255:
                            bi = 255
                        fp[idx] = u32((u64(ri) << 16) | (u64(gi) << 8) | u64(bi))''',
'''                    idx = row + u64(x)
                    if iz > 0.0 and iz < 10.0 and iz > zp[idx]:
                        zp[idx] = iz
                        ri = cr >> 16
                        gi = cg >> 16
                        bi = cb >> 16
                        if ri < 0:
                            ri = 0
                        elif ri > 255:
                            ri = 255
                        if gi < 0:
                            gi = 0
                        elif gi > 255:
                            gi = 255
                        if bi < 0:
                            bi = 0
                        elif bi > 255:
                            bi = 255
                        fp[idx] = u32((u64(ri) << 16) | (u64(gi) << 8) | u64(bi))''', "tri_gouraud_rgb noshad depth test")

rep('''                w2 += sx2
                z = z + dzx
                cr += drx
                cg += dgx
                cb += dbx
                x += 1
            r0 += sy0
            r1 += sy1
            r2 += sy2
            zr = zr + dzy
            rr0 += dry
            gr0 += dgy
            br0 += dby
            y += 1''',
'''                w2 += sx2
                iz = iz + dizx
                cr += drx
                cg += dgx
                cb += dbx
                x += 1
            r0 += sy0
            r1 += sy1
            r2 += sy2
            izr = izr + dizy
            rr0 += dry
            gr0 += dgy
            br0 += dby
            y += 1''', "tri_gouraud_rgb noshad step")

# tri_smap inverse-Z
rep('''    zr: f64 = (e0f * az + e1f * bz + e2f * cz) * ia
    dzx: f64 = fx0 * az + fx1 * bz + fx2 * cz
    dzy: f64 = fy0 * az + fy1 * bz + fy2 * cz
    zp: ptr[f64] = ptr[f64](zb)
    fp: ptr[u32] = ptr[u32](ss)
    smp: ptr[i32] = ptr[i32](addr(smap[0]))
    c_lit: u32 = u32(tri_col)
    if tri_tex != 0:
        c_alt: u32 = u32(shade(tri_col, 0.56))
        c_mid: u32 = u32(shade(tri_col, 0.78))
        iz0: f64 = 1.0 / az
        iz1: f64 = 1.0 / bz
        iz2: f64 = 1.0 / cz
        uz0: f64 = tu0 * iz0
        uz1: f64 = tu1 * iz1
        uz2: f64 = tu2 * iz2
        vz0: f64 = tv0 * iz0
        vz1: f64 = tv1 * iz1
        vz2: f64 = tv2 * iz2
        izr: f64 = (e0f * iz0 + e1f * iz1 + e2f * iz2) * ia
        dizx: f64 = fx0 * iz0 + fx1 * iz1 + fx2 * iz2
        dizy: f64 = fy0 * iz0 + fy1 * iz1 + fy2 * iz2''',
'''    iz0: f64 = 1.0 / az
    iz1: f64 = 1.0 / bz
    iz2: f64 = 1.0 / cz
    izr: f64 = (e0f * iz0 + e1f * iz1 + e2f * iz2) * ia
    dizx: f64 = fx0 * iz0 + fx1 * iz1 + fx2 * iz2
    dizy: f64 = fy0 * iz0 + fy1 * iz1 + fy2 * iz2
    zp: ptr[f64] = ptr[f64](zb)
    fp: ptr[u32] = ptr[u32](ss)
    smp: ptr[i32] = ptr[i32](addr(smap[0]))
    c_lit: u32 = u32(tri_col)
    if tri_tex != 0:
        c_alt: u32 = u32(shade(tri_col, 0.56))
        c_mid: u32 = u32(shade(tri_col, 0.78))
        uz0: f64 = tu0 * iz0
        uz1: f64 = tu1 * iz1
        uz2: f64 = tu2 * iz2
        vz0: f64 = tv0 * iz0
        vz1: f64 = tv1 * iz1
        vz2: f64 = tv2 * iz2''', "tri_smap iz setup")

rep('''            w2 = r2
            z = zr
            iz = izr
            uz = uzr''',
'''            w2 = r2
            iz = izr
            uz = uzr''', "tri_smap tex loop init")

rep('''                    idx = row + u64(x)
                    if z < zp[idx]:
                        zp[idx] = z
                        invw: f64 = 65536.0 / iz''',
'''                    idx = row + u64(x)
                    if iz > 0.0 and iz < 10.0 and iz > zp[idx]:
                        zp[idx] = iz
                        invw: f64 = 65536.0 / iz''', "tri_smap tex depth test")

rep('''                w2 += sx2
                z = z + dzx
                iz = iz + dizx
                uz = uz + duzx''',
'''                w2 += sx2
                iz = iz + dizx
                uz = uz + duzx''', "tri_smap tex x step")

rep('''            r2 += sy2
            zr = zr + dzy
            izr = izr + dizy
            uzr = uzr + duzy''',
'''            r2 += sy2
            izr = izr + dizy
            uzr = uzr + duzy''', "tri_smap tex y step")

rep('''            w2 = r2
            z = zr
            lu = ur
            lv = vr
            ld = dr''',
'''            w2 = r2
            iz = izr
            lu = ur
            lv = vr
            ld = dr''', "tri_smap smap loop init")

rep('''                    idx = row + u64(x)
                    if z < zp[idx]:
                        zp[idx] = z
                        su = lu >> 16
                        sv = lv >> 16
                        col = c_lit
                        if su >= 0 and su < 255 and sv >= 0 and sv < 255:
                            cmp = i32((ld >> 4) + 340)''',
'''                    idx = row + u64(x)
                    if iz > 0.0 and iz < 10.0 and iz > zp[idx]:
                        zp[idx] = iz
                        su = lu >> 16
                        sv = lv >> 16
                        col = c_lit
                        if su >= 0 and su < 255 and sv >= 0 and sv < 255:
                            cmp = i32((ld >> 4) + 340)''', "tri_smap smap depth test")

rep('''                w2 += sx2
                z = z + dzx
                lu += dux
                lv += dvx
                ld += ddx''',
'''                w2 += sx2
                iz = iz + dizx
                lu += dux
                lv += dvx
                ld += ddx''', "tri_smap smap x step")

rep('''            r2 += sy2
            zr = zr + dzy
            ur += duy
            vr += dvy
            dr += ddy''',
'''            r2 += sy2
            izr = izr + dizy
            ur += duy
            vr += dvy
            dr += ddy''', "tri_smap smap y step")

rep('''            w2 = r2
            z = zr
            row = u64(y) * SW
            x = minx
            while x < maxx:
                if (w0 | w1 | w2) >= 0:
                    idx = row + u64(x)
                    if z < zp[idx]:
                        zp[idx] = z
                        fp[idx] = c_lit
                w0 += sx0
                w1 += sx1
                w2 += sx2
                z = z + dzx
                x += 1
            r0 += sy0
            r1 += sy1
            r2 += sy2
            zr = zr + dzy
            y += 1''',
'''            w2 = r2
            iz = izr
            row = u64(y) * SW
            x = minx
            while x < maxx:
                if (w0 | w1 | w2) >= 0:
                    idx = row + u64(x)
                    if iz > 0.0 and iz < 10.0 and iz > zp[idx]:
                        zp[idx] = iz
                        fp[idx] = c_lit
                w0 += sx0
                w1 += sx1
                w2 += sx2
                iz = iz + dizx
                x += 1
            r0 += sy0
            r1 += sy1
            r2 += sy2
            izr = izr + dizy
            y += 1''', "tri_smap noshad loop")

# 2h. Multi-light rig in eval_blinn() and render()
rep('''def eval_blinn(px: f64, py: f64, pz: f64, nx: f64, ny: f64, nz: f64, base: u64, mat: u64):
# warm key light + cool sky hemisphere fill + Blinn-Phong specular for Matte(0), Glossy(1), Metal(2)
    key: f64 = nx * lit_lx + ny * lit_ly + nz * lit_lz
    if key < 0.0:
        key = 0.0
    fill: f64 = (0.0 - nx * lit_lx - nz * lit_lz) * 0.42
    if fill < 0.0:
        fill = 0.0
    hemi: f64 = 0.5 + 0.5 * ny
    # view vector + half vector for Blinn-Phong
    vx = c_ex - px
    vy = c_ey - py
    vz = c_ez - pz
    vlen = sqrt(vx * vx + vy * vy + vz * vz)
    ndh: f64 = 0.0
    if vlen > 0.0:
        vx = vx / vlen
        vy = vy / vlen
        vz = vz / vlen
        hx = lit_lx + vx
        hy = lit_ly + vy
        hz = lit_lz + vz
        hlen = sqrt(hx * hx + hy * hy + hz * hz)
        if hlen > 0.0:
            ndh = (nx * hx + ny * hy + nz * hz) / hlen
            if ndh < 0.0:
                ndh = 0.0
    br: f64 = f64((base >> 16) & 255)
    bg: f64 = f64((base >> 8) & 255)
    bb: f64 = f64(base & 255)
    # warm key (1.06, 0.99, 0.89) + cool hemisphere fill (0.82, 0.92, 1.14)
    kint: f64 = 0.72 * key * lit_int
    dr: f64 = 0.16 + kint * lit_cr + (0.14 * fill + 0.10 * hemi) * 0.82
    dg: f64 = 0.17 + kint * lit_cg + (0.14 * fill + 0.10 * hemi) * 0.92
    db: f64 = 0.20 + kint * lit_cb + (0.14 * fill + 0.10 * hemi) * 1.14
    s2 = ndh * ndh
    s4 = s2 * s2
    if mat == 0:
        sp = 0.04 * s4 * 255.0
        sh_r = br * dr + sp
        sh_g = bg * dg + sp
        sh_b = bb * db + sp
    elif mat == 1:
        s8 = s4 * s4
        s24 = s8 * s8 * s8
        sp = 0.68 * s24 * 255.0
        sh_r = br * (dr * 0.96) + sp * 1.02
        sh_g = bg * (dg * 0.96) + sp * 1.00
        sh_b = bb * (db * 0.96) + sp * 0.98
    else:
        s8 = s4 * s4
        s12 = s8 * s4
        sp = 0.92 * s12
        sh_r = br * (dr * 0.68 + sp * 1.15) + sp * 52.0
        sh_g = bg * (dg * 0.68 + sp * 1.10) + sp * 50.0
        sh_b = bb * (db * 0.68 + sp * 1.05) + sp * 48.0''',
'''def eval_blinn(px: f64, py: f64, pz: f64, nx: f64, ny: f64, nz: f64, base: u64, mat: u64):
# multi-light rig (up to 3 lights: key, fill, rim with directional/point falloff) + Blinn-Phong specular
    fill: f64 = (0.0 - nx * lit_lx - nz * lit_lz) * 0.42
    if fill < 0.0:
        fill = 0.0
    hemi: f64 = 0.5 + 0.5 * ny
    vx = c_ex - px
    vy = c_ey - py
    vz = c_ez - pz
    vlen = sqrt(vx * vx + vy * vy + vz * vz)
    if vlen > 0.0:
        vx = vx / vlen
        vy = vy / vlen
        vz = vz / vlen
    br: f64 = f64((base >> 16) & 255)
    bg: f64 = f64((base >> 8) & 255)
    bb: f64 = f64(base & 255)
    dr: f64 = 0.16 + (0.14 * fill + 0.10 * hemi) * 0.82
    dg: f64 = 0.17 + (0.14 * fill + 0.10 * hemi) * 0.92
    db: f64 = 0.20 + (0.14 * fill + 0.10 * hemi) * 1.14
    spr: f64 = 0.0
    spg: f64 = 0.0
    spb: f64 = 0.0
    if nlits <= 1 and (nlits == 0 or lt_pnt[0] == 0):
        key: f64 = nx * lit_lx + ny * lit_ly + nz * lit_lz
        if key < 0.0:
            key = 0.0
        kint: f64 = 0.72 * key * lit_int
        dr = dr + kint * lit_cr
        dg = dg + kint * lit_cg
        db = db + kint * lit_cb
        ndh: f64 = 0.0
        if vlen > 0.0:
            hx = lit_lx + vx
            hy = lit_ly + vy
            hz = lit_lz + vz
            hlen = sqrt(hx * hx + hy * hy + hz * hz)
            if hlen > 0.0:
                ndh = (nx * hx + ny * hy + nz * hz) / hlen
                if ndh < 0.0:
                    ndh = 0.0
        s2 = ndh * ndh
        s4 = s2 * s2
        if mat == 0:
            sp = 0.04 * s4 * 255.0
            sh_r = br * dr + sp
            sh_g = bg * dg + sp
            sh_b = bb * db + sp
        elif mat == 1:
            s8 = s4 * s4
            s24 = s8 * s8 * s8
            sp = 0.68 * s24 * 255.0
            sh_r = br * (dr * 0.96) + sp * 1.02
            sh_g = bg * (dg * 0.96) + sp * 1.00
            sh_b = bb * (db * 0.96) + sp * 0.98
        else:
            s8 = s4 * s4
            s12 = s8 * s4
            sp = 0.92 * s12
            sh_r = br * (dr * 0.68 + sp * 1.15) + sp * 52.0
            sh_g = bg * (dg * 0.68 + sp * 1.10) + sp * 50.0
            sh_b = bb * (db * 0.68 + sp * 1.05) + sp * 48.0
    else:
        li: u64 = 0
        while li < nlits:
            lx = lt_px[li]
            ly = lt_py[li]
            lz = lt_pz[li]
            att: f64 = 1.0
            if lt_pnt[li] != 0:
                dx = lx - px
                dy = ly - py
                dz = lz - pz
                d2 = dx * dx + dy * dy + dz * dz
                dist = sqrt(d2)
                if dist > 0.001:
                    lx = dx / dist
                    ly = dy / dist
                    lz = dz / dist
                att = 1.4 / (1.0 + 0.045 * dist + 0.025 * d2)
            ndl = nx * lx + ny * ly + nz * lz
            if ndl > 0.0:
                w = 0.68 * ndl * lt_int[li] * att
                dr = dr + w * lt_cr[li]
                dg = dg + w * lt_cg[li]
                db = db + w * lt_cb[li]
                if vlen > 0.0:
                    hx = lx + vx
                    hy = ly + vy
                    hz = lz + vz
                    hlen = sqrt(hx * hx + hy * hy + hz * hz)
                    if hlen > 0.0:
                        ndh2 = (nx * hx + ny * hy + nz * hz) / hlen
                        if ndh2 > 0.0:
                            s2 = ndh2 * ndh2
                            s4 = s2 * s2
                            sw: f64 = 0.0
                            if mat == 0:
                                sw = 0.04 * s4 * 255.0 * lt_int[li] * att
                            elif mat == 1:
                                s8 = s4 * s4
                                sw = 0.62 * s8 * s8 * s8 * 255.0 * lt_int[li] * att
                            else:
                                s8 = s4 * s4
                                sw = 0.85 * s8 * s4 * lt_int[li] * att
                            spr = spr + sw * lt_cr[li]
                            spg = spg + sw * lt_cg[li]
                            spb = spb + sw * lt_cb[li]
            li += 1
        if mat == 0:
            sh_r = br * dr + spr
            sh_g = bg * dg + spg
            sh_b = bb * db + spb
        elif mat == 1:
            sh_r = br * (dr * 0.96) + spr
            sh_g = bg * (dg * 0.96) + spg
            sh_b = bb * (db * 0.96) + spb
        else:
            sh_r = br * (dr * 0.68 + spr * 1.15) + spr * 52.0
            sh_g = bg * (dg * 0.68 + spg * 1.10) + spg * 50.0
            sh_b = bb * (db * 0.68 + spb * 1.05) + spb * 48.0''', "eval_blinn multi-light + point falloff")

rep('''    lo = find_active_light()
    if lo != 999:
        lit_lx = centroid(lo, 0)
        lit_ly = centroid(lo, 1)
        lit_lz = centroid(lo, 2)
        if lit_ly < 0.25:
            lit_ly = 0.25
        lc = ocol[lo]
        lit_cr = 0.50 + f64((lc >> 16) & 255) / 255.0 * 0.65
        lit_cg = 0.50 + f64((lc >> 8) & 255) / 255.0 * 0.65
        lit_cb = 0.50 + f64(lc & 255) / 255.0 * 0.65
        lit_int = olit_int[lo]
    else:
        lang: f64 = (42.0 + lit_yaw) * PI / 180.0
        lit_lx = 0.60 * ksin(lang)
        lit_ly = 0.80
        lit_lz = 0.60 * kcos(lang)
        lit_cr = 1.06
        lit_cg = 0.99
        lit_cb = 0.89
        lit_int = 1.0''',
'''    nlits = 0
    lo_scan: u64 = 0
    while lo_scan < nnames and nlits < 3:
        if obj_on[lo_scan] != 0 and ohid[lo_scan] == 0 and otype[lo_scan] == 10:
            lx_ = centroid(lo_scan, 0)
            ly_ = centroid(lo_scan, 1)
            lz_ = centroid(lo_scan, 2)
            lc_ = ocol[lo_scan]
            lt_cr[nlits] = 0.45 + f64((lc_ >> 16) & 255) / 255.0 * 0.75
            lt_cg[nlits] = 0.45 + f64((lc_ >> 8) & 255) / 255.0 * 0.75
            lt_cb[nlits] = 0.45 + f64(lc_ & 255) / 255.0 * 0.75
            lt_int[nlits] = olit_int[lo_scan]
            lt_pnt[nlits] = olit_mode[lo_scan]
            if olit_mode[lo_scan] != 0:
                lt_px[nlits] = lx_
                lt_py[nlits] = ly_
                lt_pz[nlits] = lz_
            else:
                if ly_ < 0.25:
                    ly_ = 0.25
                dl_ = sqrt(lx_ * lx_ + ly_ * ly_ + lz_ * lz_)
                if dl_ < 0.001:
                    lx_ = 0.4
                    ly_ = 0.8
                    lz_ = 0.4
                    dl_ = sqrt(lx_ * lx_ + ly_ * ly_ + lz_ * lz_)
                lt_px[nlits] = lx_ / dl_
                lt_py[nlits] = ly_ / dl_
                lt_pz[nlits] = lz_ / dl_
            nlits += 1
        lo_scan += 1
    if nlits > 0:
        lo = find_active_light()
        lit_lx = centroid(lo, 0)
        lit_ly = centroid(lo, 1)
        lit_lz = centroid(lo, 2)
        if lit_ly < 0.25:
            lit_ly = 0.25
        lit_cr = lt_cr[0]
        lit_cg = lt_cg[0]
        lit_cb = lt_cb[0]
        lit_int = lt_int[0]
    else:
        lang: f64 = (42.0 + lit_yaw) * PI / 180.0
        lit_lx = 0.60 * ksin(lang)
        lit_ly = 0.80
        lit_lz = 0.60 * kcos(lang)
        lit_cr = 1.06
        lit_cg = 0.99
        lit_cb = 0.89
        lit_int = 1.0''', "render() collect up to 3 lights")

# 2i. Wire eval_uv_tri into draw_obj()
rep('''            if fn == 3:
                if tri_tex != 0:
                    tri_u0 = gu(o, f, 0)
                    tri_v0 = gv(o, f, 0)
                    tri_u1 = gu(o, f, 1)
                    tri_v1 = gv(o, f, 1)
                    tri_u2 = gu(o, f, 2)
                    tri_v2 = gv(o, f, 2)
                if sm != 0:
                    emit_smooth(i0, i1, i2, fcol)
                else:
                    emit(o, i0, i1, i2, fcol)
            else:
                i3 = gfv(o, f, 3)
                if sm != 0:
                    if tri_tex != 0:
                        tri_u0 = gu(o, f, 0)
                        tri_v0 = gv(o, f, 0)
                        tri_u1 = gu(o, f, 1)
                        tri_v1 = gv(o, f, 1)
                        tri_u2 = gu(o, f, 2)
                        tri_v2 = gv(o, f, 2)
                        emit_smooth(i0, i1, i2, fcol)
                        tri_u0 = gu(o, f, 0)
                        tri_v0 = gv(o, f, 0)
                        tri_u1 = gu(o, f, 2)
                        tri_v1 = gv(o, f, 2)
                        tri_u2 = gu(o, f, 3)
                        tri_v2 = gv(o, f, 3)
                        emit_smooth(i0, i2, i3, fcol)
                    else:
                        emit_smooth(i0, i1, i2, fcol)
                        emit_smooth(i0, i2, i3, fcol)
                else:
                    if tri_tex != 0:
                        tri_u0 = gu(o, f, 0)
                        tri_v0 = gv(o, f, 0)
                        tri_u1 = gu(o, f, 1)
                        tri_v1 = gv(o, f, 1)
                        tri_u2 = gu(o, f, 2)
                        tri_v2 = gv(o, f, 2)
                        emit(o, i0, i1, i2, fcol)
                        tri_u0 = gu(o, f, 0)
                        tri_v0 = gv(o, f, 0)
                        tri_u1 = gu(o, f, 2)
                        tri_v1 = gv(o, f, 2)
                        tri_u2 = gu(o, f, 3)
                        tri_v2 = gv(o, f, 3)
                        emit(o, i0, i2, i3, fcol)
                    else:
                        quad(o, i0, i1, i2, i3, fcol)''',
'''            if fn == 3:
                if tri_tex != 0:
                    eval_uv_tri(o, f, i0, i1, i2, 0, 1, 2)
                if sm != 0:
                    emit_smooth(i0, i1, i2, fcol)
                else:
                    emit(o, i0, i1, i2, fcol)
            else:
                i3 = gfv(o, f, 3)
                if sm != 0:
                    if tri_tex != 0:
                        eval_uv_tri(o, f, i0, i1, i2, 0, 1, 2)
                        emit_smooth(i0, i1, i2, fcol)
                        eval_uv_tri(o, f, i0, i2, i3, 0, 2, 3)
                        emit_smooth(i0, i2, i3, fcol)
                    else:
                        emit_smooth(i0, i1, i2, fcol)
                        emit_smooth(i0, i2, i3, fcol)
                else:
                    if tri_tex != 0:
                        eval_uv_tri(o, f, i0, i1, i2, 0, 1, 2)
                        emit(o, i0, i1, i2, fcol)
                        eval_uv_tri(o, f, i0, i2, i3, 0, 2, 3)
                        emit(o, i0, i2, i3, fcol)
                    else:
                        quad(o, i0, i1, i2, i3, fcol)''', "draw_obj eval_uv_tri")

# 2j. Add action functions: do_parent_toggle, do_toggle_light_mode, do_cycle_uv_proj, do_cycle_tex_scale, edit_smooth_brush, do_render_seq
rep('''def do_render_f12():''',
'''@unsafe
def do_parent_toggle():
    if ensure_sel() == 0:
        return
    p = u64(addr(sbuf[0]))
    n = put_str(p, 0, "parent name=")
    n = put_name(p, n, sel)
    n = put_str(p, n, " to=")
    if opar[sel] != 999:
        n = put_str(p, n, "none")
        mem_set8(p + n, 0)
        append_op(p, n)
        set_status("Unparented", 0)
        log_state("parent")
        return
    tgt: u64 = 999
    k: u64 = 0
    while k < nnames:
        if k != sel and obj_on[k] != 0 and osel[k] != 0:
            tgt = k
            break
        k += 1
    if tgt == 999:
        k = sel
        while k > 0:
            k -= 1
            if obj_on[k] != 0 and is_descendant(k, sel) == 0:
                tgt = k
                break
    if tgt == 999:
        set_status("No parent target", 1)
        return
    n = put_name(p, n, tgt)
    mem_set8(p + n, 0)
    append_op(p, n)
    set_status("Parented object", 0)
    log_state("parent")

@unsafe
def do_toggle_light_mode():
    if ensure_sel() == 0 or otype[sel] != 10:
        return
    nm_: u64 = 1
    if olit_mode[sel] != 0:
        nm_ = 0
    p = u64(addr(sbuf[0]))
    n = put_str(p, 0, "set_light_mode name=")
    n = put_name(p, n, sel)
    n = put_str(p, n, " m=")
    n = put_dec(p, n, nm_)
    mem_set8(p + n, 0)
    append_op(p, n)
    if nm_ != 0:
        set_status("Light mode: POINT", 0)
    else:
        set_status("Light mode: DIR", 0)
    log_state("light_mode")

@unsafe
def do_cycle_uv_proj():
    if ensure_sel() == 0:
        return
    nm_ = (u64(ouv_mode[sel]) + 1) & 3
    p = u64(addr(sbuf[0]))
    n = put_str(p, 0, "set_uv_proj name=")
    n = put_name(p, n, sel)
    n = put_str(p, n, " m=")
    n = put_dec(p, n, nm_)
    n = put_str(p, n, " s=")
    n = put_num(p, n, otex_sc[sel])
    mem_set8(p + n, 0)
    append_op(p, n)
    if nm_ == 0:
        set_status("UV Proj: Default", 0)
    elif nm_ == 1:
        set_status("UV Proj: Box", 0)
    elif nm_ == 2:
        set_status("UV Proj: Sphere", 0)
    else:
        set_status("UV Proj: Cylinder", 0)
    log_state("uv_proj")

@unsafe
def do_cycle_tex_scale():
    if ensure_sel() == 0:
        return
    sc = otex_sc[sel]
    nsc: f64 = 2.0
    if sc >= 2.9:
        nsc = 0.5
    elif sc >= 1.9:
        nsc = 3.0
    elif sc >= 0.9:
        nsc = 2.0
    else:
        nsc = 1.0
    p = u64(addr(sbuf[0]))
    n = put_str(p, 0, "set_uv_proj name=")
    n = put_name(p, n, sel)
    n = put_str(p, n, " m=")
    n = put_dec(p, n, u64(ouv_mode[sel]))
    n = put_str(p, n, " s=")
    n = put_num(p, n, nsc)
    mem_set8(p + n, 0)
    append_op(p, n)
    set_status("Texture scale updated", 0)
    log_state("uv_proj")

@unsafe
def edit_smooth_brush():
    if ensure_sel() == 0 or edit_mode == 0:
        return
    p = u64(addr(sbuf[0]))
    n = put_str(p, 0, "smooth_brush name=")
    n = put_name(p, n, sel)
    n = put_str(p, n, " f=")
    n = put_dec(p, n, sel_f)
    mem_set8(p + n, 0)
    append_op(p, n)
    set_status("Smooth brush pass", 0)
    log_state("smooth_brush")

@unsafe
def do_render_f12_slot(seq_slot: u64):
    rw: u64 = 600
    rh: u64 = 450
    rx0: u64 = 194
    ry0: u64 = 46
    npix: u64 = rw * rh
    if f12_acc == 0:
        f12_acc = mem_alloc(npix * 3 * 2 + 4096)
    if f12_ppm == 0:
        f12_ppm = mem_alloc(npix * 3 + 4096)
    if f12_acc == 0 or f12_ppm == 0:
        set_status("Render OOM", 1)
        return
    acc: ptr[u16] = ptr[u16](f12_acc)
    zi: u64 = 0
    while zi < npix * 3:
        acc[zi] = 0
        zi += 1
    sv_cam = cam_view
    sv_wire = wire_mode
    sv_edit = edit_mode
    sv_sh = shadows_on
    if seq_slot == 99 and find_active_cam() != 999:
        cam_view = 1
    elif seq_slot != 99 and nkf > 0 and find_active_cam() != 999:
        cam_view = 1
    else:
        cam_view = 0
    wire_mode = 0
    edit_mode = 0
    shadows_on = 1
    f12_mode = 1
    sp2: ptr[u32] = ptr[u32](ss)
    ps: u64 = 0
    while ps < 4:
        if ps == 0:
            f12_jx = 0.0 - 0.25
            f12_jy = 0.0 - 0.25
        elif ps == 1:
            f12_jx = 0.25
            f12_jy = 0.0 - 0.25
        elif ps == 2:
            f12_jx = 0.0 - 0.25
            f12_jy = 0.25
        else:
            f12_jx = 0.25
            f12_jy = 0.25
        render()
        y: u64 = 0
        while y < rh:
            srow = (ry0 + y) * SW + rx0
            drow = y * rw * 3
            x: u64 = 0
            while x < rw:
                c = u64(sp2[srow + x])
                di = drow + x * 3
                acc[di] = u16(u64(acc[di]) + ((c >> 16) & 255))
                acc[di + 1] = u16(u64(acc[di + 1]) + ((c >> 8) & 255))
                acc[di + 2] = u16(u64(acc[di + 2]) + (c & 255))
                x += 1
            y += 1
        ps += 1
    f12_mode = 0
    f12_jx = 0.0
    f12_jy = 0.0
    cam_view = sv_cam
    wire_mode = sv_wire
    edit_mode = sv_edit
    shadows_on = sv_sh
    ppm: ptr[u8] = ptr[u8](f12_ppm)
    hdr = put_str(f12_ppm, 0, "P6\n600 450\n255\n")
    pi: u64 = 0
    while pi < npix * 3:
        ppm[hdr + pi] = u8(u64(acc[pi]) >> 2)
        pi += 1
    total = hdr + npix * 3
    off: u64 = 0
    ok: u64 = 1
    base_knd: u64 = 8
    if seq_slot < 4:
        base_knd = 16 | (seq_slot << 5)
    while off < total:
        cn = total - off
        if cn > 32768:
            cn = 32768
        knd = base_knd
        if off > 0:
            knd = base_knd | 2
        if kiln_export(f12_ppm + off, cn, knd) != cn:
            ok = 0
            break
        off += cn
    if ok != 0 and seq_slot == 99:
        out("kiln: rendered render.ppm (600x450, ")
        out_u64(total)
        out(" bytes, 4x SSAA)\n")
        flush()
        set_status("Rendered render.ppm (600x450 4x SSAA)", 0)

@unsafe
def do_render_seq():
    sv_yaw = cam_yaw
    sv_fr = cur_frame
    sf: u64 = 0
    while sf < 4:
        if nkf > 0:
            cur_frame = 1 + sf * 7
            replay(head)
        else:
            cam_yaw = sv_yaw + f64(sf) * 90.0
        do_render_f12_slot(sf)
        sf += 1
    cam_yaw = sv_yaw
    cur_frame = sv_fr
    if nkf > 0:
        replay(head)
    out("kiln: rendered sequence (4 frames: seq00.ppm..seq03.ppm)\n")
    flush()
    set_status("Rendered 4-frame sequence (seq00..03.ppm)", 0)

def do_render_f12():''', "Stage 16 actions + do_render_seq")

# 2k. UI: Light DIR/PNT toggle in SELECTED box + Outliner child indent '>'
rep('''        elif otype[sel] == 10:
            n = put_str(p, 0, "INT ")
            n = put_num(p, n, olit_int[sel])
            mem_set8(p + n, 0)
            rect(132, 377, 17, 11, C_BTN)
            draw_text(138, 379, "-", C_TEXT)
            rect(153, 377, 17, 11, C_BTN)
            draw_text(159, 379, "+", C_TEXT)''',
'''        elif otype[sel] == 10:
            n = put_str(p, 0, "INT ")
            n = put_num(p, n, olit_int[sel])
            mem_set8(p + n, 0)
            rect(92, 377, 34, 11, C_BTN)
            if olit_mode[sel] != 0:
                draw_text(97, 379, "PNT", 0xFFD24A)
            else:
                draw_text(97, 379, "DIR", C_TEXT)
            rect(132, 377, 17, 11, C_BTN)
            draw_text(138, 379, "-", C_TEXT)
            rect(153, 377, 17, 11, C_BTN)
            draw_text(159, 379, "+", C_TEXT)''', "SELECTED Light DIR/PNT button")

rep('''            if ohid[o] != 0:
                draw_text(22, y, name_ptr(o), C_DIM)
                draw_text(PANEL - 30, y, "[H]", C_DIM)
            else:
                draw_text(22, y, name_ptr(o), col2)''',
'''            nx_o: u64 = 22
            if opar[o] != 999:
                draw_text(22, y, ">", C_DIM)
                nx_o = 30
            if ohid[o] != 0:
                draw_text(nx_o, y, name_ptr(o), C_DIM)
                draw_text(PANEL - 30, y, "[H]", C_DIM)
            else:
                draw_text(nx_o, y, name_ptr(o), col2)''', "Outliner child indent")

# 2l. Click handler for Light DIR/PNT toggle at x=92..126, y=377..388
rep('''                elif otype[sel] == 10:
                    if mx >= 132 and mx < 150:''',
'''                elif otype[sel] == 10:
                    if mx >= 92 and mx < 126:
                        do_toggle_light_mode()
                        show()
                    elif mx >= 132 and mx < 150:''', "Click handler for Light DIR/PNT")

# 2m. Keybindings: Alt+B (Edit Smooth Brush), Alt+P (Parent), Alt+U (UV proj), Alt+S (Tex scale), Shift+F12 (Sequence render)
rep('''    elif e == 0 and code == 0x30:
        if edit_mode != 0:
            edit_bevel()
        else:
            add_prim(1)
    elif e == 0 and code == 0x19:
        add_prim(8)''',
'''    elif e == 0 and code == 0x30:
        if edit_mode != 0 and alt != 0:
            edit_smooth_brush()
        elif edit_mode != 0:
            edit_bevel()
        else:
            add_prim(1)
    elif e == 0 and code == 0x19:
        if alt != 0 and edit_mode == 0:
            do_parent_toggle()
        else:
            add_prim(8)''', "Keybindings Alt+B and Alt+P")

rep('''    elif e == 0 and code == 0x16:
        if shift != 0:
            do_redo()
        else:
            do_undo()''',
'''    elif e == 0 and code == 0x16:
        if alt != 0 and edit_mode == 0:
            do_cycle_uv_proj()
        elif shift != 0:
            do_redo()
        else:
            do_undo()''', "Keybinding Alt+U")

rep('''    elif e == 0 and code == 0x1F:
        if ctrl != 0:
            do_save()
        elif shift != 0:
            snap_sel_grid()
        else:
            modal_start(2, 0, 0)
            return''',
'''    elif e == 0 and code == 0x1F:
        if ctrl != 0:
            do_save()
        elif alt != 0 and edit_mode == 0:
            do_cycle_tex_scale()
        elif shift != 0:
            snap_sel_grid()
        else:
            modal_start(2, 0, 0)
            return''', "Keybinding Alt+S")

rep('''    elif e == 0 and code == 0x58:
        do_render_f12()''',
'''    elif e == 0 and code == 0x58:
        if shift != 0:
            do_render_seq()
        else:
            do_render_f12()''', "Keybinding Shift+F12")

kiln_p.write_text(src)
print("Successfully wrote Stage 16 kiln.cud! Total bytes:", len(src))
