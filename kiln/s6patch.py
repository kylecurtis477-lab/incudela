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

# 2. kiln.cud: editable meshes, edit mode (vert/face select, move, extrude, subdivide, axis gizmo), chunked export
P = (_KILN_REPO + '/examples/user/kiln.cud')

rep(P,
'''# kinds: 1 add_box, 2 move, 3 rotate, 4 scale, 5 camera, 6 disable, 7 delete, 8 add_pyramid, 9 add_cylinder, 10 color
MAXOPS = 2048
MAXOBJ = 256
MAXV = 26''',
'''# kinds: 1 add_box, 2 move, 3 rotate, 4 scale, 5 camera, 6 disable, 7 delete, 8 add_pyramid, 9 add_cylinder, 10 color
#        11 move_vert, 12 move_face, 13 extrude, 14 subdivide
MAXOPS = 2048
MAXOBJ = 64
MAXV = 128
MAXF = 128
OV_STRIDE = 384''')

rep(P,
'''            elif tok_is("color") != 0:
                kind = 10''',
'''            elif tok_is("color") != 0:
                kind = 10
            elif tok_is("move_vert") != 0:
                kind = 11
            elif tok_is("move_face") != 0:
                kind = 12
            elif tok_is("extrude") != 0:
                kind = 13
            elif tok_is("subdivide") != 0:
                kind = 14''')

rep(P,
'''                elif kl == 1 and k0 == 99:
                    kid = 19''',
'''                elif kl == 1 and k0 == 99:
                    kid = 19
                elif kl == 1 and k0 == 118:
                    kid = 20
                elif kl == 1 and k0 == 102:
                    kid = 21''')

rep(P,
'''                    elif kid == 11:
                        d = num_val
                    elif kid == 16:
                        px_ = num_val''',
'''                    elif kid == 11 or kid == 20 or kid == 21:
                        d = num_val
                    elif kid == 16:
                        px_ = num_val''')

rep(P,
'''                if is_add != 0 or (kind >= 2 and kind <= 4) or kind == 7 or kind == 10:''',
'''                if is_add != 0 or (kind >= 2 and kind <= 4) or kind == 7 or (kind >= 10 and kind <= 14):''')

rep(P,
'''# ---------------- model ----------------
ov: f64[19968]        # 256 objects * 26 vertices * 3
onv: u64[256]
otype: u64[256]
ocol: u64[256]
ocol_idx: u64[256]
obj_on: u64[256]
nobj: u64
cam_yaw: f64
cam_pitch: f64
cam_dist: f64
live_ops: u64
CYL_N = 12''',
'''# ---------------- model ----------------
ov: f64[24576]        # 64 objects * 128 vertices * 3
ofv: u64[32768]       # 64 objects * 128 faces * 4 vertex indices
ofn: u8[8192]         # 64 objects * 128 faces: vertex count (3 or 4)
of_sm: u8[8192]       # 64 objects * 128 faces: 1 for smooth-shaded cylinder sides
onv: u64[64]
onf: u64[64]
otype: u64[64]
ocol: u64[64]
ocol_idx: u64[64]
obj_on: u64[64]
nobj: u64
cam_yaw: f64
cam_pitch: f64
cam_dist: f64
live_ops: u64
CYL_N = 12''')

rep(P,
'''def setv(o: u64, v: u64, x: f64, y: f64, z: f64):
    ov[o * 78 + v * 3] = x
    ov[o * 78 + v * 3 + 1] = y
    ov[o * 78 + v * 3 + 2] = z

def gx(o: u64, v: u64) -> f64:
    return ov[o * 78 + v * 3]

def gy(o: u64, v: u64) -> f64:
    return ov[o * 78 + v * 3 + 1]

def gz(o: u64, v: u64) -> f64:
    return ov[o * 78 + v * 3 + 2]

def make_prim(o: u64, t: u64, sx: f64, sy: f64, sz: f64):
    hx: f64 = sx / 2.0
    hy: f64 = sy / 2.0
    hz: f64 = sz / 2.0
    otype[o] = t
    if t == 1:
        v: u64 = 0
        while v < 8:
            ax: f64 = 1.0
            ay: f64 = 1.0
            az: f64 = 1.0
            if (v & 1) == 0:
                ax = 0.0 - 1.0
            if (v & 2) == 0:
                ay = 0.0 - 1.0
            if (v & 4) == 0:
                az = 0.0 - 1.0
            setv(o, v, ax * hx, ay * hy, az * hz)
            v += 1
        onv[o] = 8
    elif t == 2:
        setv(o, 0, 0.0 - hx, 0.0 - hy, 0.0 - hz)
        setv(o, 1, hx, 0.0 - hy, 0.0 - hz)
        setv(o, 2, hx, 0.0 - hy, hz)
        setv(o, 3, 0.0 - hx, 0.0 - hy, hz)
        setv(o, 4, 0.0, hy, 0.0)
        onv[o] = 5
    else:
        v = 0
        while v < CYL_N:
            ang: f64 = f64(v) * 2.0 * PI / f64(CYL_N)
            setv(o, v, hx * kcos(ang), 0.0 - hy, hz * ksin(ang))
            setv(o, CYL_N + v, hx * kcos(ang), hy, hz * ksin(ang))
            v += 1
        setv(o, CYL_N * 2, 0.0, 0.0 - hy, 0.0)
        setv(o, CYL_N * 2 + 1, 0.0, hy, 0.0)
        onv[o] = CYL_N * 2 + 2

def centroid(o: u64, axis: u64) -> f64:
# centre of the object's bounding box (the pivot for rotate and scale)
    v: u64 = 0
    n = onv[o]
    lo = ov[o * 78 + axis]
    hi = lo
    while v < n:
        x = ov[o * 78 + v * 3 + axis]
        if x < lo:
            lo = x
        if x > hi:
            hi = x
        v += 1
    return (lo + hi) / 2.0''',
'''def setv(o: u64, v: u64, x: f64, y: f64, z: f64):
    ov[o * OV_STRIDE + v * 3] = x
    ov[o * OV_STRIDE + v * 3 + 1] = y
    ov[o * OV_STRIDE + v * 3 + 2] = z

def gx(o: u64, v: u64) -> f64:
    return ov[o * OV_STRIDE + v * 3]

def gy(o: u64, v: u64) -> f64:
    return ov[o * OV_STRIDE + v * 3 + 1]

def gz(o: u64, v: u64) -> f64:
    return ov[o * OV_STRIDE + v * 3 + 2]

def set_f3(o: u64, f: u64, a: u64, b: u64, c: u64, sm: u64):
    base = o * 512 + f * 4
    ofv[base] = a
    ofv[base + 1] = b
    ofv[base + 2] = c
    ofv[base + 3] = 0
    ofn[o * MAXF + f] = 3
    of_sm[o * MAXF + f] = u8(sm)

def set_f4(o: u64, f: u64, a: u64, b: u64, c: u64, d: u64, sm: u64):
    base = o * 512 + f * 4
    ofv[base] = a
    ofv[base + 1] = b
    ofv[base + 2] = c
    ofv[base + 3] = d
    ofn[o * MAXF + f] = 4
    of_sm[o * MAXF + f] = u8(sm)

def add_f3(o: u64, a: u64, b: u64, c: u64, sm: u64):
    f = onf[o]
    if f < MAXF:
        set_f3(o, f, a, b, c, sm)
        onf[o] = f + 1

def add_f4(o: u64, a: u64, b: u64, c: u64, d: u64, sm: u64):
    f = onf[o]
    if f < MAXF:
        set_f4(o, f, a, b, c, d, sm)
        onf[o] = f + 1

def gfv(o: u64, f: u64, k: u64) -> u64:
    return ofv[o * 512 + f * 4 + k]

def gfn(o: u64, f: u64) -> u64:
    return u64(ofn[o * MAXF + f])

def make_prim(o: u64, t: u64, sx: f64, sy: f64, sz: f64):
    hx: f64 = sx / 2.0
    hy: f64 = sy / 2.0
    hz: f64 = sz / 2.0
    otype[o] = t
    onf[o] = 0
    if t == 1:
        v: u64 = 0
        while v < 8:
            ax: f64 = 1.0
            ay: f64 = 1.0
            az: f64 = 1.0
            if (v & 1) == 0:
                ax = 0.0 - 1.0
            if (v & 2) == 0:
                ay = 0.0 - 1.0
            if (v & 4) == 0:
                az = 0.0 - 1.0
            setv(o, v, ax * hx, ay * hy, az * hz)
            v += 1
        onv[o] = 8
        add_f4(o, 0, 2, 3, 1, 0)
        add_f4(o, 4, 5, 7, 6, 0)
        add_f4(o, 0, 1, 5, 4, 0)
        add_f4(o, 2, 6, 7, 3, 0)
        add_f4(o, 0, 4, 6, 2, 0)
        add_f4(o, 1, 3, 7, 5, 0)
    elif t == 2:
        setv(o, 0, 0.0 - hx, 0.0 - hy, 0.0 - hz)
        setv(o, 1, hx, 0.0 - hy, 0.0 - hz)
        setv(o, 2, hx, 0.0 - hy, hz)
        setv(o, 3, 0.0 - hx, 0.0 - hy, hz)
        setv(o, 4, 0.0, hy, 0.0)
        onv[o] = 5
        add_f3(o, 0, 1, 4, 0)
        add_f3(o, 1, 2, 4, 0)
        add_f3(o, 2, 3, 4, 0)
        add_f3(o, 3, 0, 4, 0)
        add_f4(o, 0, 3, 2, 1, 0)
    else:
        v = 0
        while v < CYL_N:
            ang: f64 = f64(v) * 2.0 * PI / f64(CYL_N)
            setv(o, v, hx * kcos(ang), 0.0 - hy, hz * ksin(ang))
            setv(o, CYL_N + v, hx * kcos(ang), hy, hz * ksin(ang))
            v += 1
        setv(o, CYL_N * 2, 0.0, 0.0 - hy, 0.0)
        setv(o, CYL_N * 2 + 1, 0.0, hy, 0.0)
        onv[o] = CYL_N * 2 + 2
        k: u64 = 0
        while k < CYL_N:
            k2 = (k + 1) % CYL_N
            add_f4(o, k, CYL_N + k, CYL_N + k2, k2, 1)
            add_f3(o, CYL_N + k2, CYL_N + k, CYL_N * 2 + 1, 0)
            add_f3(o, k, k2, CYL_N * 2, 0)
            k += 1

def face_center(o: u64, f: u64, axis: u64) -> f64:
    fn = gfn(o, f)
    s: f64 = 0.0
    k: u64 = 0
    while k < fn:
        s = s + ov[o * OV_STRIDE + gfv(o, f, k) * 3 + axis]
        k += 1
    if fn == 0:
        return 0.0
    return s / f64(fn)

def do_extrude_op(o: u64, f: u64, dist: f64):
# duplicate face f, build side walls, and move the new cap along the face's outward normal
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
    oldv: u64[4]
    newv: u64[4]
    k: u64 = 0
    while k < fn:
        ov0 = gfv(o, f, k)
        oldv[k] = ov0
        nv = onv[o]
        onv[o] = nv + 1
        setv(o, nv, gx(o, ov0) + nx * dist, gy(o, ov0) + ny * dist, gz(o, ov0) + nz * dist)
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

def do_subdivide_op(o: u64, f: u64):
# subdivide face f into 4 faces (quad -> 4 quads with midpoints + center; tri -> 4 tris with midpoints)
    if f >= onf[o]:
        return
    fn = gfn(o, f)
    if fn == 4:
        if onv[o] + 5 > MAXV or onf[o] + 3 > MAXF:
            return
        v0 = gfv(o, f, 0)
        v1 = gfv(o, f, 1)
        v2 = gfv(o, f, 2)
        v3 = gfv(o, f, 3)
        m01 = onv[o]
        m12 = m01 + 1
        m23 = m01 + 2
        m30 = m01 + 3
        mc = m01 + 4
        onv[o] = m01 + 5
        setv(o, m01, (gx(o, v0) + gx(o, v1)) * 0.5, (gy(o, v0) + gy(o, v1)) * 0.5, (gz(o, v0) + gz(o, v1)) * 0.5)
        setv(o, m12, (gx(o, v1) + gx(o, v2)) * 0.5, (gy(o, v1) + gy(o, v2)) * 0.5, (gz(o, v1) + gz(o, v2)) * 0.5)
        setv(o, m23, (gx(o, v2) + gx(o, v3)) * 0.5, (gy(o, v2) + gy(o, v3)) * 0.5, (gz(o, v2) + gz(o, v3)) * 0.5)
        setv(o, m30, (gx(o, v3) + gx(o, v0)) * 0.5, (gy(o, v3) + gy(o, v0)) * 0.5, (gz(o, v3) + gz(o, v0)) * 0.5)
        setv(o, mc, (gx(o, v0) + gx(o, v1) + gx(o, v2) + gx(o, v3)) * 0.25, (gy(o, v0) + gy(o, v1) + gy(o, v2) + gy(o, v3)) * 0.25, (gz(o, v0) + gz(o, v1) + gz(o, v2) + gz(o, v3)) * 0.25)
        set_f4(o, f, v0, m01, mc, m30, 0)
        add_f4(o, m01, v1, m12, mc, 0)
        add_f4(o, mc, m12, v2, m23, 0)
        add_f4(o, m30, mc, m23, v3, 0)
    elif fn == 3:
        if onv[o] + 3 > MAXV or onf[o] + 3 > MAXF:
            return
        v0 = gfv(o, f, 0)
        v1 = gfv(o, f, 1)
        v2 = gfv(o, f, 2)
        m01 = onv[o]
        m12 = m01 + 1
        m20 = m01 + 2
        onv[o] = m01 + 3
        setv(o, m01, (gx(o, v0) + gx(o, v1)) * 0.5, (gy(o, v0) + gy(o, v1)) * 0.5, (gz(o, v0) + gz(o, v1)) * 0.5)
        setv(o, m12, (gx(o, v1) + gx(o, v2)) * 0.5, (gy(o, v1) + gy(o, v2)) * 0.5, (gz(o, v1) + gz(o, v2)) * 0.5)
        setv(o, m20, (gx(o, v2) + gx(o, v0)) * 0.5, (gy(o, v2) + gy(o, v0)) * 0.5, (gz(o, v2) + gz(o, v0)) * 0.5)
        set_f3(o, f, v0, m01, m20, 0)
        add_f3(o, m01, v1, m12, 0)
        add_f3(o, m20, m12, v2, 0)
        add_f3(o, m01, m12, m20, 0)

def centroid(o: u64, axis: u64) -> f64:
# centre of the object's bounding box (the pivot for rotate and scale)
    v: u64 = 0
    n = onv[o]
    lo = ov[o * OV_STRIDE + axis]
    hi = lo
    while v < n:
        x = ov[o * OV_STRIDE + v * 3 + axis]
        if x < lo:
            lo = x
        if x > hi:
            hi = x
        v += 1
    return (lo + hi) / 2.0''')

# Update remaining o * 78 in replay() + add replay cases for kinds 11..14
s = open(P).read()
s = s.replace('o * 78', 'o * OV_STRIDE')
open(P, 'w').write(s)

rep(P,
'''            elif k == 10 and obj_on[o] != 0:
                ci: u64 = u64(op_a[i]) % 8
                ocol_idx[o] = ci
                ocol[o] = box_col(ci)
                live_ops += 1''',
'''            elif k == 10 and obj_on[o] != 0:
                ci: u64 = u64(op_a[i]) % 8
                ocol_idx[o] = ci
                ocol[o] = box_col(ci)
                live_ops += 1
            elif k == 11 and obj_on[o] != 0:
                vi = u64(op_d[i])
                if vi < onv[o]:
                    setv(o, vi, gx(o, vi) + op_a[i], gy(o, vi) + op_b[i], gz(o, vi) + op_c[i])
                live_ops += 1
            elif k == 12 and obj_on[o] != 0:
                fi = u64(op_d[i])
                if fi < onf[o]:
                    fn = gfn(o, fi)
                    fk: u64 = 0
                    while fk < fn:
                        vi = gfv(o, fi, fk)
                        setv(o, vi, gx(o, vi) + op_a[i], gy(o, vi) + op_b[i], gz(o, vi) + op_c[i])
                        fk += 1
                live_ops += 1
            elif k == 13 and obj_on[o] != 0:
                do_extrude_op(o, u64(op_d[i]), op_c[i])
                live_ops += 1
            elif k == 14 and obj_on[o] != 0:
                do_subdivide_op(o, u64(op_d[i]))
                live_ops += 1''')

rep(P,
'''pvx: f64[26]
pvy: f64[26]
pvz: f64[26]''',
'''pvx: f64[128]
pvy: f64[128]
pvz: f64[128]
edit_mode: u64
edit_sub: u64  # 0 = vertex select, 1 = face select
sel_v: u64
sel_f: u64''')

rep(P,
'''vl: f64[26]''',
'''vl: f64[128]''')

rep(P,
'''@unsafe
def draw_obj(o: u64):
    base = ocol[o]
    if o == sel:
        base = mix(base, 0xFFFFFF, 0.18)
    v: u64 = 0
    while v < onv[o]:
        pvx[v] = proj_x(gx(o, v), gy(o, v), gz(o, v))
        pvy[v] = proj_y(gx(o, v), gy(o, v), gz(o, v))
        pvz[v] = proj_z(gx(o, v), gy(o, v), gz(o, v))
        v += 1
    t = otype[o]
    if t == 1:
        f: u64 = 0
        while f < 6:
            quad(o, faces[f * 4], faces[f * 4 + 1], faces[f * 4 + 2], faces[f * 4 + 3], base)
            f += 1
    elif t == 2:
        emit(o, 0, 1, 4, base)
        emit(o, 1, 2, 4, base)
        emit(o, 2, 3, 4, base)
        emit(o, 3, 0, 4, base)
        quad(o, 0, 3, 2, 1, base)
    else:
        # per-vertex radial normals for smooth cylinder side shading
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
            k += 1
    if o == sel:
        hl: u64 = 0xFFD24A
        if t == 1:
            f = 0
            while f < 6:
                q: u64 = 0
                while q < 4:
                    edge(o, faces[f * 4 + q], faces[f * 4 + (q + 1) % 4], hl)
                    q += 1
                f += 1
        elif t == 2:
            edge(o, 0, 1, hl)
            edge(o, 1, 2, hl)
            edge(o, 2, 3, hl)
            edge(o, 3, 0, hl)
            q = 0
            while q < 4:
                edge(o, q, 4, hl)
                q += 1
        else:
            k = 0
            while k < CYL_N:
                k2 = (k + 1) % CYL_N
                edge(o, k, k2, hl)
                edge(o, CYL_N + k, CYL_N + k2, hl)
                if (k % 3) == 0:
                    edge(o, k, CYL_N + k, hl)
                k += 1''',
'''@unsafe
def draw_dot(cx: i64, cy: i64, rad: i64, col: u64, border: u64):
    fp: ptr[u32] = ptr[u32](ss)
    y = cy - rad
    while y <= cy + rad:
        x = cx - rad
        while x <= cx + rad:
            if x >= i64(PANEL) and x < i64(SW) and y >= i64(TOPBAR) and y < i64(SH - STATUS_H):
                c2 = col
                if x == cx - rad or x == cx + rad or y == cy - rad or y == cy + rad:
                    c2 = border
                fp[u64(y) * SW + u64(x)] = u32(c2)
            x += 1
        y += 1

@unsafe
def draw_gizmo(px: f64, py: f64, pz: f64):
# compact RGB axis gizmo at the active pivot (X red, Y green, Z blue)
    L: f64 = 0.75
    line3(px, py, pz, px + L, py, pz, 0xFF5555, 0.25)
    line3(px, py, pz, px, py + L, pz, 0x55EE77, 0.25)
    line3(px, py, pz, px, py, pz + L, 0x5599FF, 0.25)

@unsafe
def draw_obj(o: u64):
    base = ocol[o]
    if o == sel and edit_mode == 0:
        base = mix(base, 0xFFFFFF, 0.18)
    v: u64 = 0
    while v < onv[o]:
        pvx[v] = proj_x(gx(o, v), gy(o, v), gz(o, v))
        pvy[v] = proj_y(gx(o, v), gy(o, v), gz(o, v))
        pvz[v] = proj_z(gx(o, v), gy(o, v), gz(o, v))
        v += 1
    if otype[o] == 3 and onv[o] >= CYL_N * 2 + 2:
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
    f: u64 = 0
    while f < onf[o]:
        fn = gfn(o, f)
        sm = u64(of_sm[o * MAXF + f])
        fcol = base
        if o == sel and edit_mode != 0 and edit_sub == 1 and f == sel_f:
            fcol = mix(base, 0xFFB830, 0.55)
            sm = 0
        i0 = gfv(o, f, 0)
        i1 = gfv(o, f, 1)
        i2 = gfv(o, f, 2)
        if fn == 3:
            emit(o, i0, i1, i2, fcol)
        else:
            i3 = gfv(o, f, 3)
            if sm != 0:
                emit_smooth(i0, i1, i2, fcol)
                emit_smooth(i0, i2, i3, fcol)
            else:
                quad(o, i0, i1, i2, i3, fcol)
        f += 1
    if o == sel:
        hl: u64 = 0xFFD24A
        if edit_mode != 0:
            wf: u64 = 0x7CA6D8
            f = 0
            while f < onf[o]:
                fn = gfn(o, f)
                q: u64 = 0
                while q < fn:
                    edge(o, gfv(o, f, q), gfv(o, f, (q + 1) % fn), wf)
                    q += 1
                f += 1
            if edit_sub == 1 and sel_f < onf[o]:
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
                    draw_gizmo(gx(o, sel_v), gy(o, sel_v), gz(o, sel_v))
        else:
            f = 0
            while f < onf[o]:
                fn = gfn(o, f)
                q = 0
                while q < fn:
                    edge(o, gfv(o, f, q), gfv(o, f, (q + 1) % fn), hl)
                    q += 1
                f += 1
            draw_gizmo(centroid(o, 0), centroid(o, 1), centroid(o, 2))''')

rep(P,
'''@unsafe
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
    flush()''',
'''exp_len: u64
exp_tot: u64
exp_kind: u64
exp_app: u64
exp_err: u64

@unsafe
def exp_flush():
    if exp_len == 0 or exp_err != 0:
        return
    r = kiln_export(loadbuf, exp_len, exp_kind | exp_app)
    if r >= 0x8000000000000000:
        exp_err = r
    else:
        exp_tot += r
        exp_app = 2
    exp_len = 0

@unsafe
def do_export():
    replay(head)
    p = loadbuf
    # Chunked Wavefront OBJ export (no 32 KiB cap)
    exp_len = put_str(p, 0, "# Kiln OBJ export\\n")
    exp_tot = 0
    exp_kind = 0
    exp_app = 0
    exp_err = 0
    vbase: u64 = 1
    o: u64 = 0
    while o < nnames and exp_err == 0:
        if obj_on[o] != 0:
            if exp_len + 128 >= JCAP:
                exp_flush()
            exp_len = put_str(p, exp_len, "o ")
            exp_len = put_str(p, exp_len, name_ptr(o))
            mem_set8(p + exp_len, 10)
            exp_len += 1
            v: u64 = 0
            while v < onv[o] and exp_err == 0:
                if exp_len + 96 >= JCAP:
                    exp_flush()
                exp_len = put_str(p, exp_len, "v ")
                exp_len = put_num4(p, exp_len, gx(o, v))
                mem_set8(p + exp_len, 32)
                exp_len += 1
                exp_len = put_num4(p, exp_len, gy(o, v))
                mem_set8(p + exp_len, 32)
                exp_len += 1
                exp_len = put_num4(p, exp_len, gz(o, v))
                mem_set8(p + exp_len, 10)
                exp_len += 1
                v += 1
            f: u64 = 0
            while f < onf[o] and exp_err == 0:
                if exp_len + 64 >= JCAP:
                    exp_flush()
                if gfn(o, f) == 3:
                    exp_len = obj_f3(p, exp_len, vbase + gfv(o, f, 0), vbase + gfv(o, f, 1), vbase + gfv(o, f, 2))
                else:
                    exp_len = obj_f4(p, exp_len, vbase + gfv(o, f, 0), vbase + gfv(o, f, 1), vbase + gfv(o, f, 2), vbase + gfv(o, f, 3))
                f += 1
            vbase += onv[o]
        o += 1
    exp_flush()
    if exp_err != 0:
        if exp_err == 0xFFFFFFFFFFFFFFE2:
            set_status("Export failed: no writable disk", 1)
        else:
            set_status("Export OBJ failed", 1)
        out("kiln: export obj failed rc ")
        out_u64(exp_err)
        out("\\n")
        flush()
        return
    obj_bytes = exp_tot
    # Chunked ASCII STL export (no 32 KiB cap)
    exp_len = put_str(p, 0, "solid kiln\\n")
    exp_tot = 0
    exp_kind = 1
    exp_app = 0
    exp_err = 0
    o = 0
    while o < nnames and exp_err == 0:
        if obj_on[o] != 0:
            f = 0
            while f < onf[o] and exp_err == 0:
                if exp_len + 600 >= JCAP:
                    exp_flush()
                i0 = gfv(o, f, 0)
                i1 = gfv(o, f, 1)
                i2 = gfv(o, f, 2)
                exp_len = stl_tri(p, exp_len, o, i0, i1, i2)
                if gfn(o, f) == 4:
                    exp_len = stl_tri(p, exp_len, o, i0, i2, gfv(o, f, 3))
                f += 1
        o += 1
    if exp_len + 32 >= JCAP:
        exp_flush()
    exp_len = put_str(p, exp_len, "endsolid kiln\\n")
    exp_flush()
    set_status("Exported kiln.obj and kiln.stl", 0)
    out("kiln: exported obj ")
    out_u64(obj_bytes)
    out(" stl ")
    out_u64(exp_tot)
    out(" bytes\\n")
    flush()''')

rep(P,
'''@unsafe
def cycle_color():''',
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
            set_status("Moved face", 0)

@unsafe
def edit_extrude():
    if ensure_sel() == 0:
        return
    if edit_mode == 0:
        toggle_edit()
    edit_sub = 1
    if sel_f >= onf[sel]:
        sel_f = 0
    if onv[sel] + 4 > MAXV or onf[sel] + 4 > MAXF:
        set_status("Mesh limit reached (128 verts/faces)", 1)
        return
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "extrude name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " f=")
    n = put_dec(p, n, sel_f)
    n = put_str(p, n, " dist=0.5\\n")
    if append_line(p, n) != 0:
        replay(head)
        q = u64(addr(status[0]))
        m = put_str(q, 0, "Extruded face ")
        m = put_dec(q, m, sel_f)
        mem_set8(q + m, 0)

@unsafe
def edit_subdivide():
    if ensure_sel() == 0:
        return
    if edit_mode == 0:
        toggle_edit()
    edit_sub = 1
    if sel_f >= onf[sel]:
        sel_f = 0
    if onv[sel] + 5 > MAXV or onf[sel] + 3 > MAXF:
        set_status("Mesh limit reached (128 verts/faces)", 1)
        return
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "subdivide name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " f=")
    n = put_dec(p, n, sel_f)
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        replay(head)
        q = u64(addr(status[0]))
        m = put_str(q, 0, "Subdivided face ")
        m = put_dec(q, m, sel_f)
        mem_set8(q + m, 0)

@unsafe
def cycle_color():''')

rep(P,
'''# panel buttons: x, y, w=80, h=24, id
NB = 14
BTN_W = 80
BTN_H = 24
btn_x: u64[14] = [10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98]
btn_y: u64[14] = [56, 56, 84, 84, 134, 134, 162, 162, 212, 212, 240, 240, 268, 268]
btn_id: u64[14] = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14]''',
'''# panel buttons: x, y, w=80, h=21, id (15=Edit, 16=Vert/Face, 17=Extrude, 18=Subdiv)
NB = 18
BTN_W = 80
BTN_H = 21
btn_x: u64[18] = [10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98]
btn_y: u64[18] = [52, 52, 76, 76, 116, 116, 140, 140, 180, 180, 204, 204, 244, 244, 268, 268, 292, 292]
btn_id: u64[18] = [1, 2, 3, 4, 5, 6, 7, 8, 15, 16, 17, 18, 9, 10, 11, 12, 13, 14]''')

rep(P,
'''    if id == 13:
        return "Color"
    return "Export"''',
'''    if id == 13:
        return "Color"
    if id == 14:
        return "Export"
    if id == 15:
        return "Edit"
    if id == 16:
        if edit_sub == 0:
            return "Vert"
        return "Face"
    if id == 17:
        return "Extrude"
    return "Subdiv"''')

rep(P,
'''    draw_text2(12, 9, "Kiln", C_ACCENT)
    draw_text(72, 13, "journal modeler", C_DIM)''',
'''    draw_text2(12, 9, "Kiln", C_ACCENT)
    draw_text(72, 13, "journal modeler", C_DIM)
    if edit_mode != 0:
        rect(200, 7, 94, 18, 0x3E331E)
        if edit_sub == 0:
            draw_text(210, 13, "EDIT: VERT", C_ACCENT)
        else:
            draw_text(210, 13, "EDIT: FACE", C_ACCENT)''')

rep(P,
'''    draw_text(10, 42, "ADD / SELECT", C_DIM)
    draw_text(10, 120, "TRANSFORM", C_DIM)
    draw_text(10, 198, "HISTORY / FILE", C_DIM)
    i: u64 = 0
    while i < NB:
        id = btn_id[i]
        col = C_BTN
        if (id == 5 and mode == 1) or (id == 6 and mode == 2) or (id == 7 and mode == 3):
            col = C_BTN_ON
        rect(btn_x[i], btn_y[i], BTN_W, BTN_H, col)
        rect(btn_x[i], btn_y[i], BTN_W, 1, 0x454E66)
        lab = btn_label(id)
        draw_text(btn_x[i] + (BTN_W - text_w(lab)) / 2, btn_y[i] + 9, lab, C_TEXT)
        i += 1
    rect(10, 302, PANEL - 20, 1, C_LINE)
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
        draw_text(PANEL - 18, 368, "^", C_DIM)''',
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
        draw_text(PANEL - 18, 380, "^", C_DIM)''')

rep(P,
'''    hint: ptr[u8] = "arrows orbit  Tab next  B box  M/T/G mode"
    if mode == 1:
        hint = "MOVE: arrows X/Z  PgUp/PgDn Y"
    elif mode == 2:
        hint = "ROTATE: arrows Y axis  up/down X"
    elif mode == 3:
        hint = "SCALE: left/right smaller/bigger"''',
'''    hint: ptr[u8] = "Space edit  Tab next  B box  M/T/G mode"
    if edit_mode != 0:
        hint = "EDIT: arrows move  Tab next  V/F elem  E extrude  D subdiv"
    elif mode == 1:
        hint = "MOVE: arrows X/Z  PgUp/PgDn Y"
    elif mode == 2:
        hint = "ROTATE: arrows Y axis  up/down X"
    elif mode == 3:
        hint = "SCALE: left/right smaller/bigger"''')

rep(P,
'''    if sel != 999 and (sel >= nnames or obj_on[sel] == 0):
        sel = 999''',
'''    if sel != 999 and (sel >= nnames or obj_on[sel] == 0):
        sel = 999
        edit_mode = 0
    if sel != 999 and edit_mode != 0:
        if sel_v >= onv[sel]:
            sel_v = 0
        if sel_f >= onf[sel]:
            sel_f = 0''')

rep(P,
'''@unsafe
def arrow(dir: u64):
# dir: 0 left, 1 right, 2 up, 3 down, 4 pgup, 5 pgdn
    if mode == 0:''',
'''@unsafe
def arrow(dir: u64):
# dir: 0 left, 1 right, 2 up, 3 down, 4 pgup, 5 pgdn
    if edit_mode != 0:
        if dir == 0:
            edit_move_elem(0.0 - 0.25, 0.0, 0.0)
        elif dir == 1:
            edit_move_elem(0.25, 0.0, 0.0)
        elif dir == 2:
            edit_move_elem(0.0, 0.0, 0.0 - 0.25)
        elif dir == 3:
            edit_move_elem(0.0, 0.0, 0.25)
        elif dir == 4:
            edit_move_elem(0.0, 0.25, 0.0)
        else:
            edit_move_elem(0.0, 0.0 - 0.25, 0.0)
        return
    if mode == 0:''')

rep(P,
'''    elif id == 14:
        do_export()''',
'''    elif id == 14:
        do_export()
    elif id == 15:
        toggle_edit()
    elif id == 16:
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
        edit_subdivide()''')

rep(P,
'''    elif e == 0 and code == 0x0F:
        select_next()''',
'''    elif e == 0 and code == 0x0F:
        if edit_mode != 0:
            edit_next_elem()
        else:
            select_next()
    elif e == 0 and code == 0x39:
        toggle_edit()
    elif e == 0 and code == 0x2F and edit_mode != 0:
        edit_sub = 0
        set_status("Vertex select mode", 0)
    elif e == 0 and code == 0x21 and edit_mode != 0:
        edit_sub = 1
        set_status("Face select mode", 0)
    elif e == 0 and code == 0x20 and edit_mode != 0:
        edit_subdivide()''')

rep(P,
'''    elif e == 0 and code == 0x12:
        do_export()''',
'''    elif e == 0 and code == 0x12:
        if edit_mode != 0:
            edit_extrude()
        else:
            do_export()''')

rep(P,
'''@unsafe
def pick(mx: i64, my: i64):
    best: u64 = 999''',
'''@unsafe
def pick(mx: i64, my: i64):
    if edit_mode != 0 and sel != 999 and sel < nnames and obj_on[sel] != 0:
        if edit_sub == 0:
            bv: u64 = 999
            bdv: f64 = 24.0 * 24.0
            v: u64 = 0
            while v < onv[sel]:
                sx = proj_x(gx(sel, v), gy(sel, v), gz(sel, v))
                sy = proj_y(gx(sel, v), gy(sel, v), gz(sel, v))
                dx = sx - f64(mx)
                dy = sy - f64(my)
                d = dx * dx + dy * dy
                if d < bdv:
                    bdv = d
                    bv = v
                v += 1
            if bv != 999:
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
            return
    best: u64 = 999''')

print('stage 6 patch applied ok')
