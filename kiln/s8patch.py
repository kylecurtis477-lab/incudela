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

# 1. Journal op kinds 20..25
rep(P,
'''            elif tok_is("smooth") != 0:
                kind = 19''',
'''            elif tok_is("smooth") != 0:
                kind = 19
            elif tok_is("move_edge") != 0:
                kind = 20
            elif tok_is("bevel") != 0:
                kind = 21
            elif tok_is("bevel_edge") != 0:
                kind = 22
            elif tok_is("loop_cut") != 0:
                kind = 23
            elif tok_is("mat") != 0:
                kind = 24
            elif tok_is("dup") != 0:
                kind = 25''')

rep(P,
'''                elif kl == 2 and k0 == 111 and k1 == 110:
                    kid = 24''',
'''                elif kl == 2 and k0 == 111 and k1 == 110:
                    kid = 24
                elif kl == 1 and k0 == 97:
                    kid = 25
                elif kl == 1 and k0 == 98:
                    kid = 26
                elif kl == 1 and k0 == 109:
                    kid = 27
                elif kl == 3 and k0 == 115 and k1 == 114:
                    kid = 28''')

rep(P,
'''                if kid == 1:
                    if ve - vs == 0 or ve - vs > 31:
                        fail(line, "bad name")
                        break
                    m: u64 = 0
                    while m < ve - vs:
                        if is_namech(jt(vs + m)) == 0:
                            fail(line, "bad name")
                        tok[m] = u8(jt(vs + m))
                        m += 1
                    tok[m] = 0
                    got_name = 1
                else:
                    if parse_num(vs, ve) == 0:
                        fail(line, "bad number")
                        break
                    if kid == 2 or kid == 5 or kid == 8 or kid == 12 or kid == 15 or kid == 19 or kid == 24:
                        a = num_val
                    elif kid == 3 or kid == 6 or kid == 9 or kid == 13:
                        b = num_val
                    elif kid == 4 or kid == 7 or kid == 10 or kid == 14 or kid == 22 or kid == 23:
                        c = num_val
                    elif kid == 11 or kid == 20 or kid == 21:
                        d = num_val
                    elif kid == 16:
                        px_ = num_val
                    elif kid == 17:
                        py_ = num_val
                    elif kid == 18:
                        pz_ = num_val
                    seen = seen | (1 << kid)
            is_add: u64 = 0
            if kind == 1 or kind == 8 or kind == 9:
                is_add = 1
            if err_line == 0 and kind != 0 and nops < MAXOPS:
                if is_add != 0 or (kind >= 2 and kind <= 4) or kind == 7 or (kind >= 10 and kind <= 19):''',
'''                if kid == 1:
                    if ve - vs == 0 or ve - vs > 31:
                        fail(line, "bad name")
                        break
                    m: u64 = 0
                    while m < ve - vs:
                        if is_namech(jt(vs + m)) == 0:
                            fail(line, "bad name")
                        tok[m] = u8(jt(vs + m))
                        m += 1
                    tok[m] = 0
                    got_name = 1
                elif kid == 28:
                    if ve - vs == 0 or ve - vs > 31:
                        fail(line, "bad src name")
                        break
                    stmp: u8[32]
                    sm_i: u64 = 0
                    while sm_i < ve - vs:
                        stmp[sm_i] = u8(jt(vs + sm_i))
                        sm_i += 1
                    stmp[sm_i] = 0
                    so = find_name(u64(addr(stmp[0])))
                    if so == 999:
                        fail(line, "no such source object")
                        break
                    d = f64(so)
                    seen = seen | (1 << kid)
                else:
                    if parse_num(vs, ve) == 0:
                        fail(line, "bad number")
                        break
                    if kid == 2 or kid == 5 or kid == 8 or kid == 12 or kid == 15 or kid == 19 or kid == 24 or kid == 27:
                        a = num_val
                    elif kid == 3 or kid == 6 or kid == 9 or kid == 13:
                        b = num_val
                    elif kid == 4 or kid == 7 or kid == 10 or kid == 14 or kid == 22 or kid == 23:
                        c = num_val
                    elif kid == 11 or kid == 20 or kid == 21:
                        d = num_val
                    elif kid == 16 or kid == 25:
                        px_ = num_val
                    elif kid == 17 or kid == 26:
                        py_ = num_val
                    elif kid == 18:
                        pz_ = num_val
                    seen = seen | (1 << kid)
            is_add: u64 = 0
            if kind == 1 or kind == 8 or kind == 9 or kind == 25:
                is_add = 1
            if err_line == 0 and kind != 0 and nops < MAXOPS:
                if is_add != 0 or (kind >= 2 and kind <= 4) or kind == 7 or (kind >= 10 and kind <= 25):''')

# Check that dup skips the positive-size check for add ops
rep(P,
'''                                pexist[obj] = 1
                            if a <= 0.0 or b <= 0.0 or c <= 0.0:
                                fail(line, "size must be positive")''',
'''                                pexist[obj] = 1
                            if kind != 25 and (a <= 0.0 or b <= 0.0 or c <= 0.0):
                                fail(line, "size must be positive")''')

# 2. Model: omat[64] + edge list + multi-select masks + cur_slot + help_on
rep(P,
'''osmooth: u8[64]       # per-object smooth Gouraud shading toggle''',
'''osmooth: u8[64]       # per-object smooth Gouraud shading toggle
omat: u8[64]          # per-object material: 0=matte, 1=glossy, 2=metal
ed_a: u64[512]
ed_b: u64[512]
ed_n: u64
vsel: u8[256]
fsel: u8[256]
esel: u8[512]
sel_e: u64
cur_slot: u64
help_on: u64''')

# 3. Geometry ops: build_edges, do_bevel_face_op, do_bevel_edge_op, do_loop_cut_op, do_dup_op
rep(P,
'''def do_del_face_op(o: u64, f: u64):''',
'''def build_edges(o: u64):
    ed_n = 0
    f: u64 = 0
    nf = onf[o]
    while f < nf:
        fn = gfn(o, f)
        k: u64 = 0
        while k < fn:
            u = gfv(o, f, k)
            v = gfv(o, f, (k + 1) % fn)
            if u > v:
                t = u
                u = v
                v = t
            dup_e: u64 = 0
            j: u64 = 0
            while j < ed_n:
                if ed_a[j] == u and ed_b[j] == v:
                    dup_e = 1
                    break
                j += 1
            if dup_e == 0 and ed_n < 512:
                ed_a[ed_n] = u
                ed_b[ed_n] = v
                ed_n += 1
            k += 1
        f += 1

def do_bevel_face_op(o: u64, f: u64, amt: f64):
# face bevel: inset toward face centroid by amt and lift cap along outward normal by amt*0.45
    if f >= onf[o]:
        return
    fn = gfn(o, f)
    if fn < 3 or onv[o] + fn > MAXV or onf[o] + fn > MAXF:
        return
    i0 = gfv(o, f, 0)
    i1 = gfv(o, f, 1)
    i2 = gfv(o, f, 2)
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
    if nl <= 0.0:
        return
    nx = nx / nl
    ny = ny / nl
    nz = nz / nl
    cx = face_center(o, f, 0)
    cy = face_center(o, f, 1)
    cz = face_center(o, f, 2)
    lift: f64 = amt * 0.45
    oldv: u64[4]
    newv: u64[4]
    k: u64 = 0
    while k < fn:
        ov0 = gfv(o, f, k)
        oldv[k] = ov0
        nv = onv[o]
        onv[o] = nv + 1
        setv(o, nv, gx(o, ov0) + (cx - gx(o, ov0)) * amt + nx * lift, gy(o, ov0) + (cy - gy(o, ov0)) * amt + ny * lift, gz(o, ov0) + (cz - gz(o, ov0)) * amt + nz * lift)
        newv[k] = nv
        k += 1
    if fn == 3:
        set_f3(o, f, newv[0], newv[1], newv[2], 0)
    else:
        set_f4(o, f, newv[0], newv[1], newv[2], newv[3], 0)
    k = 0
    while k < fn:
        k2 = (k + 1) % fn
        add_f4(o, oldv[k], oldv[k2], newv[k2], newv[k], 0)
        k += 1

def face_has_edge(o: u64, f: u64, a: u64, b: u64) -> u64:
    fn = gfn(o, f)
    k: u64 = 0
    while k < fn:
        u = gfv(o, f, k)
        v = gfv(o, f, (k + 1) % fn)
        if (u == a and v == b) or (u == b and v == a):
            return k + 1
        k += 1
    return 0

def do_bevel_edge_op(o: u64, a: u64, b: u64, amt: f64):
# bevel edge (a, b): split into chamfer strip between its two adjacent faces + end-cap tris for watertightness
    if a >= onv[o] or b >= onv[o] or onv[o] + 4 > MAXV or onf[o] + 3 > MAXF:
        return
    f0: u64 = 999
    f1: u64 = 999
    f: u64 = 0
    nf = onf[o]
    while f < nf:
        if face_has_edge(o, f, a, b) != 0:
            if f0 == 999:
                f0 = f
            elif f1 == 999:
                f1 = f
                break
        f += 1
    if f0 == 999 or f1 == 999:
        return
    c0x = face_center(o, f0, 0)
    c0y = face_center(o, f0, 1)
    c0z = face_center(o, f0, 2)
    c1x = face_center(o, f1, 0)
    c1y = face_center(o, f1, 1)
    c1z = face_center(o, f1, 2)
    a0 = onv[o]
    b0 = a0 + 1
    a1 = a0 + 2
    b1 = a0 + 3
    onv[o] = a0 + 4
    setv(o, a0, gx(o, a) + (c0x - gx(o, a)) * amt, gy(o, a) + (c0y - gy(o, a)) * amt, gz(o, a) + (c0z - gz(o, a)) * amt)
    setv(o, b0, gx(o, b) + (c0x - gx(o, b)) * amt, gy(o, b) + (c0y - gy(o, b)) * amt, gz(o, b) + (c0z - gz(o, b)) * amt)
    setv(o, a1, gx(o, a) + (c1x - gx(o, a)) * amt, gy(o, a) + (c1y - gy(o, a)) * amt, gz(o, a) + (c1z - gz(o, a)) * amt)
    setv(o, b1, gx(o, b) + (c1x - gx(o, b)) * amt, gy(o, b) + (c1y - gy(o, b)) * amt, gz(o, b) + (c1z - gz(o, b)) * amt)
    # replace (a, b) in f0 with (a0, b0) and in f1 with (a1, b1)
    k: u64 = 0
    fn0 = gfn(o, f0)
    dir0: u64 = 0
    while k < fn0:
        vi = gfv(o, f0, k)
        if vi == a:
            ofv[o * OF_STRIDE + f0 * 4 + k] = a0
            if gfv(o, f0, (k + 1) % fn0) == b:
                dir0 = 1
        elif vi == b:
            ofv[o * OF_STRIDE + f0 * 4 + k] = b0
        k += 1
    k = 0
    fn1 = gfn(o, f1)
    while k < fn1:
        vi = gfv(o, f1, k)
        if vi == a:
            ofv[o * OF_STRIDE + f1 * 4 + k] = a1
        elif vi == b:
            ofv[o * OF_STRIDE + f1 * 4 + k] = b1
        k += 1
    # add bevel chamfer quad with outward winding matching f0
    if dir0 != 0:
        add_f4(o, a0, a1, b1, b0, 0)
    else:
        add_f4(o, b0, b1, a1, a0, 0)
    # close end-caps on other faces touching a or b
    f = 0
    while f < nf:
        if f != f0 and f != f1:
            fn = gfn(o, f)
            k = 0
            while k < fn:
                vi = gfv(o, f, k)
                if vi == a:
                    ofv[o * OF_STRIDE + f * 4 + k] = a0
                    nxt = gfv(o, f, (k + 1) % fn)
                    add_f3(o, a0, nxt, a1, 0)
                elif vi == b:
                    ofv[o * OF_STRIDE + f * 4 + k] = b0
                    nxt = gfv(o, f, (k + 1) % fn)
                    add_f3(o, b0, nxt, b1, 0)
                k += 1
        f += 1

def do_loop_cut_op(o: u64, sa: u64, sb: u64):
# quad ring split (Blender Ctrl+R loop cut): walk opposite edges across quads and split each quad in two
    if sa >= onv[o] or sb >= onv[o]:
        return
    rf: u64[128]
    ru: u64[128]
    rv: u64[128]
    ru2: u64[128]
    rv2: u64[128]
    fvis: u8[256]
    i: u64 = 0
    while i < 256:
        fvis[i] = 0
        i += 1
    rn: u64 = 0
    # walk in up to 2 directions from seed edge (sa, sb)
    pass_i: u64 = 0
    while pass_i < 2:
        cu = sa
        cv = sb
        step: u64 = 0
        while step < 64 and rn < 128:
            found: u64 = 999
            fk: u64 = 0
            f: u64 = 0
            nf = onf[o]
            while f < nf:
                if fvis[f] == 0 and gfn(o, f) == 4:
                    hk = face_has_edge(o, f, cu, cv)
                    if hk != 0:
                        found = f
                        fk = hk - 1
                        break
                f += 1
            if found == 999:
                break
            fvis[found] = 1
            v0 = gfv(o, found, fk)
            v1 = gfv(o, found, (fk + 1) % 4)
            v2 = gfv(o, found, (fk + 2) % 4)
            v3 = gfv(o, found, (fk + 3) % 4)
            rf[rn] = found
            ru[rn] = v0
            rv[rn] = v1
            rv2[rn] = v2
            ru2[rn] = v3
            rn += 1
            cu = v3
            cv = v2
            step += 1
        pass_i += 1
    if rn == 0 or onf[o] + rn > MAXF or onv[o] + rn * 2 > MAXV:
        return
    i = 0
    while i < rn:
        f = rf[i]
        v0 = ru[i]
        v1 = rv[i]
        v2 = rv2[i]
        v3 = ru2[i]
        m1 = get_or_add_vert(o, (gx(o, v0) + gx(o, v1)) * 0.5, (gy(o, v0) + gy(o, v1)) * 0.5, (gz(o, v0) + gz(o, v1)) * 0.5)
        m2 = get_or_add_vert(o, (gx(o, v3) + gx(o, v2)) * 0.5, (gy(o, v3) + gy(o, v2)) * 0.5, (gz(o, v3) + gz(o, v2)) * 0.5)
        sm = u64(of_sm[o * MAXF + f])
        set_f4(o, f, v0, m1, m2, v3, sm)
        add_f4(o, m1, v1, v2, m2, sm)
        i += 1

def do_dup_op(dst: u64, src: u64):
# deep-copy all mesh vertices, faces, smooth flags, color and material from src to dst, offset +1.4 in X
    if src >= MAXOBJ or dst >= MAXOBJ or obj_on[src] == 0:
        return
    otype[dst] = otype[src]
    onv[dst] = onv[src]
    onf[dst] = onf[src]
    ocol_idx[dst] = ocol_idx[src]
    ocol[dst] = ocol[src]
    osmooth[dst] = osmooth[src]
    omat[dst] = omat[src]
    v: u64 = 0
    while v < onv[src]:
        setv(dst, v, gx(src, v) + 1.4, gy(src, v), gz(src, v))
        v += 1
    f: u64 = 0
    while f < onf[src]:
        fn = gfn(src, f)
        sm = u64(of_sm[src * MAXF + f])
        if fn == 3:
            set_f3(dst, f, gfv(src, f, 0), gfv(src, f, 1), gfv(src, f, 2), sm)
        else:
            set_f4(dst, f, gfv(src, f, 0), gfv(src, f, 1), gfv(src, f, 2), gfv(src, f, 3), sm)
        f += 1
    obj_on[dst] = 1
    nobj += 1

def do_del_face_op(o: u64, f: u64):''')

# 4. Replay: reset omat + handle kinds 20..25
rep(P,
'''                ocol_idx[o] = o % 8
                ocol[o] = box_col(ocol_idx[o])
                osmooth[o] = 0
                obj_on[o] = 1''',
'''                ocol_idx[o] = o % 8
                ocol[o] = box_col(ocol_idx[o])
                osmooth[o] = 0
                omat[o] = 0
                obj_on[o] = 1''')

rep(P,
'''            elif k == 19 and obj_on[o] != 0:
                if op_a[i] > 0.5:
                    osmooth[o] = 1
                else:
                    osmooth[o] = 0
                live_ops += 1''',
'''            elif k == 19 and obj_on[o] != 0:
                if op_a[i] > 0.5:
                    osmooth[o] = 1
                else:
                    osmooth[o] = 0
                live_ops += 1
            elif k == 20 and obj_on[o] != 0:
                ea = u64(op_x[i])
                eb = u64(op_y[i])
                if ea < onv[o]:
                    setv(o, ea, gx(o, ea) + op_a[i], gy(o, ea) + op_b[i], gz(o, ea) + op_c[i])
                if eb < onv[o] and eb != ea:
                    setv(o, eb, gx(o, eb) + op_a[i], gy(o, eb) + op_b[i], gz(o, eb) + op_c[i])
                live_ops += 1
            elif k == 21 and obj_on[o] != 0:
                do_bevel_face_op(o, u64(op_d[i]), op_c[i])
                live_ops += 1
            elif k == 22 and obj_on[o] != 0:
                do_bevel_edge_op(o, u64(op_x[i]), u64(op_y[i]), op_c[i])
                live_ops += 1
            elif k == 23 and obj_on[o] != 0:
                do_loop_cut_op(o, u64(op_x[i]), u64(op_y[i]))
                live_ops += 1
            elif k == 24 and obj_on[o] != 0:
                omat[o] = u8(u64(op_a[i]) % 3)
                live_ops += 1
            elif k == 25:
                do_dup_op(o, u64(op_d[i]))
                live_ops += 1''')

# 5. Blinn-Phong + Warm Key + Cool Hemisphere Fill + Material Presets (Matte/Glossy/Metal)
rep(P,
'''vl: f64[256]
vnx: f64[256]
vny: f64[256]
vnz: f64[256]''',
'''vl: f64[256]
vcr: f64[256]
vcg: f64[256]
vcb: f64[256]
vnx: f64[256]
vny: f64[256]
vnz: f64[256]
sh_r: f64
sh_g: f64
sh_b: f64

def eval_blinn(px: f64, py: f64, pz: f64, nx: f64, ny: f64, nz: f64, base: u64, mat: u64):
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
    dr: f64 = 0.16 + 0.72 * key * 1.06 + (0.14 * fill + 0.10 * hemi) * 0.82
    dg: f64 = 0.17 + 0.72 * key * 0.99 + (0.14 * fill + 0.10 * hemi) * 0.92
    db: f64 = 0.20 + 0.72 * key * 0.89 + (0.14 * fill + 0.10 * hemi) * 1.14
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
    if sh_r > 255.0:
        sh_r = 255.0
    if sh_g > 255.0:
        sh_g = 255.0
    if sh_b > 255.0:
        sh_b = 255.0

def face_shade(o: u64, i0: u64, i1: u64, i2: u64, base: u64) -> u64:
    ax = gx(o, i1) - gx(o, i0)
    ay = gy(o, i1) - gy(o, i0)
    az = gz(o, i1) - gz(o, i0)
    bx = gx(o, i2) - gx(o, i0)
    by = gy(o, i2) - gy(o, i0)
    bz = gz(o, i2) - gz(o, i0)
    nx: f64 = ay * bz - az * by
    ny: f64 = az * bx - ax * bz
    nz: f64 = ax * by - ay * bx
    nl: f64 = sqrt(nx * nx + ny * ny + nz * nz)
    if nl <= 0.0:
        return base
    nx = nx / nl
    ny = ny / nl
    nz = nz / nl
    fx = (gx(o, i0) + gx(o, i1) + gx(o, i2)) / 3.0
    fy = (gy(o, i0) + gy(o, i1) + gy(o, i2)) / 3.0
    fz = (gz(o, i0) + gz(o, i1) + gz(o, i2)) / 3.0
    ox = fx - centroid(o, 0)
    oy = fy - centroid(o, 1)
    oz = fz - centroid(o, 2)
    if nx * ox + ny * oy + nz * oz < 0.0:
        nx = 0.0 - nx
        ny = 0.0 - ny
        nz = 0.0 - nz
    eval_blinn(fx, fy, fz, nx, ny, nz, base, u64(omat[o]))
    return (u64(sh_r) << 16) | (u64(sh_g) << 8) | u64(sh_b)''')

rep(P,
'''@unsafe
def emit_smooth(i0: u64, i1: u64, i2: u64, base: u64):
    ar: f64 = (pvx[i1] - pvx[i0]) * (pvy[i2] - pvy[i0]) - (pvy[i1] - pvy[i0]) * (pvx[i2] - pvx[i0])
    if pvz[i0] <= 0.1 or pvz[i1] <= 0.1 or pvz[i2] <= 0.1:
        return
    if ar >= 0.0:
        return
    tri_gouraud(pvx[i0], pvy[i0], pvz[i0], vl[i0], pvx[i1], pvy[i1], pvz[i1], vl[i1], pvx[i2], pvy[i2], pvz[i2], vl[i2], base)
    tris_drawn += 1

@unsafe
def emit(o: u64, i0: u64, i1: u64, i2: u64, base: u64):
    ar: f64 = (pvx[i1] - pvx[i0]) * (pvy[i2] - pvy[i0]) - (pvy[i1] - pvy[i0]) * (pvx[i2] - pvx[i0])
    if pvz[i0] <= 0.1 or pvz[i1] <= 0.1 or pvz[i2] <= 0.1:
        return
    # cull back faces by screen winding; winding sign depends on projection, decided once by test: front faces have ar < 0
    if ar >= 0.0:
        return
    l = face_light(o, i0, i1, i2)
    tri_col = shade(base, l)
    tri(pvx[i0], pvy[i0], pvz[i0], pvx[i1], pvy[i1], pvz[i1], pvx[i2], pvy[i2], pvz[i2])
    tris_drawn += 1''',
'''@unsafe
def tri_gouraud_rgb(i0: u64, i1: u64, i2: u64):
# fast per-vertex RGB Blinn-Phong Gouraud triangle
    ax = pvx[i0]
    ay = pvy[i0]
    az = pvz[i0]
    bx = pvx[i1]
    by = pvy[i1]
    bz = pvz[i1]
    cx = pvx[i2]
    cy = pvy[i2]
    cz = pvz[i2]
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
    r0v = vcr[i0]
    g0v = vcg[i0]
    b0v = vcb[i0]
    r1v = vcr[i1]
    g1v = vcg[i1]
    b1v = vcb[i1]
    r2v = vcr[i2]
    g2v = vcg[i2]
    b2v = vcb[i2]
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
                    rr = (w0 * r0v + w1 * r1v + w2 * r2v) * ia
                    gg = (w0 * g0v + w1 * g1v + w2 * g2v) * ia
                    bl = (w0 * b0v + w1 * b1v + w2 * b2v) * ia
                    if rr > 255.0:
                        rr = 255.0
                    if gg > 255.0:
                        gg = 255.0
                    if bl > 255.0:
                        bl = 255.0
                    fp[idx] = u32((u64(rr) << 16) | (u64(gg) << 8) | u64(bl))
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
    tri_gouraud_rgb(i0, i1, i2)
    tris_drawn += 1

@unsafe
def emit(o: u64, i0: u64, i1: u64, i2: u64, base: u64):
    ar: f64 = (pvx[i1] - pvx[i0]) * (pvy[i2] - pvy[i0]) - (pvy[i1] - pvy[i0]) * (pvx[i2] - pvx[i0])
    if pvz[i0] <= 0.1 or pvz[i1] <= 0.1 or pvz[i2] <= 0.1:
        return
    # cull back faces by screen winding; winding sign depends on projection, decided once by test: front faces have ar < 0
    if ar >= 0.0:
        return
    tri_col = face_shade(o, i0, i1, i2, base)
    tri(pvx[i0], pvy[i0], pvz[i0], pvx[i1], pvy[i1], pvz[i1], pvx[i2], pvy[i2], pvz[i2])
    tris_drawn += 1''')

# Update compute_smooth_normals + cylinder smooth normals to populate vcr/vcg/vcb with Blinn-Phong
rep(P,
'''@unsafe
def compute_smooth_normals(o: u64):''',
'''@unsafe
def compute_smooth_normals(o: u64, base: u64):''')

rep(P,
'''    v = 0
    while v < nv:
        nl = sqrt(vnx[v] * vnx[v] + vny[v] * vny[v] + vnz[v] * vnz[v])
        if nl > 0.0:
            vl[v] = dir_light(vnx[v] / nl, vny[v] / nl, vnz[v] / nl)
        else:
            vl[v] = 0.5
        v += 1''',
'''    mat = u64(omat[o])
    v = 0
    while v < nv:
        nl = sqrt(vnx[v] * vnx[v] + vny[v] * vny[v] + vnz[v] * vnz[v])
        if nl > 0.0:
            eval_blinn(gx(o, v), gy(o, v), gz(o, v), vnx[v] / nl, vny[v] / nl, vnz[v] / nl, base, mat)
        else:
            eval_blinn(gx(o, v), gy(o, v), gz(o, v), 0.0, 1.0, 0.0, base, mat)
        vcr[v] = sh_r
        vcg[v] = sh_g
        vcb[v] = sh_b
        v += 1''')

rep(P,
'''        sm_obj = u64(osmooth[o])
        if sm_obj != 0:
            compute_smooth_normals(o)
        elif otype[o] == 3 and onv[o] >= CYL_N * 2 + 2:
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
                k += 1''',
'''        sm_obj = u64(osmooth[o])
        if sm_obj != 0:
            compute_smooth_normals(o, base)
        elif otype[o] == 3 and onv[o] >= CYL_N * 2 + 2:
            mat = u64(omat[o])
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
                    eval_blinn(gx(o, k), gy(o, k), gz(o, k), nx / nl, ny / nl, nz / nl, base, mat)
                else:
                    eval_blinn(gx(o, k), gy(o, k), gz(o, k), 0.0, 1.0, 0.0, base, mat)
                vcr[k] = sh_r
                vcg[k] = sh_g
                vcb[k] = sh_b
                nx = gx(o, CYL_N + k) - tx0
                ny = gy(o, CYL_N + k) - ty0
                nz = gz(o, CYL_N + k) - tz0
                nl = sqrt(nx * nx + ny * ny + nz * nz)
                if nl > 0.0:
                    eval_blinn(gx(o, CYL_N + k), gy(o, CYL_N + k), gz(o, CYL_N + k), nx / nl, ny / nl, nz / nl, base, mat)
                else:
                    eval_blinn(gx(o, CYL_N + k), gy(o, CYL_N + k), gz(o, CYL_N + k), 0.0, 1.0, 0.0, base, mat)
                vcr[CYL_N + k] = sh_r
                vcg[CYL_N + k] = sh_g
                vcb[CYL_N + k] = sh_b
                k += 1''')

# 6. Edit mode highlights: multi-select faces/verts + Edge select mode highlights
rep(P,
'''            if o == sel and edit_mode != 0 and edit_sub == 1 and f == sel_f:
                fcol = mix(base, 0xFFB830, 0.55)
                sm = 0''',
'''            if o == sel and edit_mode != 0 and edit_sub == 1 and (f == sel_f or fsel[f] != 0):
                fcol = mix(base, 0xFFB830, 0.55)
                sm = 0''')

rep(P,
'''            if edit_sub == 1 and sel_f < onf[o]:
                fn = gfn(o, sel_f)
                q = 0
                while q < fn:
                    edge(o, gfv(o, sel_f, q), gfv(o, sel_f, (q + 1) % fn), hl)
                    q += 1
                draw_gizmo(face_center(o, sel_f, 0), face_center(o, sel_f, 1), face_center(o, sel_f, 2))
            else:
                v = 0
                while v < onv[o]:
                    if pvz[v] > 0.1:
                        if v == sel_v:
                            draw_dot(i64(pvx[v]), i64(pvy[v]), 4, hl, 0x181B24)
                        else:
                            draw_dot(i64(pvx[v]), i64(pvy[v]), 2, 0x88D8FF, 0x181B24)
                    v += 1
                if sel_v < onv[o]:
                    draw_gizmo(gx(o, sel_v), gy(o, sel_v), gz(o, sel_v))''',
'''            if edit_sub == 1 and sel_f < onf[o]:
                f = 0
                while f < onf[o]:
                    if f == sel_f or fsel[f] != 0:
                        fn = gfn(o, f)
                        q = 0
                        while q < fn:
                            edge(o, gfv(o, f, q), gfv(o, f, (q + 1) % fn), hl)
                            q += 1
                    f += 1
                draw_gizmo(face_center(o, sel_f, 0), face_center(o, sel_f, 1), face_center(o, sel_f, 2))
            elif edit_sub == 2:
                build_edges(o)
                if sel_e >= ed_n and ed_n > 0:
                    sel_e = 0
                ei: u64 = 0
                while ei < ed_n:
                    if ei == sel_e or esel[ei] != 0:
                        ea = ed_a[ei]
                        eb = ed_b[ei]
                        edge(o, ea, eb, hl)
                        if pvz[ea] > 0.1:
                            draw_dot(i64(pvx[ea]), i64(pvy[ea]), 3, hl, 0x181B24)
                        if pvz[eb] > 0.1:
                            draw_dot(i64(pvx[eb]), i64(pvy[eb]), 3, hl, 0x181B24)
                    ei += 1
                if sel_e < ed_n:
                    ea = ed_a[sel_e]
                    eb = ed_b[sel_e]
                    draw_gizmo((gx(o, ea) + gx(o, eb)) * 0.5, (gy(o, ea) + gy(o, eb)) * 0.5, (gz(o, ea) + gz(o, eb)) * 0.5)
            else:
                v = 0
                while v < onv[o]:
                    if pvz[v] > 0.1:
                        if v == sel_v or vsel[v] != 0:
                            draw_dot(i64(pvx[v]), i64(pvy[v]), 4, hl, 0x181B24)
                        else:
                            draw_dot(i64(pvx[v]), i64(pvy[v]), 2, 0x88D8FF, 0x181B24)
                    v += 1
                if sel_v < onv[o]:
                    draw_gizmo(gx(o, sel_v), gy(o, sel_v), gz(o, sel_v))''')

# 7. Multi-slot save/load syscalls
rep(P,
'''def kiln_save(p: u64, n: u64) -> u64:
    return syscall3(436, win, p, n)

def kiln_load(p: u64, n: u64) -> u64:
    return syscall3(437, win, p, n)''',
'''def kiln_save(p: u64, n: u64) -> u64:
    return syscall4(436, win, p, n, cur_slot)

def kiln_load(p: u64, n: u64) -> u64:
    return syscall4(437, win, p, n, cur_slot)''')

# 8. Multi-select helpers + Edge mode + Bevel + Loop Cut + Material + Duplicate + Multi-slot switch
rep(P,
'''@unsafe
def toggle_edit():
    if edit_mode == 0:
        if ensure_sel() == 0:
            return
        edit_mode = 1
        edit_sub = 1
        sel_v = 0
        sel_f = 0
        if onf[sel] > 3:
            sel_f = 3
        set_status("Edit mode (Face): Tab next, E extrude, D subdiv", 0)
    else:
        edit_mode = 0
        set_status("Object mode", 0)

@unsafe
def edit_next_elem():
    if ensure_sel() == 0:
        return
    if edit_sub == 0:
        if onv[sel] > 0:
            sel_v = (sel_v + 1) % onv[sel]
            p = u64(addr(status[0]))
            n = put_str(p, 0, "Selected vertex ")
            n = put_dec(p, n, sel_v)
            mem_set8(p + n, 0)
    else:
        if onf[sel] > 0:
            sel_f = (sel_f + 1) % onf[sel]
            p = u64(addr(status[0]))
            n = put_str(p, 0, "Selected face ")
            n = put_dec(p, n, sel_f)
            mem_set8(p + n, 0)

@unsafe
def edit_move_elem(dx: f64, dy: f64, dz: f64):
    if ensure_sel() == 0:
        return
    p = u64(addr(linebuf[0]))
    n: u64 = 0
    if edit_sub == 0:
        if sel_v >= onv[sel]:
            sel_v = 0
        n = put_str(p, 0, "move_vert name=")
        n = put_str(p, n, name_ptr(sel))
        n = put_str(p, n, " v=")
        n = put_dec(p, n, sel_v)
    else:
        if sel_f >= onf[sel]:
            sel_f = 0
        n = put_str(p, 0, "move_face name=")
        n = put_str(p, n, name_ptr(sel))
        n = put_str(p, n, " f=")
        n = put_dec(p, n, sel_f)
    n = put_str(p, n, " dx=")
    n = put_num(p, n, dx)
    n = put_str(p, n, " dy=")
    n = put_num(p, n, dy)
    n = put_str(p, n, " dz=")
    n = put_num(p, n, dz)
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        replay(head)
        if edit_sub == 0:
            set_status("Moved vertex", 0)
        else:
            set_status("Moved face", 0)''',
'''def clear_multi():
    i: u64 = 0
    while i < 256:
        vsel[i] = 0
        fsel[i] = 0
        i += 1
    i = 0
    while i < 512:
        esel[i] = 0
        i += 1

@unsafe
def edit_select_all():
    if ensure_sel() == 0:
        return
    if edit_sub == 0:
        cnt: u64 = 0
        i: u64 = 0
        while i < onv[sel]:
            if vsel[i] != 0:
                cnt += 1
            i += 1
        clear_multi()
        if cnt < onv[sel]:
            i = 0
            while i < onv[sel]:
                vsel[i] = 1
                i += 1
            set_status("Selected all vertices", 0)
        else:
            set_status("Cleared vertex multi-select", 0)
    elif edit_sub == 1:
        cnt = 0
        i = 0
        while i < onf[sel]:
            if fsel[i] != 0:
                cnt += 1
            i += 1
        clear_multi()
        if cnt < onf[sel]:
            i = 0
            while i < onf[sel]:
                fsel[i] = 1
                i += 1
            set_status("Selected all faces", 0)
        else:
            set_status("Cleared face multi-select", 0)
    else:
        build_edges(sel)
        cnt = 0
        i = 0
        while i < ed_n:
            if esel[i] != 0:
                cnt += 1
            i += 1
        clear_multi()
        if cnt < ed_n:
            i = 0
            while i < ed_n:
                esel[i] = 1
                i += 1
            set_status("Selected all edges", 0)
        else:
            set_status("Cleared edge multi-select", 0)

@unsafe
def toggle_edit():
    if edit_mode == 0:
        if ensure_sel() == 0:
            return
        edit_mode = 1
        edit_sub = 1
        sel_v = 0
        sel_f = 0
        sel_e = 0
        clear_multi()
        if onf[sel] > 3:
            sel_f = 3
        set_status("Edit mode (Face): Tab next, E extrude, B bevel, O loopcut", 0)
    else:
        edit_mode = 0
        clear_multi()
        set_status("Object mode", 0)

@unsafe
def edit_next_elem():
    if ensure_sel() == 0:
        return
    clear_multi()
    if edit_sub == 0:
        if onv[sel] > 0:
            sel_v = (sel_v + 1) % onv[sel]
            p = u64(addr(status[0]))
            n = put_str(p, 0, "Selected vertex ")
            n = put_dec(p, n, sel_v)
            mem_set8(p + n, 0)
    elif edit_sub == 1:
        if onf[sel] > 0:
            sel_f = (sel_f + 1) % onf[sel]
            p = u64(addr(status[0]))
            n = put_str(p, 0, "Selected face ")
            n = put_dec(p, n, sel_f)
            mem_set8(p + n, 0)
    else:
        build_edges(sel)
        if ed_n > 0:
            sel_e = (sel_e + 1) % ed_n
            p = u64(addr(status[0]))
            n = put_str(p, 0, "Selected edge ")
            n = put_dec(p, n, sel_e)
            mem_set8(p + n, 0)

@unsafe
def edit_move_elem(dx: f64, dy: f64, dz: f64):
    if ensure_sel() == 0:
        return
    p = u64(addr(linebuf[0]))
    n: u64 = 0
    # check multi-select: if all elements selected, emit single object move; if >1 selected, move all selected vertices
    vmask: u8[256]
    vi: u64 = 0
    while vi < 256:
        vmask[vi] = 0
        vi += 1
    mcnt: u64 = 0
    if edit_sub == 0:
        vi = 0
        while vi < onv[sel]:
            if vsel[vi] != 0:
                vmask[vi] = 1
                mcnt += 1
            vi += 1
        if mcnt == onv[sel] and mcnt > 1:
            edit_sel(2, dx, dy, dz, 0.0)
            return
        if mcnt > 1:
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
            return
    elif edit_sub == 1:
        fi: u64 = 0
        while fi < onf[sel]:
            if fsel[fi] != 0:
                mcnt += 1
                fk: u64 = 0
                while fk < gfn(sel, fi):
                    vmask[gfv(sel, fi, fk)] = 1
                    fk += 1
            fi += 1
        if mcnt == onf[sel] and mcnt > 1:
            edit_sel(2, dx, dy, dz, 0.0)
            return
        if mcnt > 1:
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
            return
    elif edit_sub == 2:
        build_edges(sel)
        if ed_n == 0:
            return
        if sel_e >= ed_n:
            sel_e = 0
        ei: u64 = 0
        while ei < ed_n:
            if esel[ei] != 0:
                mcnt += 1
                vmask[ed_a[ei]] = 1
                vmask[ed_b[ei]] = 1
            ei += 1
        if mcnt == ed_n and mcnt > 1:
            edit_sel(2, dx, dy, dz, 0.0)
            return
        if mcnt > 1:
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
            return
        n = put_str(p, 0, "move_edge name=")
        n = put_str(p, n, name_ptr(sel))
        n = put_str(p, n, " a=")
        n = put_dec(p, n, ed_a[sel_e])
        n = put_str(p, n, " b=")
        n = put_dec(p, n, ed_b[sel_e])
        n = put_str(p, n, " dx=")
        n = put_num(p, n, dx)
        n = put_str(p, n, " dy=")
        n = put_num(p, n, dy)
        n = put_str(p, n, " dz=")
        n = put_num(p, n, dz)
        mem_set8(p + n, 10)
        if append_line(p, n + 1) != 0:
            replay(head)
            set_status("Moved edge", 0)
        return
    n = 0
    if edit_sub == 0:
        if sel_v >= onv[sel]:
            sel_v = 0
        n = put_str(p, 0, "move_vert name=")
        n = put_str(p, n, name_ptr(sel))
        n = put_str(p, n, " v=")
        n = put_dec(p, n, sel_v)
    else:
        if sel_f >= onf[sel]:
            sel_f = 0
        n = put_str(p, 0, "move_face name=")
        n = put_str(p, n, name_ptr(sel))
        n = put_str(p, n, " f=")
        n = put_dec(p, n, sel_f)
    n = put_str(p, n, " dx=")
    n = put_num(p, n, dx)
    n = put_str(p, n, " dy=")
    n = put_num(p, n, dy)
    n = put_str(p, n, " dz=")
    n = put_num(p, n, dz)
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        replay(head)
        if edit_sub == 0:
            set_status("Moved vertex", 0)
        else:
            set_status("Moved face", 0)''')

rep(P,
'''@unsafe
def cycle_color():''',
'''@unsafe
def edit_bevel():
    if ensure_sel() == 0:
        return
    if edit_mode == 0:
        toggle_edit()
    p = u64(addr(linebuf[0]))
    if edit_sub == 2:
        build_edges(sel)
        if ed_n == 0:
            return
        if sel_e >= ed_n:
            sel_e = 0
        n = put_str(p, 0, "bevel_edge name=")
        n = put_str(p, n, name_ptr(sel))
        n = put_str(p, n, " a=")
        n = put_dec(p, n, ed_a[sel_e])
        n = put_str(p, n, " b=")
        n = put_dec(p, n, ed_b[sel_e])
        n = put_str(p, n, " amt=0.22\\n")
        if append_line(p, n) != 0:
            replay(head)
            set_status("Beveled edge", 0)
    else:
        edit_sub = 1
        if sel_f >= onf[sel]:
            sel_f = 0
        n = put_str(p, 0, "bevel name=")
        n = put_str(p, n, name_ptr(sel))
        n = put_str(p, n, " f=")
        n = put_dec(p, n, sel_f)
        n = put_str(p, n, " amt=0.22\\n")
        if append_line(p, n) != 0:
            replay(head)
            set_status("Beveled face", 0)

@unsafe
def edit_loop_cut():
    if ensure_sel() == 0:
        return
    if edit_mode == 0:
        toggle_edit()
    ea: u64 = 0
    eb: u64 = 1
    if edit_sub == 2:
        build_edges(sel)
        if ed_n == 0:
            return
        if sel_e >= ed_n:
            sel_e = 0
        ea = ed_a[sel_e]
        eb = ed_b[sel_e]
    else:
        if sel_f >= onf[sel]:
            sel_f = 0
        ea = gfv(sel, sel_f, 0)
        eb = gfv(sel, sel_f, 1)
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "loop_cut name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " a=")
    n = put_dec(p, n, ea)
    n = put_str(p, n, " b=")
    n = put_dec(p, n, eb)
    mem_set8(p + n, 10)
    if append_line(p, n + 1) != 0:
        replay(head)
        set_status("Loop cut ring split", 0)

@unsafe
def cycle_mat():
    if ensure_sel() == 0:
        return
    nm = (u64(omat[sel]) + 1) % 3
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "mat name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " m=")
    n = put_dec(p, n, nm)
    mem_set8(p + n, 10)
    if append_line(p, n + 1) != 0:
        replay(head)
        if nm == 0:
            set_status("Material: Matte", 0)
        elif nm == 1:
            set_status("Material: Glossy", 0)
        else:
            set_status("Material: Metal", 0)

@unsafe
def dup_sel():
    if ensure_sel() == 0:
        return
    if live_count() >= MAXOBJ - 1:
        set_status("Object limit reached", 1)
        return
    # generate unique name dupN
    nb: u8[32]
    np = u64(addr(nb[0]))
    tries: u64 = 0
    while tries < 1000:
        added_n += 1
        nl = put_str(np, 0, "dup")
        nl = put_dec(np, nl, added_n)
        mem_set8(np + nl, 0)
        if find_name(np) == 999:
            break
        tries += 1
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "dup name=")
    n = put_str(p, n, addr(nb[0]))
    n = put_str(p, n, " src=")
    n = put_str(p, n, name_ptr(sel))
    mem_set8(p + n, 10)
    if append_line(p, n + 1) != 0:
        replay(head)
        sel = op_obj[head - 1]
        set_status("Duplicated object", 0)

@unsafe
def set_slot(s: u64):
    cur_slot = s % 4
    p = u64(addr(status[0]))
    n = put_str(p, 0, "Active save slot ")
    n = put_dec(p, n, cur_slot + 1)
    mem_set8(p + n, 0)
    status_warn = 0

@unsafe
def cycle_color():''')

# 9. Panel buttons (26 buttons in 13 rows x 2 cols, BTN_H=18) + top-bar EDIT: EDGE / Slot badge + Help overlay (?)
rep(P,
'''# panel buttons: x, y, w=80, h=21, id (15=Edit, 16=Vert/Face, 17=Extrude, 18=Subdiv)
NB = 18
BTN_W = 80
BTN_H = 21
btn_x: u64[18] = [10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98]
btn_y: u64[18] = [52, 52, 76, 76, 116, 116, 140, 140, 180, 180, 204, 204, 244, 244, 268, 268, 292, 292]
btn_id: u64[18] = [1, 2, 3, 4, 5, 6, 7, 8, 15, 16, 17, 18, 9, 10, 11, 12, 13, 14]''',
'''# panel buttons: 26 buttons (13 rows x 2 cols, h=18) covering all core Object, Edit, Viewport & File ops
NB = 26
BTN_W = 80
BTN_H = 18
btn_x: u64[26] = [10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98]
btn_y: u64[26] = [48, 48, 68, 68, 88, 88, 120, 120, 140, 140, 172, 172, 192, 192, 212, 212, 232, 232, 264, 264, 284, 284, 304, 304, 324, 324]
btn_id: u64[26] = [1, 2, 3, 19, 20, 21, 5, 6, 7, 8, 15, 16, 17, 22, 23, 24, 18, 25, 9, 10, 11, 12, 13, 26, 27, 14]''')

rep(P,
'''    if id == 15:
        return "Edit"
    if id == 16:
        if edit_sub == 0:
            return "Vert"
        return "Face"
    if id == 17:
        return "Extrude"
    return "Subdiv"''',
'''    if id == 15:
        return "Edit"
    if id == 16:
        if edit_sub == 0:
            return "Vert"
        if edit_sub == 2:
            return "Edge"
        return "Face"
    if id == 17:
        return "Extrude"
    if id == 18:
        return "Subdiv"
    if id == 19:
        return "Dup"
    if id == 20:
        return "Frame"
    if id == 21:
        return "Wire"
    if id == 22:
        return "Inset"
    if id == 23:
        return "Bevel"
    if id == 24:
        return "LoopCut"
    if id == 25:
        return "Smooth"
    if id == 26:
        return "Mat"
    if cur_slot == 0:
        return "Slot 1"
    if cur_slot == 1:
        return "Slot 2"
    if cur_slot == 2:
        return "Slot 3"
    return "Slot 4"''')

rep(P,
'''    if edit_mode != 0:
        rect(200, 7, 94, 18, 0x3E331E)
        if edit_sub == 0:
            draw_text(210, 13, "EDIT: VERT", C_ACCENT)
        else:
            draw_text(210, 13, "EDIT: FACE", C_ACCENT)''',
'''    if edit_mode != 0:
        rect(200, 7, 94, 18, 0x3E331E)
        if edit_sub == 0:
            draw_text(210, 13, "EDIT: VERT", C_ACCENT)
        elif edit_sub == 2:
            draw_text(210, 13, "EDIT: EDGE", C_ACCENT)
        else:
            draw_text(210, 13, "EDIT: FACE", C_ACCENT)''')

rep(P,
'''    draw_text(10, 40, "ADD / SELECT", C_DIM)
    draw_text(10, 104, "TRANSFORM", C_DIM)
    draw_text(10, 168, "MESH EDIT", C_DIM)
    draw_text(10, 232, "HISTORY / FILE", C_DIM)
    i: u64 = 0
    while i < NB:
        id = btn_id[i]
        col = C_BTN
        if (id == 5 and mode == 1 and edit_mode == 0) or (id == 6 and mode == 2 and edit_mode == 0) or (id == 7 and mode == 3 and edit_mode == 0) or (id == 15 and edit_mode != 0):
            col = C_BTN_ON
        rect(btn_x[i], btn_y[i], BTN_W, BTN_H, col)
        rect(btn_x[i], btn_y[i], BTN_W, 1, 0x454E66)
        lab = btn_label(id)
        draw_text(btn_x[i] + (BTN_W - text_w(lab)) / 2, btn_y[i] + 7, lab, C_TEXT)
        i += 1
    rect(10, 320, PANEL - 20, 1, C_LINE)
    draw_text(10, 328, "SELECTED", C_DIM)
    if sel != 999 and sel < nnames and obj_on[sel] != 0:
        rect(PANEL - 28, 326, 16, 11, ocol[sel])
        draw_text(10, 342, name_ptr(sel), C_ACCENT)
        p = u64(addr(tbuf[0]))
        if edit_mode != 0:
            if edit_sub == 0:
                n = put_str(p, 0, "vert ")
                n = put_dec(p, n, sel_v)
                mem_set8(p + n, 47)
                n += 1
                n = put_dec(p, n, onv[sel])
            else:
                n = put_str(p, 0, "face ")
                n = put_dec(p, n, sel_f)
                mem_set8(p + n, 47)
                n += 1
                n = put_dec(p, n, onf[sel])
            mem_set8(p + n, 0)
        else:
            n = put_str(p, 0, "centre ")
            n = put_num(p, n, centroid(sel, 0))
            mem_set8(p + n, 32)
            n += 1
            n = put_num(p, n, centroid(sel, 1))
            mem_set8(p + n, 32)
            n += 1
            n = put_num(p, n, centroid(sel, 2))
            mem_set8(p + n, 0)
        draw_text(10, 356, addr(tbuf[0]), C_TEXT)
    else:
        draw_text(10, 342, "none", C_DIM)
    rect(10, 372, PANEL - 20, 1, C_LINE)
    draw_text(10, 380, "OBJECTS", C_DIM)
    p = u64(addr(tbuf[0]))
    n = put_dec(p, 0, live_count())
    mem_set8(p + n, 0)
    draw_text(70, 380, addr(tbuf[0]), C_TEXT)
    live: u64[64]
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
    if sel != 999 and selpos >= 8:
        first = selpos - 7
    y: u64 = 398
    shown: u64 = 0
    li = first
    while li < nl and shown < 8:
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
        draw_text(PANEL - 18, 380, "^", C_DIM)''',
'''    draw_text(10, 37, "ADD / VIEW", C_DIM)
    draw_text(10, 109, "TRANSFORM", C_DIM)
    draw_text(10, 161, "MESH EDIT", C_DIM)
    draw_text(10, 253, "FILE / LOOK", C_DIM)
    i: u64 = 0
    while i < NB:
        id = btn_id[i]
        col = C_BTN
        if (id == 5 and mode == 1 and edit_mode == 0) or (id == 6 and mode == 2 and edit_mode == 0) or (id == 7 and mode == 3 and edit_mode == 0) or (id == 15 and edit_mode != 0) or (id == 21 and wire_mode != 0):
            col = C_BTN_ON
        rect(btn_x[i], btn_y[i], BTN_W, BTN_H, col)
        rect(btn_x[i], btn_y[i], BTN_W, 1, 0x454E66)
        lab = btn_label(id)
        draw_text(btn_x[i] + (BTN_W - text_w(lab)) / 2, btn_y[i] + 5, lab, C_TEXT)
        i += 1
    rect(10, 346, PANEL - 20, 1, C_LINE)
    draw_text(10, 353, "SELECTED", C_DIM)
    if sel != 999 and sel < nnames and obj_on[sel] != 0:
        rect(PANEL - 28, 351, 16, 11, ocol[sel])
        draw_text(10, 366, name_ptr(sel), C_ACCENT)
        if omat[sel] == 1:
            draw_text(112, 366, "glossy", C_DIM)
        elif omat[sel] == 2:
            draw_text(112, 366, "metal", C_DIM)
        else:
            draw_text(112, 366, "matte", C_DIM)
        p = u64(addr(tbuf[0]))
        if edit_mode != 0:
            if edit_sub == 0:
                n = put_str(p, 0, "vert ")
                n = put_dec(p, n, sel_v)
                mem_set8(p + n, 47)
                n += 1
                n = put_dec(p, n, onv[sel])
            elif edit_sub == 2:
                build_edges(sel)
                n = put_str(p, 0, "edge ")
                n = put_dec(p, n, sel_e)
                mem_set8(p + n, 47)
                n += 1
                n = put_dec(p, n, ed_n)
            else:
                n = put_str(p, 0, "face ")
                n = put_dec(p, n, sel_f)
                mem_set8(p + n, 47)
                n += 1
                n = put_dec(p, n, onf[sel])
            mem_set8(p + n, 0)
        else:
            n = put_str(p, 0, "pos ")
            n = put_num(p, n, centroid(sel, 0))
            mem_set8(p + n, 32)
            n += 1
            n = put_num(p, n, centroid(sel, 1))
            mem_set8(p + n, 32)
            n += 1
            n = put_num(p, n, centroid(sel, 2))
            mem_set8(p + n, 0)
        draw_text(10, 379, addr(tbuf[0]), C_TEXT)
    else:
        draw_text(10, 366, "none", C_DIM)
    rect(10, 393, PANEL - 20, 1, C_LINE)
    draw_text(10, 400, "OBJECTS", C_DIM)
    p = u64(addr(tbuf[0]))
    n = put_dec(p, 0, live_count())
    mem_set8(p + n, 0)
    draw_text(70, 400, addr(tbuf[0]), C_TEXT)
    live: u64[64]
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
    if sel != 999 and selpos >= 7:
        first = selpos - 6
    y: u64 = 416
    shown: u64 = 0
    li = first
    while li < nl and shown < 7:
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
        draw_text(PANEL - 18, 400, "^", C_DIM)
    if help_on != 0:
        hx: u64 = 246
        hy: u64 = 74
        hw: u64 = 496
        hh: u64 = 384
        rect(hx, hy, hw, hh, 0x161923)
        rect(hx, hy, hw, 2, C_ACCENT)
        rect(hx, hy + hh - 2, hw, 2, C_LINE)
        rect(hx, hy, 2, hh, C_LINE)
        rect(hx + hw - 2, hy, 2, hh, C_LINE)
        draw_text(hx + 16, hy + 14, "KILN SHORTCUTS  (press ? or Esc to close)", C_ACCENT)
        draw_text(hx + 16, hy + 38, "VIEWPORT", C_ACCENT)
        draw_text(hx + 16, hy + 54, "Drag: orbit   Shift/Mid-drag: pan   -/=: zoom", C_TEXT)
        draw_text(hx + 16, hy + 70, "1/2/3/0: Front/Side/Top/Persp   ./H: Frame   W: Wire", C_TEXT)
        draw_text(hx + 16, hy + 96, "OBJECT MODE", C_ACCENT)
        draw_text(hx + 16, hy + 112, "B/P/C: Box/Pyramid/Cyl   Shift+D: Duplicate   X: Delete", C_TEXT)
        draw_text(hx + 16, hy + 128, "M/T/G: Move/Rotate/Scale   Tab/Click: Select", C_TEXT)
        draw_text(hx + 16, hy + 144, "K: Color   J: Material (Matte/Glossy/Metal)   N: Smooth", C_TEXT)
        draw_text(hx + 16, hy + 170, "EDIT MODE (Space to toggle)", C_ACCENT)
        draw_text(hx + 16, hy + 186, "V/Q/F: Vert/Edge/Face   Shift+Click: Multi   A: Sel All", C_TEXT)
        draw_text(hx + 16, hy + 202, "E: Extrude   I: Inset   B: Bevel   O: Loop Cut", C_TEXT)
        draw_text(hx + 16, hy + 218, "D: Subdiv face   Shift+D: Subdiv mesh   [/]: Scale face", C_TEXT)
        draw_text(hx + 16, hy + 234, "X/Y/Z: Axis lock   Del/Bksp: Del face   Arrows: Move", C_TEXT)
        draw_text(hx + 16, hy + 260, "HISTORY & FILES", C_ACCENT)
        draw_text(hx + 16, hy + 276, "U/R: Undo/Redo   S: Save   L: Load   E(Obj): Export", C_TEXT)
        draw_text(hx + 16, hy + 292, "F1-F4: Switch Save Slot 1-4   ?: Toggle Help", C_TEXT)''')

# 10. Action handlers for buttons 16..27 + keybindings (?, Q, O, J, Shift+D in Object mode, B in Edit mode, A in Edit mode, F1-F4)
rep(P,
'''    elif id == 16:
        if edit_mode == 0:
            toggle_edit()
        edit_sub = 1 - edit_sub
        if edit_sub == 0:
            set_status("Vertex select mode", 0)
        else:
            set_status("Face select mode", 0)
    elif id == 17:
        edit_extrude()
    elif id == 18:
        edit_subdivide()''',
'''    elif id == 16:
        if edit_mode == 0:
            toggle_edit()
        edit_sub = (edit_sub + 1) % 3
        clear_multi()
        if edit_sub == 0:
            set_status("Vertex select mode", 0)
        elif edit_sub == 2:
            set_status("Edge select mode", 0)
        else:
            set_status("Face select mode", 0)
    elif id == 17:
        edit_extrude()
    elif id == 18:
        edit_subdivide()
    elif id == 19:
        dup_sel()
    elif id == 20:
        frame_sel()
    elif id == 21:
        wire_mode = 1 - wire_mode
        if wire_mode != 0:
            set_status("Wireframe shading", 0)
        else:
            set_status("Solid shading", 0)
    elif id == 22:
        edit_inset()
    elif id == 23:
        edit_bevel()
    elif id == 24:
        edit_loop_cut()
    elif id == 25:
        toggle_smooth()
    elif id == 26:
        cycle_mat()
    elif id == 27:
        set_slot((cur_slot + 1) % 4)''')

rep(P,
'''    elif e == 0 and code == 0x2F and edit_mode != 0:
        edit_sub = 0
        set_status("Vertex select mode", 0)
    elif e == 0 and code == 0x21 and edit_mode != 0:
        edit_sub = 1
        set_status("Face select mode", 0)
    elif e == 0 and code == 0x20 and edit_mode != 0:
        if shift != 0:
            edit_subdiv_mesh()
        else:
            edit_subdivide()''',
'''    elif e == 0 and code == 0x35:
        help_on = 1 - help_on
        if help_on != 0:
            set_status("Help overlay (? or Esc to close)", 0)
        else:
            set_status("Help closed", 0)
    elif e == 0 and code == 0x2F and edit_mode != 0:
        edit_sub = 0
        clear_multi()
        set_status("Vertex select mode", 0)
    elif e == 0 and code == 0x10 and edit_mode != 0:
        edit_sub = 2
        clear_multi()
        set_status("Edge select mode", 0)
    elif e == 0 and code == 0x21 and edit_mode != 0:
        edit_sub = 1
        clear_multi()
        set_status("Face select mode", 0)
    elif e == 0 and code == 0x20:
        if edit_mode != 0:
            if shift != 0:
                edit_subdiv_mesh()
            else:
                edit_subdivide()
        elif shift != 0:
            dup_sel()
    elif e == 0 and code == 0x18 and edit_mode != 0:
        edit_loop_cut()
    elif e == 0 and code == 0x24:
        cycle_mat()
    elif e == 0 and code >= 0x3B and code <= 0x3E:
        set_slot(code - 0x3B)''')

rep(P,
'''    elif e == 0 and code == 0x1E:
        set_axis_lock((axis_lock % 3) + 1)''',
'''    elif e == 0 and code == 0x1E:
        if edit_mode != 0:
            edit_select_all()
        else:
            set_axis_lock((axis_lock % 3) + 1)''')

rep(P,
'''    elif e == 0 and code == 0x30:
        add_prim(1)''',
'''    elif e == 0 and code == 0x30:
        if edit_mode != 0:
            edit_bevel()
        else:
            add_prim(1)''')

rep(P,
'''    elif e == 0 and code == 0x01:
        axis_lock = 0
        mode = 0
        set_status("View mode", 0)''',
'''    elif e == 0 and code == 0x01:
        if help_on != 0:
            help_on = 0
            set_status("Help closed", 0)
        else:
            axis_lock = 0
            mode = 0
            set_status("View mode", 0)''')

# 11. Shift-click multi-select + Edge click-select in pick()
rep(P,
'''            if bv != 999:
                sel_v = bv
                p = u64(addr(status[0]))
                n = put_str(p, 0, "Selected vertex ")
                n = put_dec(p, n, bv)
                mem_set8(p + n, 0)
                status_warn = 0
            else:
                set_status("No vertex there", 0)
            return
        else:
            bf: u64 = 999
            bdf: f64 = 44.0 * 44.0
            f: u64 = 0
            while f < onf[sel]:
                sx = proj_x(face_center(sel, f, 0), face_center(sel, f, 1), face_center(sel, f, 2))
                sy = proj_y(face_center(sel, f, 0), face_center(sel, f, 1), face_center(sel, f, 2))
                dx = sx - f64(mx)
                dy = sy - f64(my)
                d = dx * dx + dy * dy
                if d < bdf:
                    bdf = d
                    bf = f
                f += 1
            if bf != 999:
                sel_f = bf
                p = u64(addr(status[0]))
                n = put_str(p, 0, "Selected face ")
                n = put_dec(p, n, bf)
                mem_set8(p + n, 0)
                status_warn = 0
            else:
                set_status("No face there", 0)
            return''',
'''            if bv != 999:
                if shift == 0:
                    clear_multi()
                    vsel[bv] = 1
                else:
                    vsel[bv] = 1 - vsel[bv]
                sel_v = bv
                p = u64(addr(status[0]))
                n = put_str(p, 0, "Selected vertex ")
                n = put_dec(p, n, bv)
                mem_set8(p + n, 0)
                status_warn = 0
            else:
                set_status("No vertex there", 0)
            return
        elif edit_sub == 2:
            build_edges(sel)
            be: u64 = 999
            bde: f64 = 32.0 * 32.0
            ei: u64 = 0
            while ei < ed_n:
                ea = ed_a[ei]
                eb = ed_b[ei]
                sx = proj_x((gx(sel, ea) + gx(sel, eb)) * 0.5, (gy(sel, ea) + gy(sel, eb)) * 0.5, (gz(sel, ea) + gz(sel, eb)) * 0.5)
                sy = proj_y((gx(sel, ea) + gx(sel, eb)) * 0.5, (gy(sel, ea) + gy(sel, eb)) * 0.5, (gz(sel, ea) + gz(sel, eb)) * 0.5)
                dx = sx - f64(mx)
                dy = sy - f64(my)
                d = dx * dx + dy * dy
                if d < bde:
                    bde = d
                    be = ei
                ei += 1
            if be != 999:
                if shift == 0:
                    clear_multi()
                    esel[be] = 1
                else:
                    esel[be] = 1 - esel[be]
                sel_e = be
                p = u64(addr(status[0]))
                n = put_str(p, 0, "Selected edge ")
                n = put_dec(p, n, be)
                mem_set8(p + n, 0)
                status_warn = 0
            else:
                set_status("No edge there", 0)
            return
        else:
            bf: u64 = 999
            bdf: f64 = 44.0 * 44.0
            f: u64 = 0
            while f < onf[sel]:
                sx = proj_x(face_center(sel, f, 0), face_center(sel, f, 1), face_center(sel, f, 2))
                sy = proj_y(face_center(sel, f, 0), face_center(sel, f, 1), face_center(sel, f, 2))
                dx = sx - f64(mx)
                dy = sy - f64(my)
                d = dx * dx + dy * dy
                if d < bdf:
                    bdf = d
                    bf = f
                f += 1
            if bf != 999:
                if shift == 0:
                    clear_multi()
                    fsel[bf] = 1
                else:
                    fsel[bf] = 1 - fsel[bf]
                sel_f = bf
                p = u64(addr(status[0]))
                n = put_str(p, 0, "Selected face ")
                n = put_dec(p, n, bf)
                mem_set8(p + n, 0)
                status_warn = 0
            else:
                set_status("No face there", 0)
            return''')

print('stage 8 kiln.cud patch applied ok')
