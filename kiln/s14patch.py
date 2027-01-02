#!/usr/bin/env python3
import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
import sys

path = (_KILN_REPO + '/examples/user/kiln.cud')
src = open(path, "r").read()

def rep(old, new, label):
    global src
    if old not in src:
        print(f"ERROR: anchor not found for {label}", file=sys.stderr)
        sys.exit(1)
    if src.count(old) != 1:
        print(f"ERROR: anchor matched {src.count(old)} times for {label}", file=sys.stderr)
        sys.exit(1)
    src = src.replace(old, new, 1)
    print(f"OK: {label}")

# 1. Add TIMELINE_H and MAXKF/ANIM_END constants
rep(
    "STATUS_H = 26\n",
    "STATUS_H = 26\nTIMELINE_H = 24\nMAXKF = 512\nANIM_END = 60\n",
    "constants"
)

# 2. Add op_rx/ry/rz arrays
rep(
    "op_x: f64[2048]\nop_y: f64[2048]\nop_z: f64[2048]\n",
    "op_x: f64[2048]\nop_y: f64[2048]\nop_z: f64[2048]\nop_rx: f64[2048]\nop_ry: f64[2048]\nop_rz: f64[2048]\n",
    "op_rx/ry/rz"
)

# 3. Journal parser: new op names (42..48)
rep(
    '            elif tok_is("set_tex") != 0:\n                kind = 41\n',
    '            elif tok_is("set_tex") != 0:\n                kind = 41\n'
    '            elif tok_is("mod_del") != 0:\n                kind = 42\n'
    '            elif tok_is("mod_move") != 0:\n                kind = 43\n'
    '            elif tok_is("mod_param") != 0:\n                kind = 44\n'
    '            elif tok_is("keyframe") != 0:\n                kind = 45\n'
    '            elif tok_is("add_cam") != 0:\n                kind = 46\n'
    '            elif tok_is("add_light") != 0:\n                kind = 47\n'
    '            elif tok_is("spin") != 0:\n                kind = 48\n',
    "parse op names"
)

# 4. Journal parser: local rx_, ry_, rz_
rep(
    "            px_: f64 = 0.0\n            py_: f64 = 0.0\n            pz_: f64 = 0.0\n",
    "            px_: f64 = 0.0\n            py_: f64 = 0.0\n            pz_: f64 = 0.0\n"
    "            rx_: f64 = 0.0\n            ry_: f64 = 0.0\n            rz_: f64 = 0.0\n",
    "parse local rx/ry/rz"
)

# 5. Journal parser: new key ids (rx=34, ry=35, rz=36, i=37, p=38)
rep(
    "                elif kl == 1 and k0 == 103:\n                    kid = 33\n",
    "                elif kl == 1 and k0 == 103:\n                    kid = 33\n"
    "                elif kl == 2 and k0 == 114 and k1 == 120:\n                    kid = 34\n"
    "                elif kl == 2 and k0 == 114 and k1 == 121:\n                    kid = 35\n"
    "                elif kl == 2 and k0 == 114 and k1 == 122:\n                    kid = 36\n"
    "                elif kl == 1 and k0 == 105:\n                    kid = 37\n"
    "                elif kl == 1 and k0 == 112:\n                    kid = 38\n",
    "parse key ids"
)

# 6. Journal parser: assign new key values
rep(
    "                    if kid == 2 or kid == 5 or kid == 8 or kid == 12 or kid == 15 or kid == 19 or kid == 24 or kid == 27 or kid == 31:\n                        a = num_val\n"
    "                    elif kid == 3 or kid == 6 or kid == 9 or kid == 13:\n                        b = num_val\n"
    "                    elif kid == 4 or kid == 7 or kid == 10 or kid == 14 or kid == 22 or kid == 23:\n                        c = num_val\n"
    "                    elif kid == 11 or kid == 20 or kid == 21 or kid == 30 or kid == 32 or kid == 33:\n                        d = num_val\n"
    "                    elif kid == 16 or kid == 25:\n                        px_ = num_val\n"
    "                    elif kid == 17 or kid == 26:\n                        py_ = num_val\n"
    "                    elif kid == 18:\n                        pz_ = num_val\n",
    "                    if kid == 2 or kid == 5 or kid == 8 or kid == 12 or kid == 15 or kid == 19 or kid == 24 or kid == 27 or kid == 31 or kid == 37:\n                        a = num_val\n"
    "                    elif kid == 3 or kid == 6 or kid == 9 or kid == 13 or kid == 38:\n                        b = num_val\n"
    "                    elif kid == 4 or kid == 7 or kid == 10 or kid == 14 or kid == 22 or kid == 23:\n                        c = num_val\n"
    "                    elif kid == 11 or kid == 20 or kid == 21 or kid == 30 or kid == 32 or kid == 33:\n                        d = num_val\n"
    "                    elif kid == 16 or kid == 25:\n                        px_ = num_val\n"
    "                    elif kid == 17 or kid == 26:\n                        py_ = num_val\n"
    "                    elif kid == 18:\n                        pz_ = num_val\n"
    "                    elif kid == 34:\n                        rx_ = num_val\n"
    "                    elif kid == 35:\n                        ry_ = num_val\n"
    "                    elif kid == 36:\n                        rz_ = num_val\n",
    "parse key assign"
)

# 7. Journal parser: is_add and name validation for ops 42..48
rep(
    "            if kind == 1 or kind == 8 or kind == 9 or kind == 25 or kind == 28 or kind == 29 or kind == 33:\n                is_add = 1\n"
    "            if err_line == 0 and kind != 0 and nops < MAXOPS:\n"
    "                if is_add != 0 or (kind >= 2 and kind <= 4) or kind == 7 or (kind >= 10 and kind <= 32) or (kind >= 37 and kind <= 41):\n",
    "            if kind == 1 or kind == 8 or kind == 9 or kind == 25 or kind == 28 or kind == 29 or kind == 33 or kind == 46 or kind == 47:\n                is_add = 1\n"
    "            if err_line == 0 and kind != 0 and nops < MAXOPS:\n"
    "                if is_add != 0 or (kind >= 2 and kind <= 4) or kind == 7 or (kind >= 10 and kind <= 32) or (kind >= 37 and kind <= 48):\n",
    "parse is_add & kind range"
)

rep(
    "                            if kind != 25 and kind != 33 and (a <= 0.0 or b <= 0.0 or c <= 0.0):\n",
    "                            if kind != 25 and kind != 33 and kind != 46 and kind != 47 and (a <= 0.0 or b <= 0.0 or c <= 0.0):\n",
    "parse add size skip"
)

rep(
    "                op_x[nops] = px_\n                op_y[nops] = py_\n                op_z[nops] = pz_\n",
    "                op_x[nops] = px_\n                op_y[nops] = py_\n                op_z[nops] = pz_\n"
    "                op_rx[nops] = rx_\n                op_ry[nops] = ry_\n                op_rz[nops] = rz_\n",
    "store op_rx/ry/rz"
)

# 8. State arrays for keyframes, base transforms, panel_tab, cam_view, F12
rep(
    "omod_p1: f64[256]\nomod_p2: f64[256]\n",
    "omod_p1: f64[256]\nomod_p2: f64[256]\n"
    "ob_rx: f64[64]\nob_ry: f64[64]\nob_rz: f64[64]\n"
    "ob_sx: f64[64]\nob_sy: f64[64]\nob_sz: f64[64]\n"
    "kf_obj: u16[512]\nkf_fr: u16[512]\n"
    "kf_px: f64[512]\nkf_py: f64[512]\nkf_pz: f64[512]\n"
    "kf_rx: f64[512]\nkf_ry: f64[512]\nkf_rz: f64[512]\n"
    "kf_sx: f64[512]\nkf_sy: f64[512]\nkf_sz: f64[512]\n"
    "nkf: u64\n"
    "cur_frame: u64 = 1\nanim_play: u64 = 0\nanim_last_tsc: u64 = 0\ntl_scrub: u64 = 0\n"
    "panel_tab: u64 = 0\ncam_view: u64 = 0\n"
    "f12_mode: u64 = 0\nf12_jx: f64 = 0.0\nf12_jy: f64 = 0.0\n"
    "f12_acc: u64 = 0\nf12_ppm: u64 = 0\n"
    "smap_lit_lx: f64 = 0.0\nsmap_lit_ly: f64 = 0.0\nsmap_lit_lz: f64 = 0.0\n"
    "shad_lit_lx: f64 = 0.0\nshad_lit_ly: f64 = 0.0\nshad_lit_lz: f64 = 0.0\n",
    "stage14 globals"
)

# 9. Helper functions: make_cam, make_light, find_active_cam, find_active_light, do_spin_obj, apply_anim_frame
helpers = '''
def make_cam(o: u64):
    obj_reserve_v(o, 16)
    obj_reserve_f(o, 16)
    onv[o] = 9
    onf[o] = 0
    otype[o] = 9
    # body back (z=+0.25) and lens frustum front (z=-0.35), tilted -14 deg pitch toward origin
    setv(o, 0, 0.0 - 0.22, 0.0 - 0.16, 0.25)
    setv(o, 1, 0.22, 0.0 - 0.16, 0.25)
    setv(o, 2, 0.22, 0.16, 0.25)
    setv(o, 3, 0.0 - 0.22, 0.16, 0.25)
    setv(o, 4, 0.0 - 0.38, 0.0 - 0.28, 0.0 - 0.35)
    setv(o, 5, 0.38, 0.0 - 0.28, 0.0 - 0.35)
    setv(o, 6, 0.38, 0.28, 0.0 - 0.35)
    setv(o, 7, 0.0 - 0.38, 0.28, 0.0 - 0.35)
    setv(o, 8, 0.0, 0.36, 0.0 - 0.10)
    # tilt down 14 deg around X so camera looks nicely at scene center
    ang: f64 = (0.0 - 14.0) * PI / 180.0
    cs = kcos(ang)
    sn = ksin(ang)
    vi: u64 = 0
    while vi < 9:
        vy = gy(o, vi)
        vz = gz(o, vi)
        setv(o, vi, gx(o, vi), vy * cs - vz * sn, vy * sn + vz * cs)
        vi += 1
    add_f4(o, 0, 3, 2, 1, 0)
    add_f4(o, 0, 1, 5, 4, 0)
    add_f4(o, 1, 2, 6, 5, 0)
    add_f4(o, 2, 3, 7, 6, 0)
    add_f4(o, 3, 0, 4, 7, 0)
    add_f3(o, 3, 2, 8, 0)
    add_f3(o, 2, 6, 8, 0)
    add_f3(o, 7, 3, 8, 0)
    gen_box_uvs(o)

def make_light(o: u64):
    obj_reserve_v(o, 16)
    obj_reserve_f(o, 16)
    onv[o] = 6
    onf[o] = 0
    otype[o] = 10
    r: f64 = 0.32
    setv(o, 0, 0.0, r, 0.0)
    setv(o, 1, r, 0.0, 0.0)
    setv(o, 2, 0.0, 0.0, r)
    setv(o, 3, 0.0 - r, 0.0, 0.0)
    setv(o, 4, 0.0, 0.0, 0.0 - r)
    setv(o, 5, 0.0, 0.0 - r, 0.0)
    add_f3(o, 0, 2, 1, 0)
    add_f3(o, 0, 3, 2, 0)
    add_f3(o, 0, 4, 3, 0)
    add_f3(o, 0, 1, 4, 0)
    add_f3(o, 5, 1, 2, 0)
    add_f3(o, 5, 2, 3, 0)
    add_f3(o, 5, 3, 4, 0)
    add_f3(o, 5, 4, 1, 0)
    gen_box_uvs(o)

def find_active_cam() -> u64:
    if sel != 999 and sel < nnames and obj_on[sel] != 0 and ohid[sel] == 0 and otype[sel] == 9:
        return sel
    o: u64 = 0
    while o < nnames:
        if obj_on[o] != 0 and ohid[o] == 0 and otype[o] == 9:
            return o
        o += 1
    return 999

def find_active_light() -> u64:
    if sel != 999 and sel < nnames and obj_on[sel] != 0 and ohid[sel] == 0 and otype[sel] == 10:
        return sel
    o: u64 = 0
    while o < nnames:
        if obj_on[o] != 0 and ohid[o] == 0 and otype[o] == 10:
            return o
        o += 1
    return 999

def do_spin_obj(o: u64, f: u64, steps: u64):
    if f >= onf[o]:
        return
    if steps < 3:
        steps = 8
    if steps > 24:
        steps = 24
    fn = gfn(o, f)
    if fn < 3:
        return
    nv0 = onv[o]
    if nv0 + steps * fn > MAXV or onf[o] + steps * fn > MAXF:
        return
    obj_reserve_v(o, nv0 + steps * fn)
    obj_reserve_f(o, onf[o] + steps * fn)
    px0: f64[4]
    py0: f64[4]
    pz0: f64[4]
    k: u64 = 0
    while k < fn:
        vi = gfv(o, f, k)
        px0[k] = gx(o, vi)
        py0[k] = gy(o, vi)
        pz0[k] = gz(o, vi)
        k += 1
    s: u64 = 0
    while s < steps:
        ang: f64 = f64(s) * 2.0 * PI / f64(steps)
        cs = kcos(ang)
        sn = ksin(ang)
        k = 0
        while k < fn:
            setv(o, nv0 + s * fn + k, px0[k] * cs + pz0[k] * sn, py0[k], pz0[k] * cs - px0[k] * sn)
            k += 1
        s += 1
    onv[o] = nv0 + steps * fn
    s = 0
    while s < steps:
        ns = (s + 1) % steps
        k = 0
        while k < fn:
            nk = (k + 1) % fn
            add_f4(o, nv0 + s * fn + k, nv0 + s * fn + nk, nv0 + ns * fn + nk, nv0 + ns * fn + k, 1)
            k += 1
        s += 1
    gen_box_uvs(o)

def apply_anim_frame(fr: u64):
    if nkf == 0:
        return
    o: u64 = 0
    while o < nnames:
        if obj_on[o] != 0 and onv[o] > 0:
            k0: u64 = 9999
            k1: u64 = 9999
            ki: u64 = 0
            while ki < nkf:
                if u64(kf_obj[ki]) == o:
                    kfr = u64(kf_fr[ki])
                    if kfr <= fr:
                        if k0 == 9999 or kfr >= u64(kf_fr[k0]):
                            k0 = ki
                    if kfr >= fr:
                        if k1 == 9999 or kfr <= u64(kf_fr[k1]):
                            k1 = ki
                ki += 1
            if k0 != 9999 or k1 != 9999:
                if k0 == 9999:
                    k0 = k1
                if k1 == 9999:
                    k1 = k0
                t: f64 = 0.0
                if k0 != k1 and kf_fr[k1] > kf_fr[k0]:
                    t = f64(fr - u64(kf_fr[k0])) / f64(u64(kf_fr[k1]) - u64(kf_fr[k0]))
                tx = kf_px[k0] + (kf_px[k1] - kf_px[k0]) * t
                ty = kf_py[k0] + (kf_py[k1] - kf_py[k0]) * t
                tz = kf_pz[k0] + (kf_pz[k1] - kf_pz[k0]) * t
                trx = kf_rx[k0] + (kf_rx[k1] - kf_rx[k0]) * t
                try_ = kf_ry[k0] + (kf_ry[k1] - kf_ry[k0]) * t
                trz = kf_rz[k0] + (kf_rz[k1] - kf_rz[k0]) * t
                tsx = kf_sx[k0] + (kf_sx[k1] - kf_sx[k0]) * t
                tsy = kf_sy[k0] + (kf_sy[k1] - kf_sy[k0]) * t
                tsz = kf_sz[k0] + (kf_sz[k1] - kf_sz[k0]) * t
                dsx: f64 = 1.0
                dsy: f64 = 1.0
                dsz: f64 = 1.0
                if kabs(ob_sx[o]) > 0.0001:
                    dsx = tsx / ob_sx[o]
                if kabs(ob_sy[o]) > 0.0001:
                    dsy = tsy / ob_sy[o]
                if kabs(ob_sz[o]) > 0.0001:
                    dsz = tsz / ob_sz[o]
                drx = (trx - ob_rx[o]) * PI / 180.0
                dry = (try_ - ob_ry[o]) * PI / 180.0
                drz = (trz - ob_rz[o]) * PI / 180.0
                cx = centroid(o, 0)
                cy = centroid(o, 1)
                cz = centroid(o, 2)
                csx = kcos(drx)
                snx = ksin(drx)
                csy = kcos(dry)
                sny = ksin(dry)
                csz = kcos(drz)
                snz = ksin(drz)
                v: u64 = 0
                nv = onv[o]
                while v < nv:
                    x = (gx(o, v) - cx) * dsx
                    y = (gy(o, v) - cy) * dsy
                    z = (gz(o, v) - cz) * dsz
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
                    setv(o, v, tx + x, ty + y, tz + z)
                    v += 1
        o += 1
'''

rep(
    "def eval_modifiers_obj(o: u64):\n",
    helpers + "\ndef eval_modifiers_obj(o: u64):\n",
    "stage14 helper functions"
)

# 10. replay(): init nkf, ob_rx/ry/rz, ob_sx/sy/sz
rep(
    "    arena_v_top = 0\n    arena_f_top = 0\n    i: u64 = 0\n",
    "    arena_v_top = 0\n    arena_f_top = 0\n    nkf = 0\n    i: u64 = 0\n",
    "replay init nkf"
)

rep(
    "        omod_n[i] = 0\n        i += 1\n",
    "        omod_n[i] = 0\n"
    "        ob_rx[i] = 0.0\n        ob_ry[i] = 0.0\n        ob_rz[i] = 0.0\n"
    "        ob_sx[i] = 1.0\n        ob_sy[i] = 1.0\n        ob_sz[i] = 1.0\n"
    "        i += 1\n",
    "replay init ob_*"
)

# 11. replay(): track rotate/scale into ob_rx/ry/rz and ob_sx/sy/sz, and handle ops 42..48
rep(
    "            elif k == 41 and obj_on[o] != 0:\n"
    "                otex[o] = u8(u64(op_a[i]) % 4)\n"
    "                live_ops += 1\n",
    "            elif k == 41 and obj_on[o] != 0:\n"
    "                otex[o] = u8(u64(op_a[i]) % 4)\n"
    "                live_ops += 1\n"
    "            elif k == 42 and obj_on[o] != 0:\n"
    "                ms = u64(op_a[i])\n"
    "                if ms < omod_n[o]:\n"
    "                    mi = ms\n"
    "                    while mi + 1 < omod_n[o]:\n"
    "                        omod_t[o * 4 + mi] = omod_t[o * 4 + mi + 1]\n"
    "                        omod_on[o * 4 + mi] = omod_on[o * 4 + mi + 1]\n"
    "                        omod_p1[o * 4 + mi] = omod_p1[o * 4 + mi + 1]\n"
    "                        omod_p2[o * 4 + mi] = omod_p2[o * 4 + mi + 1]\n"
    "                        mi += 1\n"
    "                    omod_n[o] = omod_n[o] - 1\n"
    "                live_ops += 1\n"
    "            elif k == 43 and obj_on[o] != 0:\n"
    "                ms = u64(op_a[i])\n"
    "                mn = omod_n[o]\n"
    "                if ms < mn:\n"
    "                    sw: u64 = 999\n"
    "                    if op_b[i] < 0.0 and ms > 0:\n"
    "                        sw = ms - 1\n"
    "                    elif op_b[i] > 0.0 and ms + 1 < mn:\n"
    "                        sw = ms + 1\n"
    "                    if sw != 999:\n"
    "                        ia = o * 4 + ms\n"
    "                        ib = o * 4 + sw\n"
    "                        tt = omod_t[ia]\n"
    "                        omod_t[ia] = omod_t[ib]\n"
    "                        omod_t[ib] = tt\n"
    "                        to = omod_on[ia]\n"
    "                        omod_on[ia] = omod_on[ib]\n"
    "                        omod_on[ib] = to\n"
    "                        tp1 = omod_p1[ia]\n"
    "                        omod_p1[ia] = omod_p1[ib]\n"
    "                        omod_p1[ib] = tp1\n"
    "                        tp2 = omod_p2[ia]\n"
    "                        omod_p2[ia] = omod_p2[ib]\n"
    "                        omod_p2[ib] = tp2\n"
    "                live_ops += 1\n"
    "            elif k == 44 and obj_on[o] != 0:\n"
    "                ms = u64(op_a[i])\n"
    "                if ms < omod_n[o]:\n"
    "                    idx = o * 4 + ms\n"
    "                    if op_b[i] > 1.5:\n"
    "                        omod_p2[idx] = op_d[i]\n"
    "                    else:\n"
    "                        omod_p1[idx] = op_d[i]\n"
    "                live_ops += 1\n"
    "            elif k == 45 and obj_on[o] != 0:\n"
    "                kfr = u64(op_d[i])\n"
    "                if kfr < 1:\n"
    "                    kfr = 1\n"
    "                if kfr > ANIM_END:\n"
    "                    kfr = ANIM_END\n"
    "                kidx: u64 = 9999\n"
    "                ki: u64 = 0\n"
    "                while ki < nkf:\n"
    "                    if u64(kf_obj[ki]) == o and u64(kf_fr[ki]) == kfr:\n"
    "                        kidx = ki\n"
    "                    ki += 1\n"
    "                if kidx == 9999 and nkf < MAXKF:\n"
    "                    kidx = nkf\n"
    "                    nkf += 1\n"
    "                if kidx < MAXKF:\n"
    "                    kf_obj[kidx] = u16(o)\n"
    "                    kf_fr[kidx] = u16(kfr)\n"
    "                    kf_px[kidx] = op_x[i]\n"
    "                    kf_py[kidx] = op_y[i]\n"
    "                    kf_pz[kidx] = op_z[i]\n"
    "                    kf_rx[kidx] = op_rx[i]\n"
    "                    kf_ry[kidx] = op_ry[i]\n"
    "                    kf_rz[kidx] = op_rz[i]\n"
    "                    ksx = op_a[i]\n"
    "                    ksy = op_b[i]\n"
    "                    ksz = op_c[i]\n"
    "                    if ksx == 0.0:\n"
    "                        ksx = 1.0\n"
    "                    if ksy == 0.0:\n"
    "                        ksy = 1.0\n"
    "                    if ksz == 0.0:\n"
    "                        ksz = 1.0\n"
    "                    kf_sx[kidx] = ksx\n"
    "                    kf_sy[kidx] = ksy\n"
    "                    kf_sz[kidx] = ksz\n"
    "                live_ops += 1\n"
    "            elif k == 46:\n"
    "                make_cam(o)\n"
    "                v0 = 0\n"
    "                while v0 < onv[o]:\n"
    "                    setv(o, v0, gx(o, v0) + op_x[i], gy(o, v0) + op_y[i], gz(o, v0) + op_z[i])\n"
    "                    v0 += 1\n"
    "                ocol_idx[o] = 7\n"
    "                ocol[o] = 0x70A8D8\n"
    "                osmooth[o] = 0\n"
    "                omat[o] = 0\n"
    "                obj_on[o] = 1\n"
    "                nobj += 1\n"
    "                live_ops += 1\n"
    "            elif k == 47:\n"
    "                make_light(o)\n"
    "                v0 = 0\n"
    "                while v0 < onv[o]:\n"
    "                    setv(o, v0, gx(o, v0) + op_x[i], gy(o, v0) + op_y[i], gz(o, v0) + op_z[i])\n"
    "                    v0 += 1\n"
    "                ocol_idx[o] = 3\n"
    "                ocol[o] = 0xFFEE66\n"
    "                osmooth[o] = 0\n"
    "                omat[o] = 0\n"
    "                obj_on[o] = 1\n"
    "                nobj += 1\n"
    "                live_ops += 1\n"
    "            elif k == 48 and obj_on[o] != 0:\n"
    "                do_spin_obj(o, u64(op_d[i]), u64(op_a[i]))\n"
    "                live_ops += 1\n",
    "replay ops 42..48"
)

# Track ob_rx/ry/rz on rotate (k==3) and ob_sx/sy/sz on scale (k==4)
rep(
    "                if op_b[i] != 0.0:\n"
    "                        setv(o, v, cx + x * cs + z * sn, cy + y, cz + z * cs - x * sn)\n"
    "                    elif op_a[i] != 0.0:\n"
    "                        setv(o, v, cx + x, cy + y * cs - z * sn, cz + y * sn + z * cs)\n"
    "                    else:\n"
    "                        setv(o, v, cx + x * cs - y * sn, cy + x * sn + y * cs, cz + z)\n"
    "                    v += 1\n"
    "                live_ops += 1\n",
    "                if op_b[i] != 0.0:\n"
    "                        setv(o, v, cx + x * cs + z * sn, cy + y, cz + z * cs - x * sn)\n"
    "                    elif op_a[i] != 0.0:\n"
    "                        setv(o, v, cx + x, cy + y * cs - z * sn, cz + y * sn + z * cs)\n"
    "                    else:\n"
    "                        setv(o, v, cx + x * cs - y * sn, cy + x * sn + y * cs, cz + z)\n"
    "                    v += 1\n"
    "                if op_b[i] != 0.0:\n"
    "                    ob_ry[o] = ob_ry[o] + op_d[i]\n"
    "                elif op_a[i] != 0.0:\n"
    "                    ob_rx[o] = ob_rx[o] + op_d[i]\n"
    "                else:\n"
    "                    ob_rz[o] = ob_rz[o] + op_d[i]\n"
    "                live_ops += 1\n",
    "track rotate in ob_r*"
)

rep(
    "                while v < onv[o]:\n"
    "                    setv(o, v, cx + (gx(o, v) - cx) * op_a[i], cy + (gy(o, v) - cy) * op_b[i], cz + (gz(o, v) - cz) * op_c[i])\n"
    "                    v += 1\n"
    "                live_ops += 1\n",
    "                while v < onv[o]:\n"
    "                    setv(o, v, cx + (gx(o, v) - cx) * op_a[i], cy + (gy(o, v) - cy) * op_b[i], cz + (gz(o, v) - cz) * op_c[i])\n"
    "                    v += 1\n"
    "                ob_sx[o] = ob_sx[o] * op_a[i]\n"
    "                ob_sy[o] = ob_sy[o] * op_b[i]\n"
    "                ob_sz[o] = ob_sz[o] * op_c[i]\n"
    "                live_ops += 1\n",
    "track scale in ob_s*"
)

# Call apply_anim_frame(cur_frame) at end of replay()
rep(
    "    while mo < nnames:\n        if obj_on[mo] != 0 and omod_n[mo] > 0:\n            eval_modifiers_obj(mo)\n        mo += 1\n",
    "    while mo < nnames:\n        if obj_on[mo] != 0 and omod_n[mo] > 0:\n            eval_modifiers_obj(mo)\n        mo += 1\n    apply_anim_frame(cur_frame)\n",
    "replay apply_anim_frame"
)

# 12. Add c_ry to camera basis & projections
rep(
    "c_rx: f64\nc_rz: f64\n",
    "c_rx: f64\nc_ry: f64\nc_rz: f64\n",
    "c_ry decl"
)
rep(
    "    vx: f64 = wx * c_rx + wz * c_rz\n",
    "    vx: f64 = wx * c_rx + wy * c_ry + wz * c_rz\n",
    "proj_x c_ry"
)
rep(
    "\n        pvx[v] = c_cx + (wx * c_rx + wz * c_rz) * inv_d\n",
    "\n        pvx[v] = c_cx + (wx * c_rx + wy * c_ry + wz * c_rz) * inv_d\n",
    "draw_obj c_ry"
)
rep(
    "                pvx[v] = c_cx + (wx * c_rx + wz * c_rz) * inv_d\n",
    "                pvx[v] = c_cx + (wx * c_rx + wy * c_ry + wz * c_rz) * inv_d\n",
    "draw_shadows c_ry"
)

# 13. clear_ss(): respect TIMELINE_H and richer studio gradient in f12_mode
rep(
    "    y: u64 = TOPBAR\n    y1: u64 = SH - STATUS_H\n    vh: f64 = f64(y1 - TOPBAR)\n    while y < y1:\n        t: f64 = f64(y - TOPBAR) / vh\n        r: u64 = u64(30.0 + 22.0 * t)\n        g: u64 = u64(34.0 + 24.0 * t)\n        b: u64 = u64(46.0 + 26.0 * t)\n",
    "    y: u64 = TOPBAR\n    y1: u64 = SH - STATUS_H - TIMELINE_H\n    vh: f64 = f64(y1 - TOPBAR)\n    while y < y1:\n        t: f64 = f64(y - TOPBAR) / vh\n        r: u64 = u64(30.0 + 22.0 * t)\n        g: u64 = u64(34.0 + 24.0 * t)\n        b: u64 = u64(46.0 + 26.0 * t)\n"
    "        if f12_mode != 0:\n"
    "            r = u64(24.0 + 36.0 * t)\n"
    "            g = u64(30.0 + 42.0 * t)\n"
    "            b = u64(44.0 + 54.0 * t)\n",
    "clear_ss timeline + f12"
)

# 14. draw_obj(): skip selection tint in f12_mode; skip helper meshes in f12_mode / active cam in cam_view
rep(
    "def draw_obj(o: u64):\n    base = ocol[o]\n    if (o == sel or osel[o] != 0) and edit_mode == 0:\n        base = mix(base, 0xFFFFFF, 0.18)\n",
    "def draw_obj(o: u64):\n"
    "    if f12_mode != 0 and (otype[o] == 9 or otype[o] == 10):\n        return\n"
    "    if cam_view != 0 and o == find_active_cam():\n        return\n"
    "    base = ocol[o]\n"
    "    if f12_mode == 0 and (o == sel or osel[o] != 0) and edit_mode == 0:\n        base = mix(base, 0xFFFFFF, 0.18)\n",
    "draw_obj cam/light/f12"
)

# 15. setup_camera(): support cam_view (active Camera object), Light object direction, TIMELINE_H, and f12_mode jitter
rep(
    "    c_rx = cy_\n"
    "    c_rz = 0.0 - sy_\n"
    "    c_ux = (0.0 - sp) * sy_\n"
    "    c_uy = cp\n"
    "    c_uz = (0.0 - sp) * cy_\n"
    "    c_fx = (0.0 - cp) * sy_\n"
    "    c_fy = 0.0 - sp\n"
    "    c_fz = (0.0 - cp) * cy_\n"
    "    c_dist = d\n"
    "    c_focal = f64(SH - TOPBAR - STATUS_H) * 1.25\n"
    "    # centre the view in the viewport area right of the panel\n"
    "    c_cx = f64(PANEL + SW) / 2.0\n"
    "    c_cy = f64(TOPBAR + SH - STATUS_H) / 2.0\n"
    "    lang: f64 = (42.0 + lit_yaw) * PI / 180.0\n"
    "    lit_lx = 0.60 * ksin(lang)\n"
    "    lit_ly = 0.80\n"
    "    lit_lz = 0.60 * kcos(lang)\n"
    "    ll: f64 = sqrt(lit_lx * lit_lx + lit_ly * lit_ly + lit_lz * lit_lz)\n"
    "    lit_lx = lit_lx / ll\n"
    "    lit_ly = lit_ly / ll\n"
    "    lit_lz = lit_lz / ll\n",
    "    c_rx = cy_\n"
    "    c_ry = 0.0\n"
    "    c_rz = 0.0 - sy_\n"
    "    c_ux = (0.0 - sp) * sy_\n"
    "    c_uy = cp\n"
    "    c_uz = (0.0 - sp) * cy_\n"
    "    c_fx = (0.0 - cp) * sy_\n"
    "    c_fy = 0.0 - sp\n"
    "    c_fz = (0.0 - cp) * cy_\n"
    "    c_dist = d\n"
    "    c_focal = f64(SH - TOPBAR - STATUS_H) * 1.25\n"
    "    c_cx = f64(PANEL + SW) / 2.0\n"
    "    c_cy = f64(TOPBAR + SH - STATUS_H) / 2.0\n"
    "    if cam_view != 0:\n"
    "        co = find_active_cam()\n"
    "        if co != 999 and onv[co] >= 9:\n"
    "            c_ex = (gx(co, 0) + gx(co, 1) + gx(co, 2) + gx(co, 3)) * 0.25\n"
    "            c_ey = (gy(co, 0) + gy(co, 1) + gy(co, 2) + gy(co, 3)) * 0.25\n"
    "            c_ez = (gz(co, 0) + gz(co, 1) + gz(co, 2) + gz(co, 3)) * 0.25\n"
    "            fx_ = (gx(co, 4) + gx(co, 5) + gx(co, 6) + gx(co, 7)) * 0.25 - c_ex\n"
    "            fy_ = (gy(co, 4) + gy(co, 5) + gy(co, 6) + gy(co, 7)) * 0.25 - c_ey\n"
    "            fz_ = (gz(co, 4) + gz(co, 5) + gz(co, 6) + gz(co, 7)) * 0.25 - c_ez\n"
    "            fl_ = sqrt(fx_ * fx_ + fy_ * fy_ + fz_ * fz_)\n"
    "            if fl_ > 0.0001:\n"
    "                c_fx = fx_ / fl_\n"
    "                c_fy = fy_ / fl_\n"
    "                c_fz = fz_ / fl_\n"
    "            ux_ = gx(co, 8) - c_ex\n"
    "            uy_ = gy(co, 8) - c_ey\n"
    "            uz_ = gz(co, 8) - c_ez\n"
    "            rx_ = c_fy * uz_ - c_fz * uy_\n"
    "            ry_ = c_fz * ux_ - c_fx * uz_\n"
    "            rz_ = c_fx * uy_ - c_fy * ux_\n"
    "            rl_ = sqrt(rx_ * rx_ + ry_ * ry_ + rz_ * rz_)\n"
    "            if rl_ > 0.0001:\n"
    "                c_rx = rx_ / rl_\n"
    "                c_ry = ry_ / rl_\n"
    "                c_rz = rz_ / rl_\n"
    "            ux2 = c_ry * c_fz - c_rz * c_fy\n"
    "            uy2 = c_rz * c_fx - c_rx * c_fz\n"
    "            uz2 = c_rx * c_fy - c_ry * c_fx\n"
    "            ul2 = sqrt(ux2 * ux2 + uy2 * uy2 + uz2 * uz2)\n"
    "            if ul2 > 0.0001:\n"
    "                c_ux = ux2 / ul2\n"
    "                c_uy = uy2 / ul2\n"
    "                c_uz = uz2 / ul2\n"
    "    if f12_mode != 0:\n"
    "        c_focal = 450.0 * 1.25\n"
    "        c_cx = 194.0 + 300.0 + f12_jx\n"
    "        c_cy = 46.0 + 225.0 + f12_jy\n"
    "    lo = find_active_light()\n"
    "    if lo != 999:\n"
    "        lit_lx = centroid(lo, 0)\n"
    "        lit_ly = centroid(lo, 1)\n"
    "        lit_lz = centroid(lo, 2)\n"
    "        if lit_ly < 0.25:\n"
    "            lit_ly = 0.25\n"
    "    else:\n"
    "        lang: f64 = (42.0 + lit_yaw) * PI / 180.0\n"
    "        lit_lx = 0.60 * ksin(lang)\n"
    "        lit_ly = 0.80\n"
    "        lit_lz = 0.60 * kcos(lang)\n"
    "    ll: f64 = sqrt(lit_lx * lit_lx + lit_ly * lit_ly + lit_lz * lit_lz)\n"
    "    if ll < 0.001:\n"
    "        lit_lx = 0.4\n"
    "        lit_ly = 0.8\n"
    "        lit_lz = 0.4\n"
    "        ll = sqrt(lit_lx * lit_lx + lit_ly * lit_ly + lit_lz * lit_lz)\n"
    "    lit_lx = lit_lx / ll\n"
    "    lit_ly = lit_ly / ll\n"
    "    lit_lz = lit_lz / ll\n",
    "setup_camera cam_view + light + f12"
)

# 16. downsample(): stop at KH - STATUS_H - TIMELINE_H
rep(
    "    y0: u64 = TOPBAR\n    y1: u64 = KH - STATUS_H\n",
    "    y0: u64 = TOPBAR\n    y1: u64 = KH - STATUS_H - TIMELINE_H\n",
    "downsample timeline"
)

# 17. Shadows: skip cam/light objects and detect light vector changes
rep(
    "    if shad_dirty != 0 or shad_lit_yaw != lit_yaw:\n        update_shadow_cache()\n",
    "    if shad_dirty != 0 or shad_lit_yaw != lit_yaw or shad_lit_lx != lit_lx or shad_lit_ly != lit_ly or shad_lit_lz != lit_lz:\n"
    "        update_shadow_cache()\n"
    "        shad_lit_lx = lit_lx\n"
    "        shad_lit_ly = lit_ly\n"
    "        shad_lit_lz = lit_lz\n",
    "draw_shadows light change"
)

rep(
    "    if smap_dirty == 0 and shad_dirty == 0 and smap_lit_yaw == lit_yaw:\n        return\n",
    "    if smap_dirty == 0 and shad_dirty == 0 and smap_lit_yaw == lit_yaw and smap_lit_lx == lit_lx and smap_lit_ly == lit_ly and smap_lit_lz == lit_lz:\n        return\n",
    "build_shadow_map light change"
)

rep(
    "    smap_dirty = 0\n    smap_lit_yaw = lit_yaw\n",
    "    smap_dirty = 0\n    smap_lit_yaw = lit_yaw\n    smap_lit_lx = lit_lx\n    smap_lit_ly = lit_ly\n    smap_lit_lz = lit_lz\n",
    "build_shadow_map save light"
)

# Skip otype 9/10 in shadow map & ground shadows
src = src.replace(
    "    o: u64 = 0\n    while o < nnames:\n        if obj_on[o] != 0 and ohid[o] == 0:\n            v: u64 = 0\n            nv = onv[o]\n            vbase = ov_base[o]\n",
    "    o: u64 = 0\n    while o < nnames:\n        if obj_on[o] != 0 and ohid[o] == 0 and otype[o] != 9 and otype[o] != 10:\n            v: u64 = 0\n            nv = onv[o]\n            vbase = ov_base[o]\n"
)
print("OK: draw_shadows+cache skip cam/light")
rep(
    "    o: u64 = 0\n    while o < nnames:\n        if obj_on[o] != 0 and ohid[o] == 0:\n            v: u64 = 0\n            nv = onv[o]\n            while v < nv:\n                vx = gx(o, v)\n",
    "    o: u64 = 0\n    while o < nnames:\n        if obj_on[o] != 0 and ohid[o] == 0 and otype[o] != 9 and otype[o] != 10:\n            v: u64 = 0\n            nv = onv[o]\n            while v < nv:\n                vx = gx(o, v)\n",
    "smap bounds skip cam/light"
)
rep(
    "    o = 0\n    while o < nnames:\n        if obj_on[o] != 0 and ohid[o] == 0:\n            v = 0\n            nv = onv[o]\n            while v < nv:\n                vx = gx(o, v)\n",
    "    o = 0\n    while o < nnames:\n        if obj_on[o] != 0 and ohid[o] == 0 and otype[o] != 9 and otype[o] != 10:\n            v = 0\n            nv = onv[o]\n            while v < nv:\n                vx = gx(o, v)\n",
    "smap raster skip cam/light"
)

# 18. render(): skip grid in f12_mode
rep(
    "    setup_camera()\n    draw_grid()\n",
    "    setup_camera()\n    if f12_mode == 0:\n        draw_grid()\n",
    "render skip grid in f12"
)

# 19. Action functions: mod_del, mod_move, mod_param, mod_toggle_idx, do_keyframe, set_frame, add_cam, add_light, edit_spin, do_render_f12
stage14_actions = '''
@unsafe
def do_mod_toggle_idx(idx: u64):
    if ensure_sel() == 0:
        return
    if idx >= omod_n[sel]:
        return
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "mod_toggle name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " n=")
    n = put_dec(p, n, idx)
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        set_status("Toggled modifier", 0)

@unsafe
def do_mod_del(idx: u64):
    if ensure_sel() == 0:
        return
    if idx >= omod_n[sel]:
        return
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "mod_del name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " i=")
    n = put_dec(p, n, idx)
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        set_status("Deleted modifier", 0)

@unsafe
def do_mod_move(idx: u64, dir_: f64):
    if ensure_sel() == 0:
        return
    if idx >= omod_n[sel]:
        return
    if dir_ < 0.0 and idx == 0:
        return
    if dir_ > 0.0 and idx + 1 >= omod_n[sel]:
        return
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "mod_move name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " i=")
    n = put_dec(p, n, idx)
    n = put_str(p, n, " p=")
    n = put_num(p, n, dir_)
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        set_status("Reordered modifier", 0)

@unsafe
def do_mod_param(idx: u64, pid: u64, val: f64):
    if ensure_sel() == 0:
        return
    if idx >= omod_n[sel]:
        return
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "mod_param name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " i=")
    n = put_dec(p, n, idx)
    n = put_str(p, n, " p=")
    n = put_dec(p, n, pid)
    n = put_str(p, n, " v=")
    n = put_num(p, n, val)
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        set_status("Updated modifier parameter", 0)

@unsafe
def do_keyframe():
    if ensure_sel() == 0:
        return
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "keyframe name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " f=")
    n = put_dec(p, n, cur_frame)
    n = put_str(p, n, " x=")
    n = put_num(p, n, centroid(sel, 0))
    n = put_str(p, n, " y=")
    n = put_num(p, n, centroid(sel, 1))
    n = put_str(p, n, " z=")
    n = put_num(p, n, centroid(sel, 2))
    n = put_str(p, n, " rx=")
    n = put_num(p, n, ob_rx[sel])
    n = put_str(p, n, " ry=")
    n = put_num(p, n, ob_ry[sel])
    n = put_str(p, n, " rz=")
    n = put_num(p, n, ob_rz[sel])
    n = put_str(p, n, " sx=")
    n = put_num(p, n, ob_sx[sel])
    n = put_str(p, n, " sy=")
    n = put_num(p, n, ob_sy[sel])
    n = put_str(p, n, " sz=")
    n = put_num(p, n, ob_sz[sel])
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        sp = u64(addr(status[0]))
        sn = put_str(sp, 0, "Keyframe inserted at frame ")
        sn = put_dec(sp, sn, cur_frame)
        mem_set8(sp + sn, 0)
        status_warn = 0

@unsafe
def set_frame(fr: u64):
    if fr < 1:
        fr = 1
    if fr > ANIM_END:
        fr = ANIM_END
    cur_frame = fr
    if nkf > 0:
        replay(head)
    sp = u64(addr(status[0]))
    sn = put_str(sp, 0, "Frame ")
    sn = put_dec(sp, sn, cur_frame)
    sn = put_str(sp, sn, "/")
    sn = put_dec(sp, sn, ANIM_END)
    mem_set8(sp + sn, 0)
    status_warn = 0

@unsafe
def do_add_cam():
    added_n += 1
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "add_cam name=cam")
    n = put_dec(p, n, added_n)
    n = put_str(p, n, " x=0 y=2.2 z=6.5")
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        sel = op_obj[head - 1]
        set_status("Added Camera (press 0 for camera view)", 0)

@unsafe
def do_add_light():
    added_n += 1
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "add_light name=light")
    n = put_dec(p, n, added_n)
    n = put_str(p, n, " x=3.5 y=5.0 z=3.5")
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        sel = op_obj[head - 1]
        set_status("Added Light (move to aim shadows)", 0)

@unsafe
def edit_spin():
    if ensure_sel() == 0:
        return
    if sel_f >= onf[sel]:
        sel_f = 0
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "spin name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " f=")
    n = put_dec(p, n, sel_f)
    n = put_str(p, n, " n=8")
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        set_status("Spun face 360 deg (8 steps)", 0)

@unsafe
def do_render_f12():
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
    if find_active_cam() != 999:
        cam_view = 1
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
    hdr = put_str(f12_ppm, 0, "P6\\n600 450\\n255\\n")
    pi: u64 = 0
    while pi < npix * 3:
        ppm[hdr + pi] = u8(u64(acc[pi]) >> 2)
        pi += 1
    total = hdr + npix * 3
    off: u64 = 0
    ok: u64 = 1
    while off < total:
        cn = total - off
        if cn > 32768:
            cn = 32768
        knd: u64 = 8
        if off > 0:
            knd = 10
        if kiln_export(f12_ppm + off, cn, knd) != cn:
            ok = 0
            break
        off += cn
    if ok != 0:
        out("kiln: rendered render.ppm (600x450, ")
        out_u64(total)
        out(" bytes, 4x SSAA)\\n")
        flush()
        set_status("Rendered render.ppm (600x450 4x SSAA)", 0)
    else:
        set_status("Render save failed", 1)
'''

rep(
    "@unsafe\ndef do_mod_toggle():\n",
    stage14_actions + "\n@unsafe\ndef do_mod_toggle():\n",
    "stage14 action functions"
)

# Auto-switch to MODS tab when adding a modifier
rep(
    '    if append_line(p, n) != 0:\n        if mt == 1:\n            set_status("Added Mirror modifier", 0)\n',
    '    if append_line(p, n) != 0:\n        panel_tab = 1\n        if mt == 1:\n            set_status("Added Mirror modifier", 0)\n',
    "auto-switch to MODS tab"
)

# 20. draw_ui(): topbar CAM badge, OBJECTS|MODS tabs + modifier panel, camera viewfinder overlay, timeline strip
rep(
    '    if ortho_mode != 0:\n        rect(436, 7, 56, 18, 0x263D36)\n        draw_text(444, 13, "ORTHO", 0x66EEBB)\n',
    '    if cam_view != 0:\n        rect(436, 7, 56, 18, 0x2A3658)\n        draw_text(446, 13, "CAM", 0x88CCFF)\n'
    '    elif ortho_mode != 0:\n        rect(436, 7, 56, 18, 0x263D36)\n        draw_text(444, 13, "ORTHO", 0x66EEBB)\n',
    "topbar CAM badge"
)

# Replace OBJECTS section (393..455) with OBJECTS | MODS tabs + modifier panel UI + camera frame + timeline strip
old_obj_list = '''    rect(10, 393, PANEL - 20, 1, C_LINE)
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
        elif osel[o] != 0 and edit_mode == 0:
            col2 = 0xFFE088
            rect(8, y - 3, PANEL - 16, 13, 0x283044)
        rect(12, y, 6, 7, ocol[o])
        if ohid[o] != 0:
            draw_text(22, y, name_ptr(o), C_DIM)
            draw_text(PANEL - 30, y, "[H]", C_DIM)
        else:
            draw_text(22, y, name_ptr(o), col2)
        y += 15
        shown += 1
        li += 1
    if first > 0:
        draw_text(PANEL - 18, 400, "^", C_DIM)'''

new_obj_mod_ui = '''    rect(10, 393, PANEL - 20, 1, C_LINE)
    # Tab bar: OBJECTS | MODS
    if panel_tab == 0:
        rect(8, 396, 84, 14, 0x333D58)
        rect(96, 396, 84, 14, 0x1F2433)
        draw_text(14, 400, "OBJECTS", C_ACCENT)
    else:
        rect(8, 396, 84, 14, 0x1F2433)
        rect(96, 396, 84, 14, 0x333D58)
        draw_text(14, 400, "OBJECTS", C_DIM)
    p = u64(addr(tbuf[0]))
    n = put_dec(p, 0, live_count())
    mem_set8(p + n, 0)
    draw_text(72, 400, addr(tbuf[0]), C_TEXT)
    mcol = C_DIM
    if panel_tab == 1:
        mcol = C_ACCENT
    elif sel != 999 and sel < nnames and obj_on[sel] != 0 and omod_n[sel] > 0:
        mcol = 0xFFD24A
    draw_text(104, 400, "MODS", mcol)
    if sel != 999 and sel < nnames and obj_on[sel] != 0 and omod_n[sel] > 0:
        p = u64(addr(tbuf[0]))
        n = put_dec(p, 0, omod_n[sel])
        mem_set8(p + n, 0)
        draw_text(142, 400, addr(tbuf[0]), 0xFFD24A)
    if panel_tab == 0:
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
            elif osel[o] != 0 and edit_mode == 0:
                col2 = 0xFFE088
                rect(8, y - 3, PANEL - 16, 13, 0x283044)
            rect(12, y, 6, 7, ocol[o])
            if ohid[o] != 0:
                draw_text(22, y, name_ptr(o), C_DIM)
                draw_text(PANEL - 30, y, "[H]", C_DIM)
            else:
                draw_text(22, y, name_ptr(o), col2)
            y += 15
            shown += 1
            li += 1
    else:
        # Modifier Panel: quick-add row + up to 4 stacked modifier cards
        rect(8, 412, 28, 12, C_BTN)
        draw_text(12, 415, "+Mr", C_TEXT)
        rect(39, 412, 28, 12, C_BTN)
        draw_text(43, 415, "+Sb", C_TEXT)
        rect(70, 412, 28, 12, C_BTN)
        draw_text(74, 415, "+Ar", C_TEXT)
        rect(101, 412, 28, 12, C_BTN)
        draw_text(105, 415, "+Sl", C_TEXT)
        rect(134, 412, 46, 12, 0x2B4434)
        draw_text(142, 415, "Apply", 0x8FD6A8)
        if sel != 999 and sel < nnames and obj_on[sel] != 0:
            mn = omod_n[sel]
            if mn == 0:
                draw_text(14, 434, "No modifiers", C_DIM)
                draw_text(14, 448, "Click +Mr/Sb/Ar/Sl", C_DIM)
            m_i: u64 = 0
            while m_i < mn:
                ry = 428 + m_i * 26
                idx = sel * 4 + m_i
                mt = u64(omod_t[idx])
                mon = u64(omod_on[idx])
                rect(8, ry, PANEL - 16, 24, 0x1E2332)
                rect(8, ry, PANEL - 16, 1, 0x3A435B)
                # Toggle checkbox
                if mon != 0:
                    rect(11, ry + 3, 10, 8, 0x389858)
                else:
                    rect(11, ry + 3, 10, 8, 0x383E50)
                if mt == 1:
                    draw_text(25, ry + 3, "Mirror", C_TEXT)
                elif mt == 2:
                    draw_text(25, ry + 3, "Subsurf", C_TEXT)
                elif mt == 3:
                    draw_text(25, ry + 3, "Array", C_TEXT)
                else:
                    draw_text(25, ry + 3, "Solidify", C_TEXT)
                # Up, Down, Delete buttons
                rect(128, ry + 2, 13, 10, C_BTN)
                rect(134, ry + 4, 1, 2, C_TEXT)
                rect(133, ry + 6, 3, 2, C_TEXT)
                rect(132, ry + 8, 5, 1, C_TEXT)
                rect(144, ry + 2, 13, 10, C_BTN)
                draw_text(148, ry + 3, "v", C_TEXT)
                rect(161, ry + 2, 15, 10, 0x4E292A)
                draw_text(166, ry + 3, "X", 0xFF8888)
                # Parameter row
                p = u64(addr(tbuf[0]))
                if mt == 1:
                    n = put_str(p, 0, "off ")
                    n = put_num(p, n, omod_p1[idx])
                    mem_set8(p + n, 0)
                    draw_text(12, ry + 14, addr(tbuf[0]), C_DIM)
                    rect(128, ry + 13, 17, 10, C_BTN)
                    draw_text(134, ry + 14, "-", C_TEXT)
                    rect(149, ry + 13, 17, 10, C_BTN)
                    draw_text(155, ry + 14, "+", C_TEXT)
                elif mt == 2:
                    n = put_str(p, 0, "lvl ")
                    n = put_dec(p, n, u64(omod_p1[idx]))
                    mem_set8(p + n, 0)
                    draw_text(12, ry + 14, addr(tbuf[0]), C_DIM)
                    rect(128, ry + 13, 17, 10, C_BTN)
                    draw_text(134, ry + 14, "-", C_TEXT)
                    rect(149, ry + 13, 17, 10, C_BTN)
                    draw_text(155, ry + 14, "+", C_TEXT)
                elif mt == 3:
                    n = put_str(p, 0, "c")
                    n = put_dec(p, n, u64(omod_p1[idx]))
                    mem_set8(p + n, 0)
                    draw_text(12, ry + 14, addr(tbuf[0]), C_DIM)
                    rect(34, ry + 13, 14, 10, C_BTN)
                    draw_text(38, ry + 14, "-", C_TEXT)
                    rect(50, ry + 13, 14, 10, C_BTN)
                    draw_text(54, ry + 14, "+", C_TEXT)
                    n = put_str(p, 0, "d")
                    n = put_num(p, n, omod_p2[idx])
                    mem_set8(p + n, 0)
                    draw_text(70, ry + 14, addr(tbuf[0]), C_DIM)
                    rect(128, ry + 13, 17, 10, C_BTN)
                    draw_text(134, ry + 14, "-", C_TEXT)
                    rect(149, ry + 13, 17, 10, C_BTN)
                    draw_text(155, ry + 14, "+", C_TEXT)
                else:
                    n = put_str(p, 0, "thk ")
                    n = put_num(p, n, omod_p1[idx])
                    mem_set8(p + n, 0)
                    draw_text(12, ry + 14, addr(tbuf[0]), C_DIM)
                    rect(128, ry + 13, 17, 10, C_BTN)
                    draw_text(134, ry + 14, "-", C_TEXT)
                    rect(149, ry + 13, 17, 10, C_BTN)
                    draw_text(155, ry + 14, "+", C_TEXT)
                m_i += 1
        else:
            draw_text(14, 434, "Select an object", C_DIM)
    # Camera Viewfinder overlay when cam_view != 0
    if cam_view != 0:
        rect(194, 46, 600, 2, 0xFFD24A)
        rect(194, 494, 600, 2, 0xFFD24A)
        rect(194, 46, 2, 450, 0xFFD24A)
        rect(792, 46, 2, 450, 0xFFD24A)
        draw_text(204, 54, "CAMERA VIEW  (0: exit, F12: render)", 0xFFD24A)
    # Timeline strip at bottom of viewport (y = KH - STATUS_H - TIMELINE_H .. KH - STATUS_H)
    tly: u64 = KH - STATUS_H - TIMELINE_H
    rect(PANEL + 1, tly, KW - PANEL - 1, TIMELINE_H, 0x1D2230)
    rect(PANEL + 1, tly, KW - PANEL - 1, 1, C_LINE)
    # Play/Pause button
    if anim_play != 0:
        rect(194, tly + 4, 22, 16, 0x2E5A42)
        rect(201, tly + 8, 3, 8, 0x88FFAA)
        rect(207, tly + 8, 3, 8, 0x88FFAA)
    else:
        rect(194, tly + 4, 22, 16, C_BTN)
        rect(202, tly + 8, 2, 8, C_TEXT)
        rect(204, tly + 9, 2, 6, C_TEXT)
        rect(206, tly + 10, 2, 4, C_TEXT)
        rect(208, tly + 11, 2, 2, C_TEXT)
    # Insert Keyframe button
    rect(220, tly + 4, 16, 16, 0x4A3C1E)
    draw_text(225, tly + 9, "I", 0xFFD24A)
    # Frame readout
    p = u64(addr(tbuf[0]))
    n = put_str(p, 0, "F")
    if cur_frame < 10:
        mem_set8(p + n, 48)
        n += 1
    n = put_dec(p, n, cur_frame)
    n = put_str(p, n, "/60")
    mem_set8(p + n, 0)
    draw_text(242, tly + 9, addr(tbuf[0]), C_TEXT)
    # Scrub track (x = 296..788, width 492)
    rect(296, tly + 6, 492, 12, 0x141822)
    rect(296, tly + 11, 492, 2, 0x2E364A)
    tf: u64 = 1
    while tf <= ANIM_END:
        tx_ = 296 + (tf - 1) * 490 / (ANIM_END - 1)
        if tf == 1 or (tf % 5) == 0:
            rect(tx_, tly + 6, 1, 5, 0x4A546E)
        tf += 1
    # Keyframe markers
    ki2: u64 = 0
    while ki2 < nkf:
        kfr = u64(kf_fr[ki2])
        kx_ = 296 + (kfr - 1) * 490 / (ANIM_END - 1)
        if u64(kf_obj[ki2]) == sel:
            rect(kx_ - 2, tly + 8, 5, 8, 0xFFD24A)
        else:
            rect(kx_ - 1, tly + 9, 3, 6, 0x887030)
        ki2 += 1
    # Playhead
    px_h = 296 + (cur_frame - 1) * 490 / (ANIM_END - 1)
    rect(px_h - 1, tly + 3, 3, 18, 0x66EEBB)'''

rep(old_obj_list, new_obj_mod_ui, "draw_ui tabs + modifier panel + cam viewfinder + timeline")

# 21. handle_key(): Space (play when nkf>0, Shift+Space edit), I (keyframe in obj mode, Alt+I import kiln.obj), 0 (cam_view toggle), Alt+C (cam), Alt+L (light), F12 (render), ,/; frame step, Shift+R (edit spin)
rep(
    "    elif e == 0 and code == 0x39:\n        toggle_edit()\n",
    "    elif e == 0 and code == 0x39:\n"
    "        if shift != 0 or nkf == 0:\n"
    "            toggle_edit()\n"
    "        else:\n"
    "            anim_play = 1 - anim_play\n"
    "            anim_last_tsc = rdtsc()\n"
    '            if anim_play != 0:\n                set_status("Animation playing (Space to pause)", 0)\n'
    '            else:\n                set_status("Animation paused", 0)\n',
    "key Space play/edit"
)

rep(
    "    elif e == 0 and code == 0x17:\n"
    "        if edit_mode != 0:\n"
    "            edit_inset()\n"
    "        elif shift != 0:\n"
    "            do_import(1)\n"
    "        else:\n"
    "            do_import(0)\n",
    "    elif e == 0 and code == 0x17:\n"
    "        if edit_mode != 0:\n"
    "            edit_inset()\n"
    "        elif shift != 0:\n"
    "            do_import(1)\n"
    "        elif alt != 0:\n"
    "            do_import(0)\n"
    "        else:\n"
    "            do_keyframe()\n",
    "key I keyframe / Alt+I import"
)

rep(
    "    elif e == 0 and code == 0x0B:\n"
    "        view_yaw = 0.0\n"
    "        view_pitch = 0.0\n"
    "        view_dist = 0.0\n"
    "        view_tx = 0.0\n"
    "        view_ty = 0.0\n"
    "        view_tz = 0.0\n"
    '        set_status("View: Perspective", 0)\n',
    "    elif e == 0 and code == 0x0B:\n"
    "        if shift == 0 and find_active_cam() != 999:\n"
    "            cam_view = 1 - cam_view\n"
    "            if cam_view != 0:\n"
    '                set_status("Camera View (press 0 to exit)", 0)\n'
    "            else:\n"
    '                set_status("Viewport Orbit View", 0)\n'
    "        else:\n"
    "            cam_view = 0\n"
    "            view_yaw = 0.0\n"
    "            view_pitch = 0.0\n"
    "            view_dist = 0.0\n"
    "            view_tx = 0.0\n"
    "            view_ty = 0.0\n"
    "            view_tz = 0.0\n"
    '            set_status("View: Perspective", 0)\n',
    "key 0 camera view"
)

rep(
    "    elif e == 0 and code == 0x2E:\n"
    "        if shift != 0:\n"
    "            edit_subsurf()\n"
    "        else:\n"
    "            add_prim(9)\n",
    "    elif e == 0 and code == 0x2E:\n"
    "        if alt != 0 and edit_mode == 0:\n"
    "            do_add_cam()\n"
    "        elif shift != 0:\n"
    "            edit_subsurf()\n"
    "        else:\n"
    "            add_prim(9)\n",
    "key Alt+C add camera"
)

rep(
    "    elif e == 0 and code == 0x26:\n"
    "        request_load()\n",
    "    elif e == 0 and code == 0x26:\n"
    "        if alt != 0 and edit_mode == 0:\n"
    "            do_add_light()\n"
    "        else:\n"
    "            request_load()\n"
    "    elif e == 0 and code == 0x58:\n"
    "        do_render_f12()\n"
    "    elif e == 0 and code == 0x33:\n"
    "        if shift != 0:\n"
    "            set_frame(1)\n"
    "        elif cur_frame > 1:\n"
    "            set_frame(cur_frame - 1)\n"
    "        else:\n"
    "            set_frame(ANIM_END)\n"
    "    elif e == 0 and code == 0x27:\n"
    "        if cur_frame + 5 <= ANIM_END:\n"
    "            set_frame(cur_frame + 5)\n"
    "        else:\n"
    "            set_frame(ANIM_END)\n"
    "    elif e == 0 and code == 0x28:\n"
    "        if cur_frame < ANIM_END:\n"
    "            set_frame(cur_frame + 1)\n"
    "        else:\n"
    "            set_frame(1)\n",
    "key Alt+L light, F12 render, frame stepping"
)

rep(
    "    elif e == 0 and code == 0x13:\n"
    "        if ctrl != 0:\n"
    "            do_redo()\n"
    "        else:\n"
    "            modal_start(3, 0, 0)\n"
    "            return\n",
    "    elif e == 0 and code == 0x13:\n"
    "        if ctrl != 0:\n"
    "            do_redo()\n"
    "        elif shift != 0 and edit_mode != 0:\n"
    "            edit_spin()\n"
    "        else:\n"
    "            modal_start(3, 0, 0)\n"
    "            return\n",
    "key Shift+R edit spin"
)

# 22. handle_button(): panel tabs, modifier panel clicks, timeline play/key/scrub clicks
panel_click_code = '''        if mx >= 0 and mx < PANEL and my > TOPBAR and my < KH - STATUS_H:
            i: u64 = 0
            while i < NB:
                if mx >= i64(btn_x[i]) and mx < i64(btn_x[i] + BTN_W) and my >= i64(btn_y[i]) and my < i64(btn_y[i] + BTN_H):
                    action(btn_id[i])
                    show()
                    log_state("button")
                i += 1
            # Tab clicks: OBJECTS | MODS
            if my >= 395 and my <= 410:
                if mx >= 8 and mx < 94:
                    panel_tab = 0
                    show()
                elif mx >= 95 and mx < 182:
                    panel_tab = 1
                    show()
            elif panel_tab == 1 and my >= 412 and my < 425:
                if mx >= 8 and mx < 37:
                    do_mod_add(1, 0.0, 0.0)
                    show()
                    log_state("mod_panel")
                elif mx >= 39 and mx < 68:
                    do_mod_add(2, 1.0, 0.0)
                    show()
                    log_state("mod_panel")
                elif mx >= 70 and mx < 99:
                    do_mod_add(3, 3.0, 2.2)
                    show()
                    log_state("mod_panel")
                elif mx >= 101 and mx < 130:
                    do_mod_add(4, 0.15, 0.0)
                    show()
                    log_state("mod_panel")
                elif mx >= 134 and mx < 181:
                    do_mod_apply()
                    show()
                    log_state("mod_panel")
            elif panel_tab == 1 and my >= 428 and sel != 999 and sel < nnames and obj_on[sel] != 0:
                mi = u64(my - 428) / 26
                ry = 428 + mi * 26
                if mi < omod_n[sel]:
                    idx = sel * 4 + mi
                    mt = u64(omod_t[idx])
                    if my < i64(ry + 12):
                        if mx >= 10 and mx < 24:
                            do_mod_toggle_idx(mi)
                            show()
                            log_state("mod_panel")
                        elif mx >= 128 and mx < 142:
                            do_mod_move(mi, 0.0 - 1.0)
                            show()
                            log_state("mod_panel")
                        elif mx >= 144 and mx < 158:
                            do_mod_move(mi, 1.0)
                            show()
                            log_state("mod_panel")
                        elif mx >= 161 and mx < 177:
                            do_mod_del(mi)
                            show()
                            log_state("mod_panel")
                    elif my < i64(ry + 24):
                        if mt == 3 and mx >= 34 and mx < 49:
                            nv_p = omod_p1[idx] - 1.0
                            if nv_p < 1.0:
                                nv_p = 1.0
                            do_mod_param(mi, 1, nv_p)
                            show()
                            log_state("mod_panel")
                        elif mt == 3 and mx >= 50 and mx < 65:
                            nv_p = omod_p1[idx] + 1.0
                            if nv_p > 8.0:
                                nv_p = 8.0
                            do_mod_param(mi, 1, nv_p)
                            show()
                            log_state("mod_panel")
                        elif mx >= 128 and mx < 146:
                            if mt == 1:
                                nv_p = omod_p1[idx] - 0.25
                                if nv_p < 0.0 - 5.0:
                                    nv_p = 0.0 - 5.0
                                do_mod_param(mi, 1, nv_p)
                            elif mt == 2:
                                nv_p = omod_p1[idx] - 1.0
                                if nv_p < 1.0:
                                    nv_p = 1.0
                                do_mod_param(mi, 1, nv_p)
                            elif mt == 3:
                                nv_p = omod_p2[idx] - 0.4
                                if nv_p < 0.4:
                                    nv_p = 0.4
                                do_mod_param(mi, 2, nv_p)
                            else:
                                nv_p = omod_p1[idx] - 0.05
                                if nv_p < 0.02:
                                    nv_p = 0.02
                                do_mod_param(mi, 1, nv_p)
                            show()
                            log_state("mod_panel")
                        elif mx >= 149 and mx < 167:
                            if mt == 1:
                                nv_p = omod_p1[idx] + 0.25
                                if nv_p > 5.0:
                                    nv_p = 5.0
                                do_mod_param(mi, 1, nv_p)
                            elif mt == 2:
                                nv_p = omod_p1[idx] + 1.0
                                if nv_p > 2.0:
                                    nv_p = 2.0
                                do_mod_param(mi, 1, nv_p)
                            elif mt == 3:
                                nv_p = omod_p2[idx] + 0.4
                                if nv_p > 10.0:
                                    nv_p = 10.0
                                do_mod_param(mi, 2, nv_p)
                            else:
                                nv_p = omod_p1[idx] + 0.05
                                if nv_p > 1.0:
                                    nv_p = 1.0
                                do_mod_param(mi, 1, nv_p)
                            show()
                            log_state("mod_panel")
        elif mx >= PANEL and mx < KW and my >= i64(KH - STATUS_H - TIMELINE_H) and my < i64(KH - STATUS_H):
            if mx >= 194 and mx < 217:
                anim_play = 1 - anim_play
                anim_last_tsc = rdtsc()
                if anim_play != 0:
                    set_status("Animation playing", 0)
                else:
                    set_status("Animation paused", 0)
                show()
                log_state("timeline")
            elif mx >= 220 and mx < 237:
                do_keyframe()
                show()
                log_state("timeline")
            elif mx >= 294 and mx <= 790:
                tl_scrub = 1
                rx_t = mx - 296
                if rx_t < 0:
                    rx_t = 0
                if rx_t > 490:
                    rx_t = 490
                set_frame(1 + u64(rx_t) * (ANIM_END - 1) / 490)
                show()
                log_state("timeline")'''

rep(
    '''        if mx >= 0 and mx < PANEL and my > TOPBAR and my < KH - STATUS_H:
            i: u64 = 0
            while i < NB:
                if mx >= i64(btn_x[i]) and mx < i64(btn_x[i] + BTN_W) and my >= i64(btn_y[i]) and my < i64(btn_y[i] + BTN_H):
                    action(btn_id[i])
                    show()
                    log_state("button")
                i += 1''',
    panel_click_code,
    "handle_button panel + timeline"
)

# Clear tl_scrub on mouse up
rep(
    "    elif left == 0 and btn_prev != 0:\n        if box_sel_on != 0:\n",
    "    elif left == 0 and btn_prev != 0:\n        if tl_scrub != 0:\n            tl_scrub = 0\n            btn_prev = left\n            return\n        if box_sel_on != 0:\n",
    "handle_button release tl_scrub"
)

# Scrub on mouse move when tl_scrub != 0
rep(
    "    if drag == 0:\n        return\n",
    "    if tl_scrub != 0:\n"
    "        last_mx = last_mx + dx\n"
    "        rx_t = last_mx - 296\n"
    "        if rx_t < 0:\n"
    "            rx_t = 0\n"
    "        if rx_t > 490:\n"
    "            rx_t = 490\n"
    "        nf_ = 1 + u64(rx_t) * (ANIM_END - 1) / 490\n"
    "        if nf_ != cur_frame:\n"
    "            set_frame(nf_)\n"
    "            show()\n"
    "        return\n"
    "    if drag == 0:\n        return\n",
    "handle_move tl_scrub"
)

# 23. Main loop: Space playback ticking
rep(
    "        ev = win_event()\n        if ev == 0:\n            sys_yield()\n",
    "        ev = win_event()\n        if ev == 0:\n"
    "            if anim_play != 0:\n"
    "                now_t = rdtsc()\n"
    "                if now_t - anim_last_tsc > 90000000:\n"
    "                    anim_last_tsc = now_t\n"
    "                    nf_p = cur_frame + 1\n"
    "                    if nf_p > ANIM_END:\n"
    "                        nf_p = 1\n"
    "                    set_frame(nf_p)\n"
    "                    show()\n"
    "            sys_yield()\n",
    "main loop anim_play"
)

open(path, "w").write(src)
print("Successfully patched kiln.cud for Stage 14!")
