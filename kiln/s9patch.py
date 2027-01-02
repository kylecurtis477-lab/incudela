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

P = (_KILN_REPO + '/examples/user/kiln.cud')

# 1. Journal op kinds 26..29 + vlist buffer for single-entry move_verts & merge_verts
rep(P,
'''op_end: u64[2048]''',
'''op_end: u64[2048]
op_vs_off: u64[2048]
op_vs_len: u64[2048]
vlist_buf: u16[16384]
vlist_n: u64''')

rep(P,
'''    nops = 0
    nnames = 0''',
'''    nops = 0
    nnames = 0
    vlist_n = 0''')

rep(P,
'''            elif tok_is("dup") != 0:
                kind = 25''',
'''            elif tok_is("dup") != 0:
                kind = 25
            elif tok_is("move_verts") != 0:
                kind = 26
            elif tok_is("merge_verts") != 0:
                kind = 27
            elif tok_is("add_sphere") != 0:
                kind = 28
            elif tok_is("add_torus") != 0:
                kind = 29''')

rep(P,
'''            px_: f64 = 0.0
            py_: f64 = 0.0
            pz_: f64 = 0.0
            seen: u64 = 0''',
'''            px_: f64 = 0.0
            py_: f64 = 0.0
            pz_: f64 = 0.0
            vs_off: u64 = vlist_n
            vs_len: u64 = 0
            seen: u64 = 0''')

rep(P,
'''                elif kl == 3 and k0 == 115 and k1 == 114:
                    kid = 28''',
'''                elif kl == 3 and k0 == 115 and k1 == 114:
                    kid = 28
                elif kl == 2 and k0 == 118 and k1 == 115:
                    kid = 29''')

rep(P,
'''                    d = f64(so)
                    seen = seen | (1 << kid)
                else:''',
'''                    d = f64(so)
                    seen = seen | (1 << kid)
                elif kid == 29:
                    # comma-separated vertex indices: vs=0,2,5,7
                    vs_off = vlist_n
                    vs_len = 0
                    vp = vs
                    while vp < ve:
                        vv: u64 = 0
                        got_d: u64 = 0
                        while vp < ve and jt(vp) >= 48 and jt(vp) <= 57:
                            vv = vv * 10 + (jt(vp) - 48)
                            got_d = 1
                            vp += 1
                        if got_d != 0 and vlist_n < 16384:
                            vlist_buf[vlist_n] = u16(vv)
                            vlist_n += 1
                            vs_len += 1
                        if vp < ve and jt(vp) == 44:
                            vp += 1
                        elif vp < ve:
                            fail(line, "bad vs list")
                            break
                    seen = seen | (1 << kid)
                else:''')

rep(P,
'''            if kind == 1 or kind == 8 or kind == 9 or kind == 25:
                is_add = 1
            if err_line == 0 and kind != 0 and nops < MAXOPS:
                if is_add != 0 or (kind >= 2 and kind <= 4) or kind == 7 or (kind >= 10 and kind <= 25):''',
'''            if kind == 1 or kind == 8 or kind == 9 or kind == 25 or kind == 28 or kind == 29:
                is_add = 1
            if err_line == 0 and kind != 0 and nops < MAXOPS:
                if is_add != 0 or (kind >= 2 and kind <= 4) or kind == 7 or (kind >= 10 and kind <= 29):''')

rep(P,
'''                op_start[nops] = lstart
                nops += 1''',
'''                op_start[nops] = lstart
                op_vs_off[nops] = vs_off
                op_vs_len[nops] = vs_len
                nops += 1''')

# 2. UV Sphere (t=4) & Torus (t=5) in make_prim() + do_merge_verts_op()
rep(P,
'''        k: u64 = 0
        while k < CYL_N:
            k2 = (k + 1) % CYL_N
            add_f4(o, k, CYL_N + k, CYL_N + k2, k2, 1)
            add_f3(o, CYL_N + k2, CYL_N + k, CYL_N * 2 + 1, 0)
            add_f3(o, k, k2, CYL_N * 2, 0)
            k += 1''',
'''        k: u64 = 0
        while k < CYL_N:
            k2 = (k + 1) % CYL_N
            add_f4(o, k, CYL_N + k, CYL_N + k2, k2, 1)
            add_f3(o, CYL_N + k2, CYL_N + k, CYL_N * 2 + 1, 0)
            add_f3(o, k, k2, CYL_N * 2, 0)
            k += 1
    if t == 4:
        # UV Sphere: 16 lon x 8 lat bands (114 verts, 128 faces)
        onv[o] = 0
        onf[o] = 0
        SEG: u64 = 16
        RING: u64 = 8
        setv(o, 0, 0.0, 0.0 - hy, 0.0)
        nv: u64 = 1
        r: u64 = 1
        while r < RING:
            phi: f64 = (0.0 - PI * 0.5) + f64(r) * PI / f64(RING)
            cp = kcos(phi)
            sp = ksin(phi)
            s_i: u64 = 0
            while s_i < SEG:
                th: f64 = f64(s_i) * 2.0 * PI / f64(SEG)
                setv(o, nv, hx * cp * kcos(th), hy * sp, hz * cp * ksin(th))
                nv += 1
                s_i += 1
            r += 1
        npole = nv
        setv(o, npole, 0.0, hy, 0.0)
        onv[o] = npole + 1
        s_i = 0
        while s_i < SEG:
            s2 = (s_i + 1) % SEG
            add_f3(o, 0, 1 + s_i, 1 + s2, 0)
            s_i += 1
        r = 0
        while r + 1 < RING - 1:
            b0 = 1 + r * SEG
            b1 = 1 + (r + 1) * SEG
            s_i = 0
            while s_i < SEG:
                s2 = (s_i + 1) % SEG
                add_f4(o, b0 + s_i, b1 + s_i, b1 + s2, b0 + s2, 0)
                s_i += 1
            r += 1
        topb = 1 + (RING - 2) * SEG
        s_i = 0
        while s_i < SEG:
            s2 = (s_i + 1) % SEG
            add_f3(o, topb + s_i, npole, topb + s2, 0)
            s_i += 1
    elif t == 5:
        # Torus: 16 major x 10 minor (160 verts, 160 quads)
        onv[o] = 0
        onf[o] = 0
        MAJ: u64 = 16
        MIN: u64 = 10
        Rm: f64 = 0.68
        rm: f64 = 0.28
        nv = 0
        mi: u64 = 0
        while mi < MAJ:
            u_ang: f64 = f64(mi) * 2.0 * PI / f64(MAJ)
            cu = kcos(u_ang)
            su = ksin(u_ang)
            ni: u64 = 0
            while ni < MIN:
                v_ang: f64 = f64(ni) * 2.0 * PI / f64(MIN)
                cv = kcos(v_ang)
                sv = ksin(v_ang)
                rr = Rm + rm * cv
                setv(o, nv, hx * rr * cu, hy * rm * sv, hz * rr * su)
                nv += 1
                ni += 1
            mi += 1
        onv[o] = nv
        mi = 0
        while mi < MAJ:
            m2 = (mi + 1) % MAJ
            ni = 0
            while ni < MIN:
                n2 = (ni + 1) % MIN
                v00 = mi * MIN + ni
                v10 = m2 * MIN + ni
                v11 = m2 * MIN + n2
                v01 = mi * MIN + n2
                add_f4(o, v00, v01, v11, v10, 0)
                ni += 1
            mi += 1''')

rep(P,
'''def do_del_face_op(o: u64, f: u64):''',
'''def do_merge_verts_op(o: u64, off: u64, ln: u64):
# merge/weld vertices in vlist_buf[off..off+ln-1] to their centroid, collapsing degenerate faces
    if ln < 2:
        return
    sx: f64 = 0.0
    sy: f64 = 0.0
    sz: f64 = 0.0
    cnt: u64 = 0
    vt: u64 = 999
    j: u64 = 0
    while j < ln:
        vi = u64(vlist_buf[off + j])
        if vi < onv[o]:
            if vt == 999:
                vt = vi
            sx = sx + gx(o, vi)
            sy = sy + gy(o, vi)
            sz = sz + gz(o, vi)
            cnt += 1
        j += 1
    if cnt < 2 or vt == 999:
        return
    setv(o, vt, sx / f64(cnt), sy / f64(cnt), sz / f64(cnt))
    # remap merged vertices to vt across all faces, dropping degenerate faces
    nf = onf[o]
    out_f: u64 = 0
    f: u64 = 0
    while f < nf:
        fn = gfn(o, f)
        sm = u64(of_sm[o * MAXF + f])
        tmp: u64[4]
        tn: u64 = 0
        k: u64 = 0
        while k < fn:
            vi = gfv(o, f, k)
            j = 0
            while j < ln:
                if vi == u64(vlist_buf[off + j]):
                    vi = vt
                    break
                j += 1
            # deduplicate consecutive/repeated vertex in face
            dup: u64 = 0
            q: u64 = 0
            while q < tn:
                if tmp[q] == vi:
                    dup = 1
                    break
                q += 1
            if dup == 0:
                tmp[tn] = vi
                tn += 1
            k += 1
        if tn == 3:
            set_f3(o, out_f, tmp[0], tmp[1], tmp[2], sm)
            out_f += 1
        elif tn == 4:
            set_f4(o, out_f, tmp[0], tmp[1], tmp[2], tmp[3], sm)
            out_f += 1
        f += 1
    if out_f > 0:
        onf[o] = out_f

def do_del_face_op(o: u64, f: u64):''')

# 3. Replay: handle add_sphere (28), add_torus (29), move_verts (26), merge_verts (27)
rep(P,
'''            if k == 1 or k == 8 or k == 9:
                t = 1
                if k == 8:
                    t = 2
                if k == 9:
                    t = 3
                make_prim(o, t, op_a[i], op_b[i], op_c[i])
                if op_x[i] != 0.0 or op_y[i] != 0.0 or op_z[i] != 0.0:
                    v0: u64 = 0
                    while v0 < onv[o]:
                        setv(o, v0, gx(o, v0) + op_x[i], gy(o, v0) + op_y[i], gz(o, v0) + op_z[i])
                        v0 += 1
                ocol_idx[o] = o % 8
                ocol[o] = box_col(ocol_idx[o])
                osmooth[o] = 0
                omat[o] = 0
                obj_on[o] = 1''',
'''            if k == 1 or k == 8 or k == 9 or k == 28 or k == 29:
                t = 1
                if k == 8:
                    t = 2
                elif k == 9:
                    t = 3
                elif k == 28:
                    t = 4
                elif k == 29:
                    t = 5
                make_prim(o, t, op_a[i], op_b[i], op_c[i])
                if op_x[i] != 0.0 or op_y[i] != 0.0 or op_z[i] != 0.0:
                    v0: u64 = 0
                    while v0 < onv[o]:
                        setv(o, v0, gx(o, v0) + op_x[i], gy(o, v0) + op_y[i], gz(o, v0) + op_z[i])
                        v0 += 1
                ocol_idx[o] = o % 8
                ocol[o] = box_col(ocol_idx[o])
                if t == 4 or t == 5:
                    osmooth[o] = 1
                else:
                    osmooth[o] = 0
                omat[o] = 0
                obj_on[o] = 1''')

rep(P,
'''            elif k == 25:
                do_dup_op(o, u64(op_d[i]))
                live_ops += 1''',
'''            elif k == 25:
                do_dup_op(o, u64(op_d[i]))
                live_ops += 1
            elif k == 26 and obj_on[o] != 0:
                vo = op_vs_off[i]
                vl_n = op_vs_len[i]
                vj: u64 = 0
                while vj < vl_n:
                    vi = u64(vlist_buf[vo + vj])
                    if vi < onv[o]:
                        setv(o, vi, gx(o, vi) + op_a[i], gy(o, vi) + op_b[i], gz(o, vi) + op_c[i])
                    vj += 1
                live_ops += 1
            elif k == 27 and obj_on[o] != 0:
                do_merge_verts_op(o, op_vs_off[i], op_vs_len[i])
                live_ops += 1''')

# 4. Viewport state: ortho_mode, lit_yaw, c_dist, shadows_on, box_sel marquee state
rep(P,
'''wire_mode: u64
axis_lock: u64''',
'''wire_mode: u64
axis_lock: u64
ortho_mode: u64
shadows_on: u64
lit_yaw: f64
c_dist: f64
box_sel_on: u64
box_x0: i64
box_y0: i64
box_x1: i64
box_y1: i64''')

# 5. Orthographic projection in proj_x / proj_y + Studio light rotation in setup_camera()
rep(P,
'''def proj_x(x: f64, y: f64, z: f64) -> f64:
    wx = x - c_ex
    wy = y - c_ey
    wz = z - c_ez
    vx: f64 = wx * c_rx + wz * c_rz
    vz: f64 = wx * c_fx + wy * c_fy + wz * c_fz
    if vz < 0.1:
        vz = 0.1
    return c_cx + vx * c_focal / vz

def proj_y(x: f64, y: f64, z: f64) -> f64:
    wx = x - c_ex
    wy = y - c_ey
    wz = z - c_ez
    vy: f64 = wx * c_ux + wy * c_uy + wz * c_uz
    vz: f64 = wx * c_fx + wy * c_fy + wz * c_fz
    if vz < 0.1:
        vz = 0.1
    return c_cy - vy * c_focal / vz''',
'''def proj_x(x: f64, y: f64, z: f64) -> f64:
    wx = x - c_ex
    wy = y - c_ey
    wz = z - c_ez
    vx: f64 = wx * c_rx + wz * c_rz
    if ortho_mode != 0:
        return c_cx + vx * c_focal / c_dist
    vz: f64 = wx * c_fx + wy * c_fy + wz * c_fz
    if vz < 0.1:
        vz = 0.1
    return c_cx + vx * c_focal / vz

def proj_y(x: f64, y: f64, z: f64) -> f64:
    wx = x - c_ex
    wy = y - c_ey
    wz = z - c_ez
    vy: f64 = wx * c_ux + wy * c_uy + wz * c_uz
    if ortho_mode != 0:
        return c_cy - vy * c_focal / c_dist
    vz: f64 = wx * c_fx + wy * c_fy + wz * c_fz
    if vz < 0.1:
        vz = 0.1
    return c_cy - vy * c_focal / vz''')

rep(P,
'''    c_focal = f64(SH - TOPBAR - STATUS_H) * 1.25
    # centre the view in the viewport area right of the panel
    c_cx = f64(PANEL + SW) / 2.0
    c_cy = f64(TOPBAR + SH - STATUS_H) / 2.0
    lit_lx = 0.4
    lit_ly = 0.8
    lit_lz = 0.45
    ll: f64 = sqrt(lit_lx * lit_lx + lit_ly * lit_ly + lit_lz * lit_lz)
    lit_lx = lit_lx / ll
    lit_ly = lit_ly / ll
    lit_lz = lit_lz / ll''',
'''    c_dist = d
    c_focal = f64(SH - TOPBAR - STATUS_H) * 1.25
    # centre the view in the viewport area right of the panel
    c_cx = f64(PANEL + SW) / 2.0
    c_cy = f64(TOPBAR + SH - STATUS_H) / 2.0
    lang: f64 = (42.0 + lit_yaw) * PI / 180.0
    lit_lx = 0.60 * ksin(lang)
    lit_ly = 0.80
    lit_lz = 0.60 * kcos(lang)
    ll: f64 = sqrt(lit_lx * lit_lx + lit_ly * lit_ly + lit_lz * lit_lz)
    lit_lx = lit_lx / ll
    lit_ly = lit_ly / ll
    lit_lz = lit_lz / ll''')

# 6. Ground contact shadows (planar projection onto Y=0.004 along directional key light, z-buffered against double-darkening)
rep(P,
'''@unsafe
def render():
    clear_ss()
    tris_drawn = 0
    setup_camera()
    draw_grid()
    o: u64 = 0
    while o < nnames:
        if obj_on[o] != 0:
            draw_obj(o)
        o += 1
    downsample()''',
'''@unsafe
def tri_shadow(ax: f64, ay: f64, az: f64, bx: f64, by: f64, bz: f64, cx: f64, cy: f64, cz: f64):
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
    zp: ptr[f64] = ptr[f64](zb)
    fp: ptr[u32] = ptr[u32](ss)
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
                idx = u64(y) * SW + u64(x)
                if z > 0.1 and z < zp[idx]:
                    zp[idx] = z
                    c0 = u64(fp[idx])
                    rr = (((c0 >> 16) & 255) * 52 + 16 * 48) / 100
                    gg = (((c0 >> 8) & 255) * 52 + 19 * 48) / 100
                    bb = ((c0 & 255) * 52 + 28 * 48) / 100
                    fp[idx] = u32((rr << 16) | (gg << 8) | bb)
            w0 = w0 + sx0
            w1 = w1 + sx1
            w2 = w2 + sx2
            x += 1
        r0 = r0 + sy0
        r1 = r1 + sy1
        r2 = r2 + sy2
        y += 1

@unsafe
def draw_shadows():
    if lit_ly < 0.1:
        return
    inv_ly: f64 = 1.0 / lit_ly
    o: u64 = 0
    while o < nnames:
        if obj_on[o] != 0:
            v: u64 = 0
            nv = onv[o]
            while v < nv:
                vx = gx(o, v)
                vy = gy(o, v)
                vz = gz(o, v)
                if vy > 0.0:
                    t = vy * inv_ly
                    vx = vx - lit_lx * t
                    vz = vz - lit_lz * t
                pvx[v] = proj_x(vx, 0.004, vz)
                pvy[v] = proj_y(vx, 0.004, vz)
                pvz[v] = proj_z(vx, 0.004, vz)
                v += 1
            f: u64 = 0
            nf = onf[o]
            while f < nf:
                i0 = gfv(o, f, 0)
                i1 = gfv(o, f, 1)
                i2 = gfv(o, f, 2)
                if pvz[i0] > 0.1 and pvz[i1] > 0.1 and pvz[i2] > 0.1:
                    tri_shadow(pvx[i0], pvy[i0], pvz[i0], pvx[i1], pvy[i1], pvz[i1], pvx[i2], pvy[i2], pvz[i2])
                if gfn(o, f) == 4:
                    i3 = gfv(o, f, 3)
                    if pvz[i0] > 0.1 and pvz[i2] > 0.1 and pvz[i3] > 0.1:
                        tri_shadow(pvx[i0], pvy[i0], pvz[i0], pvx[i2], pvy[i2], pvz[i2], pvx[i3], pvy[i3], pvz[i3])
                f += 1
        o += 1

@unsafe
def render():
    clear_ss()
    tris_drawn = 0
    setup_camera()
    draw_grid()
    if wire_mode == 0 and shadows_on != 0:
        draw_shadows()
    o: u64 = 0
    while o < nnames:
        if obj_on[o] != 0:
            draw_obj(o)
        o += 1
    downsample()''')

# 7. Export kiln.mtl alongside kiln.obj (with mtllib kiln.mtl + usemtl mat_<name>)
rep(P,
'''    # Chunked Wavefront OBJ export (no 32 KiB cap)
    exp_len = put_str(p, 0, "# Kiln OBJ export\\n")''',
'''    # Chunked Wavefront OBJ export (no 32 KiB cap, linked to kiln.mtl)
    exp_len = put_str(p, 0, "# Kiln OBJ export\\nmtllib kiln.mtl\\n")''')

rep(P,
'''            exp_len = put_str(p, exp_len, "o ")
            exp_len = put_str(p, exp_len, name_ptr(o))
            mem_set8(p + exp_len, 10)
            exp_len += 1''',
'''            exp_len = put_str(p, exp_len, "o ")
            exp_len = put_str(p, exp_len, name_ptr(o))
            mem_set8(p + exp_len, 10)
            exp_len += 1
            exp_len = put_str(p, exp_len, "usemtl mat_")
            exp_len = put_str(p, exp_len, name_ptr(o))
            mem_set8(p + exp_len, 10)
            exp_len += 1''')

rep(P,
'''    exp_len = put_str(p, exp_len, "endsolid kiln\\n")
    exp_flush()
    set_status("Exported kiln.obj and kiln.stl", 0)
    out("kiln: exported obj ")
    out_u64(obj_bytes)
    out(" stl ")
    out_u64(exp_tot)
    out(" bytes\\n")
    flush()''',
'''    exp_len = put_str(p, exp_len, "endsolid kiln\\n")
    exp_flush()
    stl_bytes = exp_tot
    # Chunked Wavefront MTL export (kind=4 -> kiln.mtl)
    exp_len = put_str(p, 0, "# Kiln MTL export\\n")
    exp_tot = 0
    exp_kind = 4
    exp_app = 0
    exp_err = 0
    o = 0
    while o < nnames and exp_err == 0:
        if obj_on[o] != 0:
            if exp_len + 256 >= JCAP:
                exp_flush()
            col = ocol[o]
            cr: f64 = f64((col >> 16) & 255) / 255.0
            cg: f64 = f64((col >> 8) & 255) / 255.0
            cb: f64 = f64(col & 255) / 255.0
            exp_len = put_str(p, exp_len, "newmtl mat_")
            exp_len = put_str(p, exp_len, name_ptr(o))
            exp_len = put_str(p, exp_len, "\\nKa 0.1500 0.1500 0.1500\\nKd ")
            exp_len = put_num4(p, exp_len, cr)
            mem_set8(p + exp_len, 32)
            exp_len += 1
            exp_len = put_num4(p, exp_len, cg)
            mem_set8(p + exp_len, 32)
            exp_len += 1
            exp_len = put_num4(p, exp_len, cb)
            if omat[o] == 1:
                exp_len = put_str(p, exp_len, "\\nKs 0.7000 0.7000 0.7000\\nNs 96.0000\\nd 1.0000\\nillum 2\\n")
            elif omat[o] == 2:
                exp_len = put_str(p, exp_len, "\\nKs ")
                exp_len = put_num4(p, exp_len, cr)
                mem_set8(p + exp_len, 32)
                exp_len += 1
                exp_len = put_num4(p, exp_len, cg)
                mem_set8(p + exp_len, 32)
                exp_len += 1
                exp_len = put_num4(p, exp_len, cb)
                exp_len = put_str(p, exp_len, "\\nNs 48.0000\\nd 1.0000\\nillum 2\\n")
            else:
                exp_len = put_str(p, exp_len, "\\nKs 0.0500 0.0500 0.0500\\nNs 8.0000\\nd 1.0000\\nillum 2\\n")
        o += 1
    exp_flush()
    set_status("Exported kiln.obj, kiln.mtl, kiln.stl", 0)
    out("kiln: exported obj ")
    out_u64(obj_bytes)
    out(" stl ")
    out_u64(stl_bytes)
    out(" mtl ")
    out_u64(exp_tot)
    out(" bytes\\n")
    flush()''')

# 8. Single-entry move_verts (1 undo!) for partial multi-select moves + merge_verts helper + add_prim for sphere (28) & torus (29)
rep(P,
'''        if mcnt > 1:
            vi = 0
            while vi < onv[sel]:
                if vmask[vi] != 0:
                    n = put_str(p, 0, "move_vert name=")
                    n = put_str(p, n, name_ptr(sel))
                    n = put_str(p, n, " v=")
                    n = put_dec(p, n, vi)
                    n = put_str(p, n, " dx=")
                    n = put_num(p, n, dx)
                    n = put_str(p, n, " dy=")
                    n = put_num(p, n, dy)
                    n = put_str(p, n, " dz=")
                    n = put_num(p, n, dz)
                    mem_set8(p + n, 10)
                    append_line(p, n + 1)
                vi += 1
            replay(head)
            set_status("Moved selected vertices", 0)
            return''',
'''        if mcnt > 1:
            n = put_str(p, 0, "move_verts name=")
            n = put_str(p, n, name_ptr(sel))
            n = put_str(p, n, " vs=")
            first_v: u64 = 1
            vi = 0
            while vi < onv[sel]:
                if vmask[vi] != 0:
                    if first_v == 0:
                        mem_set8(p + n, 44)
                        n += 1
                    n = put_dec(p, n, vi)
                    first_v = 0
                vi += 1
            n = put_str(p, n, " dx=")
            n = put_num(p, n, dx)
            n = put_str(p, n, " dy=")
            n = put_num(p, n, dy)
            n = put_str(p, n, " dz=")
            n = put_num(p, n, dz)
            mem_set8(p + n, 10)
            if append_line(p, n + 1) != 0:
                replay(head)
                set_status("Moved selected vertices (1 undo)", 0)
            return''')

rep(P,
'''        if mcnt > 1:
            vi = 0
            while vi < onv[sel]:
                if vmask[vi] != 0:
                    n = put_str(p, 0, "move_vert name=")
                    n = put_str(p, n, name_ptr(sel))
                    n = put_str(p, n, " v=")
                    n = put_dec(p, n, vi)
                    n = put_str(p, n, " dx=")
                    n = put_num(p, n, dx)
                    n = put_str(p, n, " dy=")
                    n = put_num(p, n, dy)
                    n = put_str(p, n, " dz=")
                    n = put_num(p, n, dz)
                    mem_set8(p + n, 10)
                    append_line(p, n + 1)
                vi += 1
            replay(head)
            set_status("Moved selected faces", 0)
            return''',
'''        if mcnt > 1:
            n = put_str(p, 0, "move_verts name=")
            n = put_str(p, n, name_ptr(sel))
            n = put_str(p, n, " vs=")
            first_f: u64 = 1
            vi = 0
            while vi < onv[sel]:
                if vmask[vi] != 0:
                    if first_f == 0:
                        mem_set8(p + n, 44)
                        n += 1
                    n = put_dec(p, n, vi)
                    first_f = 0
                vi += 1
            n = put_str(p, n, " dx=")
            n = put_num(p, n, dx)
            n = put_str(p, n, " dy=")
            n = put_num(p, n, dy)
            n = put_str(p, n, " dz=")
            n = put_num(p, n, dz)
            mem_set8(p + n, 10)
            if append_line(p, n + 1) != 0:
                replay(head)
                set_status("Moved selected faces (1 undo)", 0)
            return''')

rep(P,
'''        if mcnt > 1:
            vi = 0
            while vi < onv[sel]:
                if vmask[vi] != 0:
                    n = put_str(p, 0, "move_vert name=")
                    n = put_str(p, n, name_ptr(sel))
                    n = put_str(p, n, " v=")
                    n = put_dec(p, n, vi)
                    n = put_str(p, n, " dx=")
                    n = put_num(p, n, dx)
                    n = put_str(p, n, " dy=")
                    n = put_num(p, n, dy)
                    n = put_str(p, n, " dz=")
                    n = put_num(p, n, dz)
                    mem_set8(p + n, 10)
                    append_line(p, n + 1)
                vi += 1
            replay(head)
            set_status("Moved selected edges", 0)
            return''',
'''        if mcnt > 1:
            n = put_str(p, 0, "move_verts name=")
            n = put_str(p, n, name_ptr(sel))
            n = put_str(p, n, " vs=")
            first_e: u64 = 1
            vi = 0
            while vi < onv[sel]:
                if vmask[vi] != 0:
                    if first_e == 0:
                        mem_set8(p + n, 44)
                        n += 1
                    n = put_dec(p, n, vi)
                    first_e = 0
                vi += 1
            n = put_str(p, n, " dx=")
            n = put_num(p, n, dx)
            n = put_str(p, n, " dy=")
            n = put_num(p, n, dy)
            n = put_str(p, n, " dz=")
            n = put_num(p, n, dz)
            mem_set8(p + n, 10)
            if append_line(p, n + 1) != 0:
                replay(head)
                set_status("Moved selected edges (1 undo)", 0)
            return''')

rep(P,
'''@unsafe
def cycle_color():''',
'''@unsafe
def edit_merge_verts():
    if ensure_sel() == 0:
        return
    vmask: u8[256]
    vi: u64 = 0
    while vi < 256:
        vmask[vi] = 0
        vi += 1
    if edit_sub == 0:
        vi = 0
        while vi < onv[sel]:
            if vsel[vi] != 0 or vi == sel_v:
                vmask[vi] = 1
            vi += 1
    elif edit_sub == 2:
        build_edges(sel)
        ei: u64 = 0
        while ei < ed_n:
            if esel[ei] != 0 or ei == sel_e:
                vmask[ed_a[ei]] = 1
                vmask[ed_b[ei]] = 1
            ei += 1
    else:
        fi: u64 = 0
        while fi < onf[sel]:
            if fsel[fi] != 0 or fi == sel_f:
                fk: u64 = 0
                while fk < gfn(sel, fi):
                    vmask[gfv(sel, fi, fk)] = 1
                    fk += 1
            fi += 1
    cnt: u64 = 0
    vi = 0
    while vi < onv[sel]:
        if vmask[vi] != 0:
            cnt += 1
        vi += 1
    if cnt < 2:
        set_status("Select 2+ vertices to merge", 1)
        return
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "merge_verts name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " vs=")
    first_v: u64 = 1
    vi = 0
    while vi < onv[sel]:
        if vmask[vi] != 0:
            if first_v == 0:
                mem_set8(p + n, 44)
                n += 1
            n = put_dec(p, n, vi)
            first_v = 0
        vi += 1
    mem_set8(p + n, 10)
    if append_line(p, n + 1) != 0:
        replay(head)
        clear_multi()
        set_status("Merged selected vertices", 0)

@unsafe
def cycle_color():''')

rep(P,
'''        if kind == 1:
            n = put_str(p, n, "add_box name=box")
        elif kind == 8:
            n = put_str(p, n, "add_pyramid name=pyr")
        else:
            n = put_str(p, n, "add_cylinder name=cyl")''',
'''        if kind == 1:
            n = put_str(p, n, "add_box name=box")
        elif kind == 8:
            n = put_str(p, n, "add_pyramid name=pyr")
        elif kind == 28:
            n = put_str(p, n, "add_sphere name=sph")
        elif kind == 29:
            n = put_str(p, n, "add_torus name=tor")
        else:
            n = put_str(p, n, "add_cylinder name=cyl")''')

rep(P,
'''    if kind == 1:
        n = put_str(p, n, " sx=1 sy=1 sz=1 x=")
    elif kind == 8:
        n = put_str(p, n, " sx=1.2 sy=1.4 sz=1.2 x=")
    else:
        n = put_str(p, n, " sx=1 sy=1.4 sz=1 x=")''',
'''    if kind == 1:
        n = put_str(p, n, " sx=1 sy=1 sz=1 x=")
    elif kind == 8:
        n = put_str(p, n, " sx=1.2 sy=1.4 sz=1.2 x=")
    elif kind == 28:
        n = put_str(p, n, " sx=1.3 sy=1.3 sz=1.3 x=")
    elif kind == 29:
        n = put_str(p, n, " sx=1.5 sy=1.5 sz=1.5 x=")
    else:
        n = put_str(p, n, " sx=1 sy=1.4 sz=1 x=")''')

# 9. Top-bar ORTHO badge + Box-select marquee drawing + updated Help overlay
rep(P,
'''    if wire_mode != 0:
        rect(302, 7, 50, 18, 0x26384A)
        draw_text(312, 13, "WIRE", 0x88D8FF)''',
'''    if wire_mode != 0:
        rect(302, 7, 50, 18, 0x26384A)
        draw_text(312, 13, "WIRE", 0x88D8FF)
    if ortho_mode != 0:
        rect(436, 7, 56, 18, 0x263D36)
        draw_text(444, 13, "ORTHO", 0x66EEBB)''')

rep(P,
'''    if help_on != 0:
        hx: u64 = 246''',
'''    if box_sel_on != 0:
        bx0 = box_x0
        bx1 = box_x1
        by0 = box_y0
        by1 = box_y1
        if bx0 > bx1:
            t = bx0
            bx0 = bx1
            bx1 = t
        if by0 > by1:
            t = by0
            by0 = by1
            by1 = t
        if bx0 < i64(PANEL):
            bx0 = i64(PANEL)
        if by0 < i64(TOPBAR):
            by0 = i64(TOPBAR)
        if bx1 >= i64(KW):
            bx1 = i64(KW) - 1
        if by1 >= i64(KH - STATUS_H):
            by1 = i64(KH - STATUS_H) - 1
        if bx1 > bx0 and by1 > by0:
            rect(u64(bx0), u64(by0), u64(bx1 - bx0), 1, 0x88D8FF)
            rect(u64(bx0), u64(by1), u64(bx1 - bx0), 1, 0x88D8FF)
            rect(u64(bx0), u64(by0), 1, u64(by1 - by0), 0x88D8FF)
            rect(u64(bx1), u64(by0), 1, u64(by1 - by0), 0x88D8FF)
    if help_on != 0:
        hx: u64 = 246''')

rep(P,
'''        draw_text(hx + 16, hy + 70, "1/2/3/0: Front/Side/Top/Persp   ./H: Frame   W: Wire", C_TEXT)
        draw_text(hx + 16, hy + 96, "OBJECT MODE", C_ACCENT)
        draw_text(hx + 16, hy + 112, "B/P/C: Box/Pyramid/Cyl   Shift+D: Duplicate   X: Delete", C_TEXT)''',
'''        draw_text(hx + 16, hy + 70, "1/2/3/0: Views  5: Ortho  ./H: Frame  W: Wire  [/]: Light", C_TEXT)
        draw_text(hx + 16, hy + 96, "OBJECT MODE", C_ACCENT)
        draw_text(hx + 16, hy + 112, "B/P/C/8/9: Box/Pyr/Cyl/Sphere/Torus  Shift+D: Dup  X: Del", C_TEXT)''')

rep(P,
'''        draw_text(hx + 16, hy + 234, "X/Y/Z: Axis lock   Del/Bksp: Del face   Arrows: Move", C_TEXT)''',
'''        draw_text(hx + 16, hy + 234, "Drag: BoxSel  M: MergeVerts  X/Y/Z: Axis  Del: DelFace", C_TEXT)''')

# 10. Keybindings: 5 (Ortho), 8 (Sphere), 9 (Torus), [ / ] (Studio light in Object mode), M (Merge verts in Edit mode)
rep(P,
'''    elif e == 0 and code == 0x1A and edit_mode != 0:
        edit_scale_face(0.85)
    elif e == 0 and code == 0x1B and edit_mode != 0:
        edit_scale_face(1.15)''',
'''    elif e == 0 and code == 0x1A:
        if edit_mode != 0:
            edit_scale_face(0.85)
        else:
            lit_yaw = lit_yaw - 20.0
            set_status("Rotated studio light", 0)
    elif e == 0 and code == 0x1B:
        if edit_mode != 0:
            edit_scale_face(1.15)
        else:
            lit_yaw = lit_yaw + 20.0
            set_status("Rotated studio light", 0)
    elif e == 0 and code == 0x06:
        ortho_mode = 1 - ortho_mode
        if ortho_mode != 0:
            set_status("Orthographic view", 0)
        else:
            set_status("Perspective view", 0)
    elif e == 0 and code == 0x09:
        add_prim(28)
    elif e == 0 and code == 0x0A:
        add_prim(29)''')

rep(P,
'''    elif e == 0 and code == 0x32:
        action(5)''',
'''    elif e == 0 and code == 0x32:
        if edit_mode != 0:
            edit_merge_verts()
        else:
            action(5)''')

# 11. Box Select (marquee drag) in Edit mode on Left-drag
rep(P,
'''    elif left == 0 and btn_prev != 0:
        if drag != 0 and drag_moved == 0:
            pick(mx, my)
            show()
            log_state("click")
        elif drag != 0 and drag_moved == 1:
            show()
            log_state("orbit")
        elif drag != 0 and drag_moved == 2:
            show()
            log_state("pan")
        drag = 0''',
'''    elif left == 0 and btn_prev != 0:
        if box_sel_on != 0:
            box_sel_on = 0
            bx0 = box_x0
            bx1 = box_x1
            by0 = box_y0
            by1 = box_y1
            if bx0 > bx1:
                t = bx0
                bx0 = bx1
                bx1 = t
            if by0 > by1:
                t = by0
                by0 = by1
                by1 = t
            if sel != 999 and sel < nnames and obj_on[sel] != 0:
                if shift == 0:
                    clear_multi()
                hit: u64 = 0
                if edit_sub == 0:
                    v: u64 = 0
                    while v < onv[sel]:
                        sx = i64(proj_x(gx(sel, v), gy(sel, v), gz(sel, v)))
                        sy = i64(proj_y(gx(sel, v), gy(sel, v), gz(sel, v)))
                        if sx >= bx0 and sx <= bx1 and sy >= by0 and sy <= by1:
                            vsel[v] = 1
                            sel_v = v
                            hit += 1
                        v += 1
                elif edit_sub == 2:
                    build_edges(sel)
                    ei: u64 = 0
                    while ei < ed_n:
                        ea = ed_a[ei]
                        eb = ed_b[ei]
                        sx = i64(proj_x((gx(sel, ea) + gx(sel, eb)) * 0.5, (gy(sel, ea) + gy(sel, eb)) * 0.5, (gz(sel, ea) + gz(sel, eb)) * 0.5))
                        sy = i64(proj_y((gx(sel, ea) + gx(sel, eb)) * 0.5, (gy(sel, ea) + gy(sel, eb)) * 0.5, (gz(sel, ea) + gz(sel, eb)) * 0.5))
                        if sx >= bx0 and sx <= bx1 and sy >= by0 and sy <= by1:
                            esel[ei] = 1
                            sel_e = ei
                            hit += 1
                        ei += 1
                else:
                    f: u64 = 0
                    while f < onf[sel]:
                        sx = i64(proj_x(face_center(sel, f, 0), face_center(sel, f, 1), face_center(sel, f, 2)))
                        sy = i64(proj_y(face_center(sel, f, 0), face_center(sel, f, 1), face_center(sel, f, 2)))
                        if sx >= bx0 and sx <= bx1 and sy >= by0 and sy <= by1:
                            fsel[f] = 1
                            sel_f = f
                            hit += 1
                        f += 1
                p = u64(addr(status[0]))
                n = put_str(p, 0, "Box selected ")
                n = put_dec(p, n, hit)
                mem_set8(p + n, 0)
                status_warn = 0
            show()
            log_state("boxsel")
        elif drag != 0 and drag_moved == 0:
            pick(mx, my)
            show()
            log_state("click")
        elif drag != 0 and drag_moved == 1:
            show()
            log_state("orbit")
        elif drag != 0 and drag_moved == 2:
            show()
            log_state("pan")
        drag = 0''')

rep(P,
'''    if moved + mv2 > 1 or drag_moved != 0:
        if shift != 0 or drag == 3:''',
'''    if moved + mv2 > 1 or drag_moved != 0:
        if drag == 1 and edit_mode != 0 and shift == 0:
            if box_sel_on == 0:
                box_sel_on = 1
                box_x0 = down_x
                box_y0 = down_y
                box_x1 = down_x
                box_y1 = down_y
            box_x1 = box_x1 + dx
            box_y1 = box_y1 + dy
            drag_moved = 3
            show()
            return
        if shift != 0 or drag == 3:''')

# 12. Default shadows_on = 1 in main()
rep(P,
'''    head = nops
    set_status("Ready. Tab selects, B adds a box, S saves", 0)''',
'''    shadows_on = 1
    head = nops
    set_status("Ready. Tab selects, B adds a box, S saves", 0)''')

print('stage 9 kiln.cud patch applied ok')
