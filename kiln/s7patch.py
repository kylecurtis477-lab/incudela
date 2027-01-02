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

# 1. Raise per-object mesh cap to 256 verts / 256 faces + add kinds 15..19
rep(P,
'''# kinds: 1 add_box, 2 move, 3 rotate, 4 scale, 5 camera, 6 disable, 7 delete, 8 add_pyramid, 9 add_cylinder, 10 color
#        11 move_vert, 12 move_face, 13 extrude, 14 subdivide
MAXOPS = 2048
MAXOBJ = 64
MAXV = 128
MAXF = 128
OV_STRIDE = 384''',
'''# kinds: 1 add_box, 2 move, 3 rotate, 4 scale, 5 camera, 6 disable, 7 delete, 8 add_pyramid, 9 add_cylinder, 10 color
#        11 move_vert, 12 move_face, 13 extrude, 14 subdivide, 15 subdiv_mesh, 16 inset, 17 scale_face, 18 del_face, 19 smooth
MAXOPS = 2048
MAXOBJ = 64
MAXV = 256
MAXF = 256
OV_STRIDE = 768
OF_STRIDE = 1024''')

# 2. Journal parser: new op names and keys (amt, s, on)
rep(P,
'''            elif tok_is("subdivide") != 0:
                kind = 14''',
'''            elif tok_is("subdivide") != 0:
                kind = 14
            elif tok_is("subdiv_mesh") != 0:
                kind = 15
            elif tok_is("inset") != 0:
                kind = 16
            elif tok_is("scale_face") != 0:
                kind = 17
            elif tok_is("del_face") != 0:
                kind = 18
            elif tok_is("smooth") != 0:
                kind = 19''')

rep(P,
'''                elif kl == 1 and k0 == 102:
                    kid = 21''',
'''                elif kl == 1 and k0 == 102:
                    kid = 21
                elif kl == 3 and k0 == 97 and k1 == 109:
                    kid = 22
                elif kl == 1 and k0 == 115:
                    kid = 23
                elif kl == 2 and k0 == 111 and k1 == 110:
                    kid = 24''')

rep(P,
'''                    if kid == 2 or kid == 5 or kid == 8 or kid == 12 or kid == 15 or kid == 19:
                        a = num_val
                    elif kid == 3 or kid == 6 or kid == 9 or kid == 13:
                        b = num_val
                    elif kid == 4 or kid == 7 or kid == 10 or kid == 14:
                        c = num_val''',
'''                    if kid == 2 or kid == 5 or kid == 8 or kid == 12 or kid == 15 or kid == 19 or kid == 24:
                        a = num_val
                    elif kid == 3 or kid == 6 or kid == 9 or kid == 13:
                        b = num_val
                    elif kid == 4 or kid == 7 or kid == 10 or kid == 14 or kid == 22 or kid == 23:
                        c = num_val''')

rep(P,
'''                if is_add != 0 or (kind >= 2 and kind <= 4) or kind == 7 or (kind >= 10 and kind <= 14):''',
'''                if is_add != 0 or (kind >= 2 and kind <= 4) or kind == 7 or (kind >= 10 and kind <= 19):''')

# 3. Model arrays: 256 verts/faces + osmooth
rep(P,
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
obj_on: u64[64]''',
'''# ---------------- model ----------------
ov: f64[49152]        # 64 objects * 256 vertices * 3
ofv: u64[65536]       # 64 objects * 256 faces * 4 vertex indices
ofn: u8[16384]        # 64 objects * 256 faces: vertex count (3 or 4)
of_sm: u8[16384]      # 64 objects * 256 faces: 1 for smooth-shaded cylinder sides
osmooth: u8[64]       # per-object smooth Gouraud shading toggle
onv: u64[64]
onf: u64[64]
otype: u64[64]
ocol: u64[64]
ocol_idx: u64[64]
obj_on: u64[64]''')

# Replace o * 512 with o * OF_STRIDE
s = open(P).read()
assert s.count('o * 512') == 3, f'expected 3 o * 512, got {s.count("o * 512")}'
s = s.replace('o * 512', 'o * OF_STRIDE')
open(P, 'w').write(s)

# 4. Welded subdivide + whole-mesh subdivide + inset + scale_face + del_face
rep(P,
'''def do_subdivide_op(o: u64, f: u64):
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
        add_f3(o, m01, m12, m20, 0)''',
'''def get_or_add_vert(o: u64, x: f64, y: f64, z: f64) -> u64:
# weld shared edge midpoints within 1e-4 so subdivided adjacent faces stay watertight with zero T-junctions
    v: u64 = 0
    n = onv[o]
    while v < n:
        if kabs(gx(o, v) - x) + kabs(gy(o, v) - y) + kabs(gz(o, v) - z) < 0.0001:
            return v
        v += 1
    if n < MAXV:
        setv(o, n, x, y, z)
        onv[o] = n + 1
        return n
    return 0

def do_subdivide_op(o: u64, f: u64):
# subdivide face f into 4 faces with shared-vertex welding
    if f >= onf[o] or onf[o] + 3 > MAXF:
        return
    fn = gfn(o, f)
    if fn == 4:
        if onv[o] + 5 > MAXV:
            return
        v0 = gfv(o, f, 0)
        v1 = gfv(o, f, 1)
        v2 = gfv(o, f, 2)
        v3 = gfv(o, f, 3)
        m01 = get_or_add_vert(o, (gx(o, v0) + gx(o, v1)) * 0.5, (gy(o, v0) + gy(o, v1)) * 0.5, (gz(o, v0) + gz(o, v1)) * 0.5)
        m12 = get_or_add_vert(o, (gx(o, v1) + gx(o, v2)) * 0.5, (gy(o, v1) + gy(o, v2)) * 0.5, (gz(o, v1) + gz(o, v2)) * 0.5)
        m23 = get_or_add_vert(o, (gx(o, v2) + gx(o, v3)) * 0.5, (gy(o, v2) + gy(o, v3)) * 0.5, (gz(o, v2) + gz(o, v3)) * 0.5)
        m30 = get_or_add_vert(o, (gx(o, v3) + gx(o, v0)) * 0.5, (gy(o, v3) + gy(o, v0)) * 0.5, (gz(o, v3) + gz(o, v0)) * 0.5)
        mc = get_or_add_vert(o, (gx(o, v0) + gx(o, v1) + gx(o, v2) + gx(o, v3)) * 0.25, (gy(o, v0) + gy(o, v1) + gy(o, v2) + gy(o, v3)) * 0.25, (gz(o, v0) + gz(o, v1) + gz(o, v2) + gz(o, v3)) * 0.25)
        set_f4(o, f, v0, m01, mc, m30, 0)
        add_f4(o, m01, v1, m12, mc, 0)
        add_f4(o, mc, m12, v2, m23, 0)
        add_f4(o, m30, mc, m23, v3, 0)
    elif fn == 3:
        if onv[o] + 3 > MAXV:
            return
        v0 = gfv(o, f, 0)
        v1 = gfv(o, f, 1)
        v2 = gfv(o, f, 2)
        m01 = get_or_add_vert(o, (gx(o, v0) + gx(o, v1)) * 0.5, (gy(o, v0) + gy(o, v1)) * 0.5, (gz(o, v0) + gz(o, v1)) * 0.5)
        m12 = get_or_add_vert(o, (gx(o, v1) + gx(o, v2)) * 0.5, (gy(o, v1) + gy(o, v2)) * 0.5, (gz(o, v1) + gz(o, v2)) * 0.5)
        m20 = get_or_add_vert(o, (gx(o, v2) + gx(o, v0)) * 0.5, (gy(o, v2) + gy(o, v0)) * 0.5, (gz(o, v2) + gz(o, v0)) * 0.5)
        set_f3(o, f, v0, m01, m20, 0)
        add_f3(o, m01, v1, m12, 0)
        add_f3(o, m20, m12, v2, 0)
        add_f3(o, m01, m12, m20, 0)

def do_subdiv_mesh_op(o: u64):
# subdivide every face of object o with welded shared edge midpoints
    nf = onf[o]
    if nf == 0 or nf * 4 > MAXF:
        return
    f: u64 = 0
    while f < nf:
        do_subdivide_op(o, f)
        f += 1

def do_inset_op(o: u64, f: u64, amt: f64):
# inset face f toward its center by amt (0..0.9), creating an inner face + border quads
    if f >= onf[o]:
        return
    fn = gfn(o, f)
    if fn < 3 or onv[o] + fn > MAXV or onf[o] + fn > MAXF:
        return
    cx = face_center(o, f, 0)
    cy = face_center(o, f, 1)
    cz = face_center(o, f, 2)
    oldv: u64[4]
    newv: u64[4]
    k: u64 = 0
    while k < fn:
        ov0 = gfv(o, f, k)
        oldv[k] = ov0
        nv = onv[o]
        onv[o] = nv + 1
        setv(o, nv, gx(o, ov0) + (cx - gx(o, ov0)) * amt, gy(o, ov0) + (cy - gy(o, ov0)) * amt, gz(o, ov0) + (cz - gz(o, ov0)) * amt)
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

def do_scale_face_op(o: u64, f: u64, s: f64):
# scale vertices of face f around its centroid by factor s
    if f >= onf[o]:
        return
    fn = gfn(o, f)
    cx = face_center(o, f, 0)
    cy = face_center(o, f, 1)
    cz = face_center(o, f, 2)
    k: u64 = 0
    while k < fn:
        vi = gfv(o, f, k)
        setv(o, vi, cx + (gx(o, vi) - cx) * s, cy + (gy(o, vi) - cy) * s, cz + (gz(o, vi) - cz) * s)
        k += 1

def do_del_face_op(o: u64, f: u64):
# delete face f from object o
    nf = onf[o]
    if f >= nf or nf <= 1:
        return
    j = f
    while j + 1 < nf:
        dst = o * OF_STRIDE + j * 4
        src = o * OF_STRIDE + (j + 1) * 4
        ofv[dst] = ofv[src]
        ofv[dst + 1] = ofv[src + 1]
        ofv[dst + 2] = ofv[src + 2]
        ofv[dst + 3] = ofv[src + 3]
        ofn[o * MAXF + j] = ofn[o * MAXF + j + 1]
        of_sm[o * MAXF + j] = of_sm[o * MAXF + j + 1]
        j += 1
    onf[o] = nf - 1''')

# 5. Replay: reset osmooth + handle kinds 15..19
rep(P,
'''                ocol_idx[o] = o % 8
                ocol[o] = box_col(ocol_idx[o])
                obj_on[o] = 1''',
'''                ocol_idx[o] = o % 8
                ocol[o] = box_col(ocol_idx[o])
                osmooth[o] = 0
                obj_on[o] = 1''')

rep(P,
'''            elif k == 14 and obj_on[o] != 0:
                do_subdivide_op(o, u64(op_d[i]))
                live_ops += 1''',
'''            elif k == 14 and obj_on[o] != 0:
                do_subdivide_op(o, u64(op_d[i]))
                live_ops += 1
            elif k == 15 and obj_on[o] != 0:
                do_subdiv_mesh_op(o)
                live_ops += 1
            elif k == 16 and obj_on[o] != 0:
                do_inset_op(o, u64(op_d[i]), op_c[i])
                live_ops += 1
            elif k == 17 and obj_on[o] != 0:
                do_scale_face_op(o, u64(op_d[i]), op_c[i])
                live_ops += 1
            elif k == 18 and obj_on[o] != 0:
                do_del_face_op(o, u64(op_d[i]))
                live_ops += 1
            elif k == 19 and obj_on[o] != 0:
                if op_a[i] > 0.5:
                    osmooth[o] = 1
                else:
                    osmooth[o] = 0
                live_ops += 1''')

# 6. Camera target + wire_mode + axis_lock + 256-sized projection/normal arrays
rep(P,
'''view_yaw: f64
view_pitch: f64
view_dist: f64''',
'''view_yaw: f64
view_pitch: f64
view_dist: f64
view_tx: f64
view_ty: f64
view_tz: f64
wire_mode: u64
axis_lock: u64''')

rep(P,
'''pvx: f64[128]
pvy: f64[128]
pvz: f64[128]''',
'''pvx: f64[256]
pvy: f64[256]
pvz: f64[256]''')

rep(P,
'''vl: f64[128]''',
'''vl: f64[256]
vnx: f64[256]
vny: f64[256]
vnz: f64[256]''')

# 7. draw_gizmo + axis constraint line + wireframe + per-object smooth vertex normals
rep(P,
'''@unsafe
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
        f += 1''',
'''@unsafe
def draw_gizmo(px: f64, py: f64, pz: f64):
# compact RGB axis gizmo at the active pivot + full constraint line when axis_lock != 0
    L: f64 = 0.75
    line3(px, py, pz, px + L, py, pz, 0xFF5555, 0.25)
    line3(px, py, pz, px, py + L, pz, 0x55EE77, 0.25)
    line3(px, py, pz, px, py, pz + L, 0x5599FF, 0.25)
    if axis_lock == 1:
        line3(px - 6.0, py, pz, px + 6.0, py, pz, 0xFF4444, 0.35)
    elif axis_lock == 2:
        line3(px, py - 6.0, pz, px, py + 6.0, pz, 0x44FF66, 0.35)
    elif axis_lock == 3:
        line3(px, py, pz - 6.0, px, py, pz + 6.0, 0x4499FF, 0.35)

@unsafe
def compute_smooth_normals(o: u64):
# area-weighted per-vertex normals across all faces of edited mesh o
    v: u64 = 0
    nv = onv[o]
    while v < nv:
        vnx[v] = 0.0
        vny[v] = 0.0
        vnz[v] = 0.0
        v += 1
    f: u64 = 0
    nf = onf[o]
    while f < nf:
        fn = gfn(o, f)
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
        k: u64 = 0
        while k < fn:
            vi = gfv(o, f, k)
            vnx[vi] = vnx[vi] + nx
            vny[vi] = vny[vi] + ny
            vnz[vi] = vnz[vi] + nz
            k += 1
        f += 1
    v = 0
    while v < nv:
        nl = sqrt(vnx[v] * vnx[v] + vny[v] * vny[v] + vnz[v] * vnz[v])
        if nl > 0.0:
            vl[v] = dir_light(vnx[v] / nl, vny[v] / nl, vnz[v] / nl)
        else:
            vl[v] = 0.5
        v += 1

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
    if wire_mode != 0:
        wcol = mix(base, 0xFFFFFF, 0.25)
        f: u64 = 0
        while f < onf[o]:
            fn = gfn(o, f)
            wq: u64 = 0
            while wq < fn:
                edge(o, gfv(o, f, wq), gfv(o, f, (wq + 1) % fn), wcol)
                wq += 1
            f += 1
    else:
        sm_obj = u64(osmooth[o])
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
                k += 1
        f = 0
        while f < onf[o]:
            fn = gfn(o, f)
            sm = sm_obj
            if sm == 0:
                sm = u64(of_sm[o * MAXF + f])
            fcol = base
            if o == sel and edit_mode != 0 and edit_sub == 1 and f == sel_f:
                fcol = mix(base, 0xFFB830, 0.55)
                sm = 0
            i0 = gfv(o, f, 0)
            i1 = gfv(o, f, 1)
            i2 = gfv(o, f, 2)
            if fn == 3:
                if sm != 0:
                    emit_smooth(i0, i1, i2, fcol)
                else:
                    emit(o, i0, i1, i2, fcol)
            else:
                i3 = gfv(o, f, 3)
                if sm != 0:
                    emit_smooth(i0, i1, i2, fcol)
                    emit_smooth(i0, i2, i3, fcol)
                else:
                    quad(o, i0, i1, i2, i3, fcol)
            f += 1''')

# 8. Camera target in setup_camera()
rep(P,
'''    c_ex = d * cp * sy_
    c_ey = d * sp
    c_ez = d * cp * cy_''',
'''    c_ex = view_tx + d * cp * sy_
    c_ey = view_ty + d * sp
    c_ez = view_tz + d * cp * cy_''')

# 9. Stage 7 edit helpers: subdiv_mesh, inset, scale_face, del_face, toggle_smooth, frame_sel
rep(P,
'''@unsafe
def cycle_color():''',
'''@unsafe
def edit_subdiv_mesh():
    if ensure_sel() == 0:
        return
    if onf[sel] * 4 > MAXF:
        set_status("Mesh limit reached (256 faces)", 1)
        return
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "subdiv_mesh name=")
    n = put_str(p, n, name_ptr(sel))
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        replay(head)
        set_status("Subdivided whole mesh (welded)", 0)

@unsafe
def edit_inset():
    if ensure_sel() == 0:
        return
    if edit_mode == 0:
        toggle_edit()
    edit_sub = 1
    if sel_f >= onf[sel]:
        sel_f = 0
    if onv[sel] + 4 > MAXV or onf[sel] + 4 > MAXF:
        set_status("Mesh limit reached (256 verts/faces)", 1)
        return
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "inset name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " f=")
    n = put_dec(p, n, sel_f)
    n = put_str(p, n, " amt=0.3\\n")
    if append_line(p, n) != 0:
        replay(head)
        set_status("Inset face", 0)

@unsafe
def edit_scale_face(s: f64):
    if ensure_sel() == 0:
        return
    if edit_mode == 0:
        toggle_edit()
    edit_sub = 1
    if sel_f >= onf[sel]:
        sel_f = 0
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "scale_face name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " f=")
    n = put_dec(p, n, sel_f)
    n = put_str(p, n, " s=")
    n = put_num(p, n, s)
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        replay(head)
        set_status("Scaled face", 0)

@unsafe
def edit_del_face():
    if ensure_sel() == 0:
        return
    if onf[sel] <= 1:
        set_status("Cannot delete last face", 1)
        return
    if sel_f >= onf[sel]:
        sel_f = 0
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "del_face name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " f=")
    n = put_dec(p, n, sel_f)
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        replay(head)
        if sel_f >= onf[sel]:
            sel_f = onf[sel] - 1
        set_status("Deleted face", 0)

@unsafe
def toggle_smooth():
    if ensure_sel() == 0:
        return
    nxt: u64 = 1 - u64(osmooth[sel])
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "smooth name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " on=")
    n = put_dec(p, n, nxt)
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        replay(head)
        if nxt != 0:
            set_status("Smooth shading ON", 0)
        else:
            set_status("Flat shading ON", 0)

@unsafe
def frame_sel():
    if ensure_sel() == 0:
        return
    cx = centroid(sel, 0)
    cy = centroid(sel, 1)
    cz = centroid(sel, 2)
    view_tx = cx
    view_ty = cy
    view_tz = cz
    rad: f64 = 0.8
    v: u64 = 0
    while v < onv[sel]:
        dx = gx(sel, v) - cx
        dy = gy(sel, v) - cy
        dz = gz(sel, v) - cz
        r = sqrt(dx * dx + dy * dy + dz * dz)
        if r > rad:
            rad = r
        v += 1
    target_d = rad * 3.4
    if target_d < 4.2:
        target_d = 4.2
    view_dist = target_d - cam_dist
    set_status("Framed selected object", 0)

@unsafe
def set_axis_lock(ax: u64):
    if axis_lock == ax:
        axis_lock = 0
        set_status("Axis lock cleared", 0)
    else:
        axis_lock = ax
        if ax == 1:
            set_status("Axis lock: X", 0)
        elif ax == 2:
            set_status("Axis lock: Y", 0)
        else:
            set_status("Axis lock: Z", 0)

@unsafe
def cycle_color():''')

# 10. Top-bar badges for WIRE and AXIS: X/Y/Z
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
        else:
            draw_text(210, 13, "EDIT: FACE", C_ACCENT)
    if wire_mode != 0:
        rect(302, 7, 50, 18, 0x26384A)
        draw_text(312, 13, "WIRE", 0x88D8FF)
    if axis_lock != 0:
        rect(360, 7, 68, 18, 0x2B2F3D)
        if axis_lock == 1:
            draw_text(370, 13, "AXIS: X", 0xFF5555)
        elif axis_lock == 2:
            draw_text(370, 13, "AXIS: Y", 0x55EE77)
        else:
            draw_text(370, 13, "AXIS: Z", 0x5599FF)''')

# 11. Axis-locked arrow() behavior
rep(P,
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
        return''',
'''@unsafe
def arrow(dir: u64):
# dir: 0 left, 1 right, 2 up, 3 down, 4 pgup, 5 pgdn
    sgn: f64 = 1.0
    if dir == 0 or dir == 3 or dir == 5:
        sgn = 0.0 - 1.0
    if edit_mode != 0:
        if axis_lock == 1:
            edit_move_elem(0.25 * sgn, 0.0, 0.0)
        elif axis_lock == 2:
            edit_move_elem(0.0, 0.25 * sgn, 0.0)
        elif axis_lock == 3:
            edit_move_elem(0.0, 0.0, 0.25 * sgn)
        elif dir == 0:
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
        return''')

rep(P,
'''    elif mode == 1:
        if dir == 0:
            edit_sel(2, 0.0 - 0.25, 0.0, 0.0, 0.0)
        elif dir == 1:
            edit_sel(2, 0.25, 0.0, 0.0, 0.0)
        elif dir == 2:
            edit_sel(2, 0.0, 0.0, 0.0 - 0.25, 0.0)
        elif dir == 3:
            edit_sel(2, 0.0, 0.0, 0.25, 0.0)
        elif dir == 4:
            edit_sel(2, 0.0, 0.25, 0.0, 0.0)
        else:
            edit_sel(2, 0.0, 0.0 - 0.25, 0.0, 0.0)
    elif mode == 2:
        if dir == 0:
            edit_sel(3, 0.0, 1.0, 0.0, 0.0 - 15.0)
        elif dir == 1:
            edit_sel(3, 0.0, 1.0, 0.0, 15.0)
        elif dir == 2:
            edit_sel(3, 1.0, 0.0, 0.0, 15.0)
        elif dir == 3:
            edit_sel(3, 1.0, 0.0, 0.0, 0.0 - 15.0)
        elif dir == 4:
            edit_sel(3, 0.0, 0.0, 1.0, 15.0)
        else:
            edit_sel(3, 0.0, 0.0, 1.0, 0.0 - 15.0)
    else:
        f: f64 = 1.25
        if dir == 0 or dir == 3 or dir == 5:
            f = 0.8
        edit_sel(4, f, f, f, 0.0)''',
'''    elif mode == 1:
        if axis_lock == 1:
            edit_sel(2, 0.25 * sgn, 0.0, 0.0, 0.0)
        elif axis_lock == 2:
            edit_sel(2, 0.0, 0.25 * sgn, 0.0, 0.0)
        elif axis_lock == 3:
            edit_sel(2, 0.0, 0.0, 0.25 * sgn, 0.0)
        elif dir == 0:
            edit_sel(2, 0.0 - 0.25, 0.0, 0.0, 0.0)
        elif dir == 1:
            edit_sel(2, 0.25, 0.0, 0.0, 0.0)
        elif dir == 2:
            edit_sel(2, 0.0, 0.0, 0.0 - 0.25, 0.0)
        elif dir == 3:
            edit_sel(2, 0.0, 0.0, 0.25, 0.0)
        elif dir == 4:
            edit_sel(2, 0.0, 0.25, 0.0, 0.0)
        else:
            edit_sel(2, 0.0, 0.0 - 0.25, 0.0, 0.0)
    elif mode == 2:
        if axis_lock == 1:
            edit_sel(3, 1.0, 0.0, 0.0, 15.0 * sgn)
        elif axis_lock == 2:
            edit_sel(3, 0.0, 1.0, 0.0, 15.0 * sgn)
        elif axis_lock == 3:
            edit_sel(3, 0.0, 0.0, 1.0, 15.0 * sgn)
        elif dir == 0:
            edit_sel(3, 0.0, 1.0, 0.0, 0.0 - 15.0)
        elif dir == 1:
            edit_sel(3, 0.0, 1.0, 0.0, 15.0)
        elif dir == 2:
            edit_sel(3, 1.0, 0.0, 0.0, 15.0)
        elif dir == 3:
            edit_sel(3, 1.0, 0.0, 0.0, 0.0 - 15.0)
        elif dir == 4:
            edit_sel(3, 0.0, 0.0, 1.0, 15.0)
        else:
            edit_sel(3, 0.0, 0.0, 1.0, 0.0 - 15.0)
    else:
        f: f64 = 1.25
        if dir == 0 or dir == 3 or dir == 5:
            f = 0.8
        if axis_lock == 1:
            edit_sel(4, f, 1.0, 1.0, 0.0)
        elif axis_lock == 2:
            edit_sel(4, 1.0, f, 1.0, 0.0)
        elif axis_lock == 3:
            edit_sel(4, 1.0, 1.0, f, 0.0)
        else:
            edit_sel(4, f, f, f, 0.0)''')

# 12. Keybindings in handle_key()
rep(P,
'''    elif e == 0 and code == 0x20 and edit_mode != 0:
        edit_subdivide()''',
'''    elif e == 0 and code == 0x20 and edit_mode != 0:
        if shift != 0:
            edit_subdiv_mesh()
        else:
            edit_subdivide()
    elif e == 0 and code == 0x17 and edit_mode != 0:
        edit_inset()
    elif e == 0 and code == 0x1A and edit_mode != 0:
        edit_scale_face(0.85)
    elif e == 0 and code == 0x1B and edit_mode != 0:
        edit_scale_face(1.15)
    elif ((e != 0 and code == 0x53) or (e == 0 and code == 0x0E)) and edit_mode != 0:
        edit_del_face()
    elif e == 0 and code == 0x15:
        set_axis_lock(2)
    elif e == 0 and code == 0x2C:
        set_axis_lock(3)
    elif e == 0 and code == 0x1E:
        set_axis_lock((axis_lock % 3) + 1)
    elif e == 0 and code == 0x31:
        toggle_smooth()
    elif e == 0 and code == 0x11:
        wire_mode = 1 - wire_mode
        if wire_mode != 0:
            set_status("Wireframe shading", 0)
        else:
            set_status("Solid shading", 0)
    elif e == 0 and (code == 0x34 or code == 0x23):
        frame_sel()
    elif e == 0 and code == 0x02:
        view_yaw = 0.0 - cam_yaw
        view_pitch = 0.0 - cam_pitch
        set_status("View: Front", 0)
    elif e == 0 and code == 0x03:
        view_yaw = 90.0 - cam_yaw
        view_pitch = 0.0 - cam_pitch
        set_status("View: Side", 0)
    elif e == 0 and code == 0x04:
        view_yaw = 0.0 - cam_yaw
        view_pitch = 85.0 - cam_pitch
        set_status("View: Top", 0)
    elif e == 0 and code == 0x0B:
        view_yaw = 0.0
        view_pitch = 0.0
        view_dist = 0.0
        view_tx = 0.0
        view_ty = 0.0
        view_tz = 0.0
        set_status("View: Perspective", 0)''')

rep(P,
'''    elif e == 0 and code == 0x01:
        mode = 0
        set_status("View mode", 0)
    elif e == 0 and code == 0x2D or (e != 0 and code == 0x53):
        action(8)''',
'''    elif e == 0 and code == 0x01:
        axis_lock = 0
        mode = 0
        set_status("View mode", 0)
    elif e == 0 and code == 0x2D:
        if edit_mode != 0 or shift != 0:
            set_axis_lock(1)
        else:
            action(8)
    elif e != 0 and code == 0x53:
        action(8)''')

rep(P,
'''    elif e == 0 and (code == 0x0C or code == 0x0D):
        if code == 0x0C:
            view_dist = view_dist + 1.0
        else:
            view_dist = view_dist - 1.0
        set_status("Zoom", 0)''',
'''    elif e == 0 and (code == 0x0C or code == 0x0D or code == 0x4A or code == 0x4E):
        if code == 0x0C or code == 0x4A:
            view_dist = view_dist + 1.0
        else:
            view_dist = view_dist - 1.0
        set_status("Zoom", 0)''')

# 13. Mouse orbit + Shift-drag / middle-drag pan + log on release
rep(P,
'''    elif left == 0 and btn_prev != 0:
        if drag != 0 and drag_moved == 0:
            pick(mx, my)
            show()
            log_state("click")
        drag = 0
    btn_prev = left
    # right button drag also orbits
    if (b & 2) != 0 and drag == 0:
        drag = 2
        last_mx = mx
        last_my = my
    if (b & 2) == 0 and drag == 2:
        drag = 0''',
'''    elif left == 0 and btn_prev != 0:
        if drag != 0 and drag_moved == 0:
            pick(mx, my)
            show()
            log_state("click")
        elif drag != 0 and drag_moved == 1:
            log_state("orbit")
        elif drag != 0 and drag_moved == 2:
            log_state("pan")
        drag = 0
    btn_prev = left
    # right button drag also orbits; middle button drag pans
    if (b & 2) != 0 and drag == 0:
        drag = 2
        drag_moved = 0
        last_mx = mx
        last_my = my
    if (b & 2) == 0 and drag == 2:
        if drag_moved == 1:
            log_state("orbit")
        elif drag_moved == 2:
            log_state("pan")
        drag = 0
    if (b & 4) != 0 and drag == 0:
        drag = 3
        drag_moved = 0
        last_mx = mx
        last_my = my
    if (b & 4) == 0 and drag == 3:
        if drag_moved == 2:
            log_state("pan")
        drag = 0''')

rep(P,
'''    if moved + mv2 > 1 or drag_moved != 0:
        drag_moved = 1
        view_yaw = view_yaw + f64(dx) * 0.5
        view_pitch = view_pitch - f64(dy) * 0.5
        show()''',
'''    if moved + mv2 > 1 or drag_moved != 0:
        if shift != 0 or drag == 3:
            drag_moved = 2
            d: f64 = cam_dist + view_dist
            if d < 1.5:
                d = 1.5
            pan_s: f64 = d * 0.0025
            view_tx = view_tx - c_rx * f64(dx) * pan_s + c_ux * f64(dy) * pan_s
            view_ty = view_ty + c_uy * f64(dy) * pan_s
            view_tz = view_tz - c_rz * f64(dx) * pan_s + c_uz * f64(dy) * pan_s
        else:
            drag_moved = 1
            view_yaw = view_yaw + f64(dx) * 0.5
            view_pitch = view_pitch - f64(dy) * 0.5
            if cam_pitch + view_pitch > 85.0:
                view_pitch = 85.0 - cam_pitch
            if cam_pitch + view_pitch < 0.0 - 85.0:
                view_pitch = 0.0 - 85.0 - cam_pitch
        show()''')

# 14. Move kiln: window log after selfcheck PASS to eliminate serial interleaving with desktop: gfx
rep(P,
'''    show()
    out("kiln: window ")
    out_u64(win)
    out(", ")
    out_u64(nops)
    out(" journal entries, ")
    out_u64(nobj)
    out(" objects, ")
    out_u64(tris_drawn)
    out(" triangles drawn, head ")
    out_u64(head)
    out("\\n")
    flush()
    t0 = rdtsc()''',
'''    show()
    t0 = rdtsc()''')

rep(P,
'''    if c_full == c_again and c_full != c_undo:
        out(" selfcheck PASS\\n")
    else:
        out(" selfcheck FAIL\\n")
    flush()''',
'''    if c_full == c_again and c_full != c_undo:
        out(" selfcheck PASS\\n")
    else:
        out(" selfcheck FAIL\\n")
    out("kiln: window ")
    out_u64(win)
    out(", ")
    out_u64(nops)
    out(" journal entries, ")
    out_u64(nobj)
    out(" objects, ")
    out_u64(tris_drawn)
    out(" triangles drawn, head ")
    out_u64(head)
    out("\\n")
    flush()''')

print('stage 7 patch applied ok')
