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

# 1. Add dnames (display names for rename + undoable replay) and rnames pool
rep(
    "names: u8[16384]\nnnames: u64\n",
    "names: u8[16384]\ndnames: u8[4096]\nrnames: u8[16384]\nnrnames: u64\nop_rname: u64[2048]\nnnames: u64\n"
    "rename_on: u64 = 0\nrename_buf: u8[32]\nrename_len: u64 = 0\n",
    "dnames & rnames globals"
)

rep(
    "@unsafe\ndef name_ptr(o: u64) -> ptr[u8]:\n    return ptr[u8](u64(addr(names[0])) + o * 64)\n",
    "@unsafe\ndef name_ptr(o: u64) -> ptr[u8]:\n    return ptr[u8](u64(addr(dnames[0])) + o * 64)\n"
    "@unsafe\ndef orig_name_ptr(o: u64) -> ptr[u8]:\n    return ptr[u8](u64(addr(names[0])) + o * 64)\n"
    "@unsafe\ndef find_dname(p: u64) -> u64:\n    i: u64 = 0\n    while i < nnames:\n        if name_eq(u64(addr(dnames[0])) + i * 64, p) != 0:\n            return i\n        i += 1\n    return 999\n"
    "@unsafe\ndef add_rname(p: u64) -> u64:\n    if nrnames >= 256:\n        return 0\n    d = u64(addr(rnames[0])) + nrnames * 64\n    i: u64 = 0\n    while i < 63 and mem_get8(p + i) != 0:\n        mem_set8(d + i, mem_get8(p + i))\n        i += 1\n    mem_set8(d + i, 0)\n    nrnames += 1\n    return nrnames - 1\n"
    "@unsafe\ndef copy_name64(dst: u64, src_p: u64):\n    i: u64 = 0\n    while i < 63 and mem_get8(src_p + i) != 0:\n        mem_set8(dst + i, mem_get8(src_p + i))\n        i += 1\n    mem_set8(dst + i, 0)\n",
    "dname helpers"
)

# 2. Journal parser: init nrnames, sync dnames on add_name, parse ops 49..54 and key to= (kid 39)
rep(
    "    nops = 0\n    nnames = 0\n    vlist_n = 0\n",
    "    nops = 0\n    nnames = 0\n    nrnames = 0\n    vlist_n = 0\n",
    "parse init nrnames"
)

rep(
    '            elif tok_is("spin") != 0:\n                kind = 48\n',
    '            elif tok_is("spin") != 0:\n                kind = 48\n'
    '            elif tok_is("kf_ease") != 0:\n                kind = 49\n'
    '            elif tok_is("kf_del") != 0:\n                kind = 50\n'
    '            elif tok_is("set_cam_prop") != 0:\n                kind = 51\n'
    '            elif tok_is("set_light_prop") != 0:\n                kind = 52\n'
    '            elif tok_is("rename") != 0:\n                kind = 53\n'
    '            elif tok_is("knife") != 0:\n                kind = 54\n',
    "parse ops 49..54"
)

rep(
    "            rx_: f64 = 0.0\n            ry_: f64 = 0.0\n            rz_: f64 = 0.0\n",
    "            rx_: f64 = 0.0\n            ry_: f64 = 0.0\n            rz_: f64 = 0.0\n            rnm_id: u64 = 0\n            got_to: u64 = 0\n",
    "parse local rnm_id"
)

rep(
    "                elif kl == 1 and k0 == 112:\n                    kid = 38\n",
    "                elif kl == 1 and k0 == 112:\n                    kid = 38\n"
    "                elif kl == 2 and k0 == 116 and k1 == 111:\n                    kid = 39\n",
    "parse key to= (39)"
)

rep(
    "                elif kid == 28:\n",
    "                elif kid == 39:\n"
    "                    if ve - vs == 0 or ve - vs > 31:\n"
    '                        fail(line, "bad target name")\n'
    "                        break\n"
    "                    rtmp: u8[32]\n"
    "                    rm_i: u64 = 0\n"
    "                    while rm_i < ve - vs:\n"
    "                        if is_namech(jt(vs + rm_i)) == 0:\n"
    '                            fail(line, "bad target name")\n'
    "                        rtmp[rm_i] = u8(jt(vs + rm_i))\n"
    "                        rm_i += 1\n"
    "                    rtmp[rm_i] = 0\n"
    "                    rnm_id = add_rname(u64(addr(rtmp[0])))\n"
    "                    got_to = 1\n"
    "                    seen = seen | (1 << kid)\n"
    "                elif kid == 28:\n",
    "parse kid 39 to="
)

rep(
    "                if is_add != 0 or (kind >= 2 and kind <= 4) or kind == 7 or (kind >= 10 and kind <= 32) or (kind >= 37 and kind <= 48):\n",
    "                if is_add != 0 or (kind >= 2 and kind <= 4) or kind == 7 or (kind >= 10 and kind <= 32) or (kind >= 37 and kind <= 54):\n",
    "parse kind range 54"
)

rep(
    "                    f = find_name(u64(addr(tok[0])))\n"
    "                        if is_add != 0:\n"
    "                            if f != 999:\n"
    '                                fail(line, "name already used")\n'
    "                            elif nnames >= MAXOBJ:\n"
    '                                fail(line, "too many objects")\n'
    "                            else:\n"
    "                                obj = add_name(u64(addr(tok[0])))\n"
    "                                pexist[obj] = 1\n",
    "                    f = find_dname(u64(addr(tok[0])))\n"
    "                        if f == 999:\n"
    "                            f = find_name(u64(addr(tok[0])))\n"
    "                        if is_add != 0:\n"
    "                            if f != 999:\n"
    '                                fail(line, "name already used")\n'
    "                            elif nnames >= MAXOBJ:\n"
    '                                fail(line, "too many objects")\n'
    "                            else:\n"
    "                                obj = add_name(u64(addr(tok[0])))\n"
    "                                copy_name64(u64(addr(dnames[0])) + obj * 64, u64(addr(tok[0])))\n"
    "                                pexist[obj] = 1\n",
    "parse find_dname + copy dnames"
)

rep(
    "                                if kind == 7:\n                                    pdel[obj] = 1\n",
    "                                if kind == 7:\n                                    pdel[obj] = 1\n"
    "                                if kind == 53 and got_to != 0:\n"
    "                                    copy_name64(u64(addr(dnames[0])) + obj * 64, u64(addr(rnames[0])) + rnm_id * 64)\n",
    "parse rename updates dnames"
)

rep(
    "                op_rx[nops] = rx_\n                op_ry[nops] = ry_\n                op_rz[nops] = rz_\n",
    "                op_rx[nops] = rx_\n                op_ry[nops] = ry_\n                op_rz[nops] = rz_\n                op_rname[nops] = rnm_id\n",
    "store op_rname"
)

# 3. Globals for kf_ease, ocam_fov, olit_int, lit_cr/cg/cb/int
rep(
    "kf_sx: f64[512]\nkf_sy: f64[512]\nkf_sz: f64[512]\n",
    "kf_sx: f64[512]\nkf_sy: f64[512]\nkf_sz: f64[512]\nkf_ease: u8[512]\n"
    "ocam_fov: f64[64]\nolit_int: f64[64]\n"
    "lit_cr: f64 = 1.06\nlit_cg: f64 = 0.99\nlit_cb: f64 = 0.89\nlit_int: f64 = 1.0\n",
    "stage15 globals"
)

# 4. Solidify rim stitching for open boundary edges
solid_old = '''        f = 0
        while f < nf:
            fn = gfn(o, f)
            sm = gfsm(o, f)
            if fn == 3:
                add_f3(o, nv + gfv(o, f, 0), nv + gfv(o, f, 2), nv + gfv(o, f, 1), sm)
            else:
                add_f4(o, nv + gfv(o, f, 0), nv + gfv(o, f, 3), nv + gfv(o, f, 2), nv + gfv(o, f, 1), sm)
            f += 1'''

solid_new = '''        f = 0
        while f < nf:
            fn = gfn(o, f)
            sm = gfsm(o, f)
            if fn == 3:
                add_f3(o, nv + gfv(o, f, 0), nv + gfv(o, f, 2), nv + gfv(o, f, 1), sm)
            else:
                add_f4(o, nv + gfv(o, f, 0), nv + gfv(o, f, 3), nv + gfv(o, f, 2), nv + gfv(o, f, 1), sm)
            f += 1
        # Stitch open boundary edges with watertight rim quads
        f = 0
        while f < nf:
            fn = gfn(o, f)
            k = 0
            while k < fn:
                ea = gfv(o, f, k)
                eb = gfv(o, f, (k + 1) % fn)
                shared: u64 = 0
                f2: u64 = 0
                while f2 < nf and shared == 0:
                    if f2 != f:
                        fn2 = gfn(o, f2)
                        k2: u64 = 0
                        while k2 < fn2:
                            u2 = gfv(o, f2, k2)
                            v2 = gfv(o, f2, (k2 + 1) % fn2)
                            if (u2 == eb and v2 == ea) or (u2 == ea and v2 == eb):
                                shared = 1
                                break
                            k2 += 1
                    f2 += 1
                if shared == 0 and onf[o] < MAXF:
                    obj_reserve_f(o, onf[o] + 1)
                    add_f4(o, ea, eb, nv + eb, nv + ea, 0)
                k += 1
            f += 1'''

rep(solid_old, solid_new, "Solidify rim stitching")

# 5. Knife tool helper + Ease-in-out in apply_anim_frame
knife_fn = '''
def do_knife_obj(o: u64, f: u64):
    if f >= onf[o]:
        return
    fn = gfn(o, f)
    if fn < 3 or onv[o] + 2 > MAXV or onf[o] + 1 > MAXF:
        return
    obj_reserve_v(o, onv[o] + 2)
    obj_reserve_f(o, onf[o] + 1)
    sm = gfsm(o, f)
    if fn == 4:
        v0 = gfv(o, f, 0)
        v1 = gfv(o, f, 1)
        v2 = gfv(o, f, 2)
        v3 = gfv(o, f, 3)
        m0 = onv[o]
        m1 = m0 + 1
        setv(o, m0, (gx(o, v0) + gx(o, v1)) * 0.5, (gy(o, v0) + gy(o, v1)) * 0.5, (gz(o, v0) + gz(o, v1)) * 0.5)
        setv(o, m1, (gx(o, v2) + gx(o, v3)) * 0.5, (gy(o, v2) + gy(o, v3)) * 0.5, (gz(o, v2) + gz(o, v3)) * 0.5)
        onv[o] = m0 + 2
        sfv(o, f, 0, v0)
        sfv(o, f, 1, m0)
        sfv(o, f, 2, m1)
        sfv(o, f, 3, v3)
        add_f4(o, m0, v1, v2, m1, sm)
    else:
        v0 = gfv(o, f, 0)
        v1 = gfv(o, f, 1)
        v2 = gfv(o, f, 2)
        m0 = onv[o]
        setv(o, m0, (gx(o, v0) + gx(o, v1)) * 0.5, (gy(o, v0) + gy(o, v1)) * 0.5, (gz(o, v0) + gz(o, v1)) * 0.5)
        onv[o] = m0 + 1
        sfv(o, f, 0, v0)
        sfv(o, f, 1, m0)
        sfv(o, f, 2, v2)
        add_f3(o, m0, v1, v2, sm)
    gen_box_uvs(o)
'''

rep(
    "def apply_anim_frame(fr: u64):\n",
    knife_fn + "\ndef apply_anim_frame(fr: u64):\n",
    "do_knife_obj helper"
)

rep(
    "                if k0 != k1 and kf_fr[k1] > kf_fr[k0]:\n"
    "                    t = f64(fr - u64(kf_fr[k0])) / f64(u64(kf_fr[k1]) - u64(kf_fr[k0]))\n",
    "                if k0 != k1 and kf_fr[k1] > kf_fr[k0]:\n"
    "                    t = f64(fr - u64(kf_fr[k0])) / f64(u64(kf_fr[k1]) - u64(kf_fr[k0]))\n"
    "                    if kf_ease[k0] != 0:\n"
    "                        t = t * t * (3.0 - 2.0 * t)\n",
    "Bezier/smoothstep ease in apply_anim_frame"
)

# 6. replay(): reset dnames from names, init ocam_fov/olit_int, handle ops 49..54
rep(
    "        ob_sx[i] = 1.0\n        ob_sy[i] = 1.0\n        ob_sz[i] = 1.0\n        i += 1\n",
    "        ob_sx[i] = 1.0\n        ob_sy[i] = 1.0\n        ob_sz[i] = 1.0\n"
    "        ocam_fov[i] = 1.25\n        olit_int[i] = 1.0\n"
    "        if i < nnames:\n            copy_name64(u64(addr(dnames[0])) + i * 64, u64(addr(names[0])) + i * 64)\n"
    "        i += 1\n",
    "replay init ocam_fov, olit_int, dnames"
)

rep(
    "                    kf_sz[kidx] = ksz\n                live_ops += 1\n",
    "                    kf_sz[kidx] = ksz\n                    kf_ease[kidx] = 0\n                live_ops += 1\n",
    "replay init kf_ease on keyframe"
)

rep(
    "            elif k == 48 and obj_on[o] != 0:\n"
    "                do_spin_obj(o, u64(op_d[i]), u64(op_a[i]))\n"
    "                live_ops += 1\n",
    "            elif k == 48 and obj_on[o] != 0:\n"
    "                do_spin_obj(o, u64(op_d[i]), u64(op_a[i]))\n"
    "                live_ops += 1\n"
    "            elif k == 49 and obj_on[o] != 0:\n"
    "                efr = u64(op_d[i])\n"
    "                eon = u8(u64(op_a[i]) & 1)\n"
    "                ki = 0\n"
    "                while ki < nkf:\n"
    "                    if u64(kf_obj[ki]) == o and (efr == 0 or u64(kf_fr[ki]) == efr):\n"
    "                        kf_ease[ki] = eon\n"
    "                    ki += 1\n"
    "                live_ops += 1\n"
    "            elif k == 50 and obj_on[o] != 0:\n"
    "                dfr = u64(op_d[i])\n"
    "                ki = 0\n"
    "                while ki < nkf:\n"
    "                    if u64(kf_obj[ki]) == o and (dfr == 0 or u64(kf_fr[ki]) == dfr):\n"
    "                        kj = ki\n"
    "                        while kj + 1 < nkf:\n"
    "                            kf_obj[kj] = kf_obj[kj + 1]\n"
    "                            kf_fr[kj] = kf_fr[kj + 1]\n"
    "                            kf_px[kj] = kf_px[kj + 1]\n"
    "                            kf_py[kj] = kf_py[kj + 1]\n"
    "                            kf_pz[kj] = kf_pz[kj + 1]\n"
    "                            kf_rx[kj] = kf_rx[kj + 1]\n"
    "                            kf_ry[kj] = kf_ry[kj + 1]\n"
    "                            kf_rz[kj] = kf_rz[kj + 1]\n"
    "                            kf_sx[kj] = kf_sx[kj + 1]\n"
    "                            kf_sy[kj] = kf_sy[kj + 1]\n"
    "                            kf_sz[kj] = kf_sz[kj + 1]\n"
    "                            kf_ease[kj] = kf_ease[kj + 1]\n"
    "                            kj += 1\n"
    "                        nkf -= 1\n"
    "                    else:\n"
    "                        ki += 1\n"
    "                live_ops += 1\n"
    "            elif k == 51 and obj_on[o] != 0:\n"
    "                fv_ = op_d[i]\n"
    "                if fv_ < 0.6:\n"
    "                    fv_ = 0.6\n"
    "                if fv_ > 2.5:\n"
    "                    fv_ = 2.5\n"
    "                ocam_fov[o] = fv_\n"
    "                live_ops += 1\n"
    "            elif k == 52 and obj_on[o] != 0:\n"
    "                iv_ = op_d[i]\n"
    "                if iv_ < 0.3:\n"
    "                    iv_ = 0.3\n"
    "                if iv_ > 2.2:\n"
    "                    iv_ = 2.2\n"
    "                olit_int[o] = iv_\n"
    "                live_ops += 1\n"
    "            elif k == 53 and obj_on[o] != 0:\n"
    "                copy_name64(u64(addr(dnames[0])) + o * 64, u64(addr(rnames[0])) + op_rname[i] * 64)\n"
    "                live_ops += 1\n"
    "            elif k == 54 and obj_on[o] != 0:\n"
    "                do_knife_obj(o, u64(op_d[i]))\n"
    "                live_ops += 1\n",
    "replay ops 49..54"
)

# 7. Perf optimization 1: clear_ss() u64 pairs + 2-wide zp
clear_old = '''        row = y * SW
        x: u64 = PANEL
        while x < SW:
            fp[row + x] = col
            zp[row + x] = 1.0e30
            x += 1'''

clear_new = '''        fp64: ptr[u64] = ptr[u64](ss)
        col64: u64 = u64(col) | (u64(col) << 32)
        row = y * SW
        row2 = row >> 1
        x: u64 = PANEL
        x2: u64 = PANEL >> 1
        while x < SW:
            fp64[row2 + x2] = col64
            zp[row + x] = 1.0e30
            zp[row + x + 1] = 1.0e30
            x += 2
            x2 += 1'''

rep(clear_old, clear_new, "clear_ss u64 unroll")

# 8. Light color & intensity in eval_blinn + setup_camera
rep(
    "    dr: f64 = 0.16 + 0.72 * key * 1.06 + (0.14 * fill + 0.10 * hemi) * 0.82\n"
    "    dg: f64 = 0.17 + 0.72 * key * 0.99 + (0.14 * fill + 0.10 * hemi) * 0.92\n"
    "    db: f64 = 0.20 + 0.72 * key * 0.89 + (0.14 * fill + 0.10 * hemi) * 1.14\n",
    "    kint: f64 = 0.72 * key * lit_int\n"
    "    dr: f64 = 0.16 + kint * lit_cr + (0.14 * fill + 0.10 * hemi) * 0.82\n"
    "    dg: f64 = 0.17 + kint * lit_cg + (0.14 * fill + 0.10 * hemi) * 0.92\n"
    "    db: f64 = 0.20 + kint * lit_cb + (0.14 * fill + 0.10 * hemi) * 1.14\n",
    "eval_blinn light color & intensity"
)

# 9. Priority 1: Shaded, shadowed, smooth procedural textures in tri_gouraud_rgb, tri_smap, and draw_obj!
gouraud_tex_branch = '''    if tri_tex != 0:
        tu0 = tri_u0
        tv0 = tri_v0
        tu1 = tri_u1
        tv1 = tri_v1
        tu2 = tri_u2
        tv2 = tri_v2
        tur: i64 = i64(((e0f * tu0 + e1f * tu1 + e2f * tu2) * ia) * 65536.0)
        dtux: i64 = i64((fx0 * tu0 + fx1 * tu1 + fx2 * tu2) * 65536.0)
        dtuy: i64 = i64((fy0 * tu0 + fy1 * tu1 + fy2 * tu2) * 65536.0)
        tvr: i64 = i64(((e0f * tv0 + e1f * tv1 + e2f * tv2) * ia) * 65536.0)
        dtvx: i64 = i64((fx0 * tv0 + fx1 * tv1 + fx2 * tv2) * 65536.0)
        dtvy: i64 = i64((fy0 * tv0 + fy1 * tv1 + fy2 * tv2) * 65536.0)
        sur: i64 = i64(((e0f * au + e1f * bu + e2f * cu) * ia) * 65536.0)
        sdux: i64 = i64((fx0 * au + fx1 * bu + fx2 * cu) * 65536.0)
        sduy: i64 = i64((fy0 * au + fy1 * bu + fy2 * cu) * 65536.0)
        svr: i64 = i64(((e0f * av + e1f * bv + e2f * cv) * ia) * 65536.0)
        sdvx: i64 = i64((fx0 * av + fx1 * bv + fx2 * cv) * 65536.0)
        sdvy: i64 = i64((fy0 * av + fy1 * bv + fy2 * cv) * 65536.0)
        sdr: i64 = i64(((e0f * ad + e1f * bd + e2f * cd) * ia) * 65536.0)
        sddx: i64 = i64((fx0 * ad + fx1 * bd + fx2 * cd) * 65536.0)
        sddy: i64 = i64((fy0 * ad + fy1 * bd + fy2 * cd) * 65536.0)
        y = miny
        while y < maxy:
            w0 = r0
            w1 = r1
            w2 = r2
            z = zr
            cr = rr0
            cg = gr0
            cb = br0
            tu = tur
            tv = tvr
            lu = sur
            lv = svr
            ld = sdr
            row = u64(y) * SW
            x = minx
            while x < maxx:
                if (w0 | w1 | w2) >= 0:
                    idx = row + u64(x)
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
                        tmul: i64 = 256
                        if tri_tex == 1:
                            if (((tu >> 14) ^ (tv >> 14)) & 1) != 0:
                                tmul = 148
                        elif tri_tex == 2:
                            by_r = tv >> 14
                            bf_y = tv & 16383
                            bx_s = tu + ((by_r & 1) << 14)
                            bf_x = bx_s & 32767
                            if bf_y < 1800 or bf_x < 1800:
                                tmul = 136
                            elif ((by_r + (bx_s >> 15)) & 1) != 0:
                                tmul = 204
                        else:
                            nh = ((tu >> 13) * 374761393 + (tv >> 13) * 668265263)
                            nh = (nh ^ (nh >> 13)) * 1274126177
                            nv_b = (nh >> 16) & 3
                            if nv_b == 0:
                                tmul = 152
                            elif nv_b == 1:
                                tmul = 208
                        if shadows_on != 0:
                            su = lu >> 16
                            sv = lv >> 16
                            if su >= 0 and su < 255 and sv >= 0 and sv < 255:
                                cmp = i32((ld >> 4) + 380)
                                sidx = u64(sv) * 256 + u64(su)
                                st0: i64 = 0
                                if smp[sidx] > cmp:
                                    st0 = 1
                                st3: i64 = 0
                                if smp[sidx + 257] > cmp:
                                    st3 = 1
                                ssc: i64 = 0
                                if st0 != 0 and st3 != 0:
                                    ssc = 4
                                elif st0 != st3:
                                    ssc = 1
                                    if smp[sidx + 1] > cmp:
                                        ssc += 1
                                    if smp[sidx + 256] > cmp:
                                        ssc += 1
                                if ssc > 0:
                                    tmul = (tmul * (256 - ssc * 28)) >> 8
                        ri = (ri * tmul) >> 8
                        gi = (gi * tmul) >> 8
                        bi = (bi * tmul) >> 8
                        fp[idx] = u32((u64(ri) << 16) | (u64(gi) << 8) | u64(bi))
                w0 += sx0
                w1 += sx1
                w2 += sx2
                z = z + dzx
                cr += drx
                cg += dgx
                cb += dbx
                tu += dtux
                tv += dtvx
                lu += sdux
                lv += sdvx
                ld += sddx
                x += 1
            r0 += sy0
            r1 += sy1
            r2 += sy2
            zr = zr + dzy
            rr0 += dry
            gr0 += dgy
            br0 += dby
            tur += dtuy
            tvr += dtvy
            sur += sduy
            svr += sdvy
            sdr += sddy
            y += 1
    elif shadows_on != 0:'''

rep(
    "    smp: ptr[i32] = ptr[i32](addr(smap[0]))\n    if shadows_on != 0:\n",
    "    smp: ptr[i32] = ptr[i32](addr(smap[0]))\n" + gouraud_tex_branch + "\n",
    "tri_gouraud_rgb smooth textured + shadowed"
)

# Add 2x2 PCF shadow sampling to tri_smap textured path too!
smap_tex_old = '''        tur: i64 = i64(((e0f * tu0 + e1f * tu1 + e2f * tu2) * ia) * 65536.0)
        dtux: i64 = i64((fx0 * tu0 + fx1 * tu1 + fx2 * tu2) * 65536.0)
        dtuy: i64 = i64((fy0 * tu0 + fy1 * tu1 + fy2 * tu2) * 65536.0)
        tvr: i64 = i64(((e0f * tv0 + e1f * tv1 + e2f * tv2) * ia) * 65536.0)
        dtvx: i64 = i64((fx0 * tv0 + fx1 * tv1 + fx2 * tv2) * 65536.0)
        dtvy: i64 = i64((fy0 * tv0 + fy1 * tv1 + fy2 * tv2) * 65536.0)
        y = miny
        while y < maxy:
            w0 = r0
            w1 = r1
            w2 = r2
            z = zr
            tu = tur
            tv = tvr
            row = u64(y) * SW
            x = minx
            while x < maxx:
                if (w0 | w1 | w2) >= 0:
                    idx = row + u64(x)
                    if z < zp[idx]:
                        zp[idx] = z
                        col = c_lit
                        if tri_tex == 1:
                            if (((tu >> 14) ^ (tv >> 14)) & 1) != 0:
                                col = c_alt
                        elif tri_tex == 2:
                            by_r = tv >> 14
                            bf_y = tv & 16383
                            bx_s = tu + ((by_r & 1) << 14)
                            bf_x = bx_s & 32767
                            if bf_y < 1800 or bf_x < 1800:
                                col = c_alt
                            elif ((by_r + (bx_s >> 15)) & 1) != 0:
                                col = c_mid
                        else:
                            nh = ((tu >> 13) * 374761393 + (tv >> 13) * 668265263)
                            nh = (nh ^ (nh >> 13)) * 1274126177
                            nv_b = (nh >> 16) & 3
                            if nv_b == 0:
                                col = c_alt
                            elif nv_b == 1:
                                col = c_mid
                        fp[idx] = col
                w0 += sx0
                w1 += sx1
                w2 += sx2
                z = z + dzx
                tu += dtux
                tv += dtvx
                x += 1
            r0 += sy0
            r1 += sy1
            r2 += sy2
            zr = zr + dzy
            tur += dtuy
            tvr += dtvy
            y += 1'''

smap_tex_new = '''        tur: i64 = i64(((e0f * tu0 + e1f * tu1 + e2f * tu2) * ia) * 65536.0)
        dtux: i64 = i64((fx0 * tu0 + fx1 * tu1 + fx2 * tu2) * 65536.0)
        dtuy: i64 = i64((fy0 * tu0 + fy1 * tu1 + fy2 * tu2) * 65536.0)
        tvr: i64 = i64(((e0f * tv0 + e1f * tv1 + e2f * tv2) * ia) * 65536.0)
        dtvx: i64 = i64((fx0 * tv0 + fx1 * tv1 + fx2 * tv2) * 65536.0)
        dtvy: i64 = i64((fy0 * tv0 + fy1 * tv1 + fy2 * tv2) * 65536.0)
        sur: i64 = i64(((e0f * au + e1f * bu + e2f * cu) * ia) * 65536.0)
        sdux: i64 = i64((fx0 * au + fx1 * bu + fx2 * cu) * 65536.0)
        sduy: i64 = i64((fy0 * au + fy1 * bu + fy2 * cu) * 65536.0)
        svr: i64 = i64(((e0f * av + e1f * bv + e2f * cv) * ia) * 65536.0)
        sdvx: i64 = i64((fx0 * av + fx1 * bv + fx2 * cv) * 65536.0)
        sdvy: i64 = i64((fy0 * av + fy1 * bv + fy2 * cv) * 65536.0)
        sdr: i64 = i64(((e0f * ad + e1f * bd + e2f * cd) * ia) * 65536.0)
        sddx: i64 = i64((fx0 * ad + fx1 * bd + fx2 * cd) * 65536.0)
        sddy: i64 = i64((fy0 * ad + fy1 * bd + fy2 * cd) * 65536.0)
        y = miny
        while y < maxy:
            w0 = r0
            w1 = r1
            w2 = r2
            z = zr
            tu = tur
            tv = tvr
            lu = sur
            lv = svr
            ld = sdr
            row = u64(y) * SW
            x = minx
            while x < maxx:
                if (w0 | w1 | w2) >= 0:
                    idx = row + u64(x)
                    if z < zp[idx]:
                        zp[idx] = z
                        col = c_lit
                        if tri_tex == 1:
                            if (((tu >> 14) ^ (tv >> 14)) & 1) != 0:
                                col = c_alt
                        elif tri_tex == 2:
                            by_r = tv >> 14
                            bf_y = tv & 16383
                            bx_s = tu + ((by_r & 1) << 14)
                            bf_x = bx_s & 32767
                            if bf_y < 1800 or bf_x < 1800:
                                col = c_alt
                            elif ((by_r + (bx_s >> 15)) & 1) != 0:
                                col = c_mid
                        else:
                            nh = ((tu >> 13) * 374761393 + (tv >> 13) * 668265263)
                            nh = (nh ^ (nh >> 13)) * 1274126177
                            nv_b = (nh >> 16) & 3
                            if nv_b == 0:
                                col = c_alt
                            elif nv_b == 1:
                                col = c_mid
                        if shadows_on != 0 and face_lit != 0:
                            su = lu >> 16
                            sv = lv >> 16
                            if su >= 0 and su < 255 and sv >= 0 and sv < 255:
                                cmp = i32((ld >> 4) + 380)
                                sidx = u64(sv) * 256 + u64(su)
                                st0: i64 = 0
                                if smp[sidx] > cmp:
                                    st0 = 1
                                st3: i64 = 0
                                if smp[sidx + 257] > cmp:
                                    st3 = 1
                                ssc: i64 = 0
                                if st0 != 0 and st3 != 0:
                                    ssc = 4
                                elif st0 != st3:
                                    ssc = 1
                                    if smp[sidx + 1] > cmp:
                                        ssc += 1
                                    if smp[sidx + 256] > cmp:
                                        ssc += 1
                                if ssc > 0:
                                    mult = 256 - ssc * 28
                                    cu_ = u64(col)
                                    rr_ = (((cu_ >> 16) & 255) * u64(mult)) >> 8
                                    gg_ = (((cu_ >> 8) & 255) * u64(mult)) >> 8
                                    bb_ = ((cu_ & 255) * u64(mult)) >> 8
                                    col = u32((rr_ << 16) | (gg_ << 8) | bb_)
                        fp[idx] = col
                w0 += sx0
                w1 += sx1
                w2 += sx2
                z = z + dzx
                tu += dtux
                tv += dtvx
                lu += sdux
                lv += sdvx
                ld += sddx
                x += 1
            r0 += sy0
            r1 += sy1
            r2 += sy2
            zr = zr + dzy
            tur += dtuy
            tvr += dtvy
            sur += sduy
            svr += sdvy
            sdr += sddy
            y += 1'''

rep(smap_tex_old, smap_tex_new, "tri_smap textured + 2x2 PCF shadows")

# draw_obj(): pass UVs into emit_smooth when sm != 0 and tri_tex != 0!
dobj_old = '''            if fn == 3:
                if sm != 0 and tri_tex == 0:
                    emit_smooth(i0, i1, i2, fcol)
                else:
                    if tri_tex != 0:
                        tri_u0 = gu(o, f, 0)
                        tri_v0 = gv(o, f, 0)
                        tri_u1 = gu(o, f, 1)
                        tri_v1 = gv(o, f, 1)
                        tri_u2 = gu(o, f, 2)
                        tri_v2 = gv(o, f, 2)
                    emit(o, i0, i1, i2, fcol)
            else:
                i3 = gfv(o, f, 3)
                if sm != 0 and tri_tex == 0:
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
                        quad(o, i0, i1, i2, i3, fcol)'''

dobj_new = '''            if fn == 3:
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
                        quad(o, i0, i1, i2, i3, fcol)'''

rep(dobj_old, dobj_new, "draw_obj smooth textured path")

# 10. setup_camera(): apply ocam_fov[co] and Light object color + intensity (lit_cr/cg/cb/int)
rep(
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
    "        lit_lz = 0.60 * kcos(lang)\n",
    "    fov_m: f64 = 1.25\n"
    "    if cam_view != 0:\n"
    "        co_f = find_active_cam()\n"
    "        if co_f != 999:\n"
    "            fov_m = ocam_fov[co_f]\n"
    "            c_focal = f64(SH - TOPBAR - STATUS_H) * fov_m\n"
    "    if f12_mode != 0:\n"
    "        c_focal = 450.0 * fov_m\n"
    "        c_cx = 194.0 + 300.0 + f12_jx\n"
    "        c_cy = 46.0 + 225.0 + f12_jy\n"
    "    lo = find_active_light()\n"
    "    if lo != 999:\n"
    "        lit_lx = centroid(lo, 0)\n"
    "        lit_ly = centroid(lo, 1)\n"
    "        lit_lz = centroid(lo, 2)\n"
    "        if lit_ly < 0.25:\n"
    "            lit_ly = 0.25\n"
    "        lc = ocol[lo]\n"
    "        lit_cr = 0.50 + f64((lc >> 16) & 255) / 255.0 * 0.65\n"
    "        lit_cg = 0.50 + f64((lc >> 8) & 255) / 255.0 * 0.65\n"
    "        lit_cb = 0.50 + f64(lc & 255) / 255.0 * 0.65\n"
    "        lit_int = olit_int[lo]\n"
    "    else:\n"
    "        lang: f64 = (42.0 + lit_yaw) * PI / 180.0\n"
    "        lit_lx = 0.60 * ksin(lang)\n"
    "        lit_ly = 0.80\n"
    "        lit_lz = 0.60 * kcos(lang)\n"
    "        lit_cr = 1.06\n"
    "        lit_cg = 0.99\n"
    "        lit_cb = 0.89\n"
    "        lit_int = 1.0\n",
    "setup_camera ocam_fov & light color/intensity"
)

# 11. Perf optimization 2 & 3: fast downsample() early-out & u64 smap clear
ds_old = '''        while idx < end_idx:
            r = u64(sp2[idx + 1])
            u = u64(sp2[idx - KW])
            d = u64(sp2[idx + KW])
            outc: u32 = u32(c)
            if (((c ^ l) | (c ^ r) | (c ^ u) | (c ^ d)) & 0xF0F0F0) != 0:
                if cdiff(c, l) > 28 or cdiff(c, r) > 28 or cdiff(c, u) > 28 or cdiff(c, d) > 28:
                    rr = (((c >> 16) & 255) * 4 + ((l >> 16) & 255) + ((r >> 16) & 255) + ((u >> 16) & 255) + ((d >> 16) & 255)) >> 3
                    gg = (((c >> 8) & 255) * 4 + ((l >> 8) & 255) + ((r >> 8) & 255) + ((u >> 8) & 255) + ((d >> 8) & 255)) >> 3
                    bb = ((c & 255) * 4 + (l & 255) + (r & 255) + (u & 255) + (d & 255)) >> 3
                    outc = u32((rr << 16) | (gg << 8) | bb)
            fp[idx] = outc
            l = c
            c = r
            idx += 1'''

ds_new = '''        while idx < end_idx:
            r = u64(sp2[idx + 1])
            if c == l and c == r:
                u = u64(sp2[idx - KW])
                d = u64(sp2[idx + KW])
                if (((c ^ u) | (c ^ d)) & 0xE0E0E0) == 0:
                    fp[idx] = u32(c)
                else:
                    rr = (((c >> 16) & 255) * 6 + ((u >> 16) & 255) + ((d >> 16) & 255)) >> 3
                    gg = (((c >> 8) & 255) * 6 + ((u >> 8) & 255) + ((d >> 8) & 255)) >> 3
                    bb = ((c & 255) * 6 + (u & 255) + (d & 255)) >> 3
                    fp[idx] = u32((rr << 16) | (gg << 8) | bb)
            else:
                u = u64(sp2[idx - KW])
                d = u64(sp2[idx + KW])
                if (((c ^ l) | (c ^ r) | (c ^ u) | (c ^ d)) & 0xE0E0E0) != 0:
                    rr = (((c >> 16) & 255) * 4 + ((l >> 16) & 255) + ((r >> 16) & 255) + ((u >> 16) & 255) + ((d >> 16) & 255)) >> 3
                    gg = (((c >> 8) & 255) * 4 + ((l >> 8) & 255) + ((r >> 8) & 255) + ((u >> 8) & 255) + ((d >> 8) & 255)) >> 3
                    bb = ((c & 255) * 4 + (l & 255) + (r & 255) + (u & 255) + (d & 255)) >> 3
                    fp[idx] = u32((rr << 16) | (gg << 8) | bb)
                else:
                    fp[idx] = u32(c)
            l = c
            c = r
            idx += 1'''

rep(ds_old, ds_new, "downsample fast early-out")

rep(
    "    zi: u64 = 0\n    while zi < 65536:\n        smap[zi] = i32(0 - 2000000000)\n        zi += 1\n",
    "    sm64: ptr[u64] = ptr[u64](addr(smap[0]))\n"
    "    sm_neg: u64 = u64(u32(i32(0 - 2000000000)))\n"
    "    sm_pair: u64 = sm_neg | (sm_neg << 32)\n"
    "    zi: u64 = 0\n    while zi < 32768:\n        sm64[zi] = sm_pair\n        zi += 1\n",
    "build_shadow_map u64 clear"
)

# 12. Stage 15 action functions: do_kf_ease, do_kf_del, do_set_cam_fov, do_set_light_int, do_rename_commit, edit_knife
s15_actions = '''
@unsafe
def cur_kf_eased() -> u64:
    if sel == 999 or sel >= nnames or obj_on[sel] == 0:
        return 0
    ki: u64 = 0
    while ki < nkf:
        if u64(kf_obj[ki]) == sel and u64(kf_fr[ki]) == cur_frame:
            return u64(kf_ease[ki])
        ki += 1
    return 0

@unsafe
def do_kf_ease():
    if ensure_sel() == 0:
        return
    ne = 1 - cur_kf_eased()
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "kf_ease name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " f=")
    n = put_dec(p, n, cur_frame)
    n = put_str(p, n, " on=")
    n = put_dec(p, n, ne)
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        if ne != 0:
            set_status("Keyframe ease: Bezier smoothstep", 0)
        else:
            set_status("Keyframe ease: Linear", 0)

@unsafe
def do_kf_del(clear_all: u64):
    if ensure_sel() == 0:
        return
    fr_d = cur_frame
    if clear_all != 0:
        fr_d = 0
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "kf_del name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " f=")
    n = put_dec(p, n, fr_d)
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        if clear_all != 0:
            set_status("Cleared all keyframes on object", 0)
        else:
            set_status("Deleted keyframe at current frame", 0)

@unsafe
def do_set_cam_fov(delta: f64):
    if ensure_sel() == 0 or otype[sel] != 9:
        return
    nv_f = ocam_fov[sel] + delta
    if nv_f < 0.6:
        nv_f = 0.6
    if nv_f > 2.5:
        nv_f = 2.5
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "set_cam_prop name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " v=")
    n = put_num(p, n, nv_f)
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        set_status("Updated Camera FOV", 0)

@unsafe
def do_set_light_int(delta: f64):
    if ensure_sel() == 0 or otype[sel] != 10:
        return
    nv_i = olit_int[sel] + delta
    if nv_i < 0.3:
        nv_i = 0.3
    if nv_i > 2.2:
        nv_i = 2.2
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "set_light_prop name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " v=")
    n = put_num(p, n, nv_i)
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        set_status("Updated Light intensity", 0)

@unsafe
def start_rename():
    if ensure_sel() == 0:
        return
    rename_on = 1
    rename_len = 0
    np = u64(name_ptr(sel))
    while rename_len < 24 and mem_get8(np + rename_len) != 0:
        rename_buf[rename_len] = u8(mem_get8(np + rename_len))
        rename_len += 1
    rename_buf[rename_len] = 0
    set_status("Rename: type name, Enter to commit, Esc to cancel", 0)

@unsafe
def commit_rename():
    rename_on = 0
    if ensure_sel() == 0 or rename_len == 0:
        set_status("Rename cancelled", 0)
        return
    rename_buf[rename_len] = 0
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "rename name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " to=")
    n = put_str(p, n, ptr[u8](addr(rename_buf[0])))
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        set_status("Renamed object", 0)

@unsafe
def edit_knife():
    if ensure_sel() == 0:
        return
    if sel_f >= onf[sel]:
        sel_f = 0
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "knife name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " f=")
    n = put_dec(p, n, sel_f)
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        set_status("Knife: bisected face", 0)
'''

rep(
    "@unsafe\ndef edit_spin():\n",
    s15_actions + "\n@unsafe\ndef edit_spin():\n",
    "stage15 action functions"
)

# 13. draw_ui(): Camera FOV & Light Intensity -/+ in SELECTED box, Timeline E (ease) + X (del), Rename HUD
sel_prop_old = '''        else:
            n = put_str(p, 0, "pos ")
            n = put_num(p, n, centroid(sel, 0))
            mem_set8(p + n, 32)
            n += 1
            n = put_num(p, n, centroid(sel, 1))
            mem_set8(p + n, 32)
            n += 1
            n = put_num(p, n, centroid(sel, 2))
            mem_set8(p + n, 0)
        draw_text(10, 379, addr(tbuf[0]), C_TEXT)'''

sel_prop_new = '''        elif otype[sel] == 9:
            n = put_str(p, 0, "FOV ")
            n = put_num(p, n, ocam_fov[sel])
            mem_set8(p + n, 0)
            rect(132, 377, 17, 11, C_BTN)
            draw_text(138, 379, "-", C_TEXT)
            rect(153, 377, 17, 11, C_BTN)
            draw_text(159, 379, "+", C_TEXT)
        elif otype[sel] == 10:
            n = put_str(p, 0, "INT ")
            n = put_num(p, n, olit_int[sel])
            mem_set8(p + n, 0)
            rect(132, 377, 17, 11, C_BTN)
            draw_text(138, 379, "-", C_TEXT)
            rect(153, 377, 17, 11, C_BTN)
            draw_text(159, 379, "+", C_TEXT)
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
        draw_text(10, 379, addr(tbuf[0]), C_TEXT)'''

rep(sel_prop_old, sel_prop_new, "SELECTED Camera FOV & Light INT controls")

tl_old = '''    # Insert Keyframe button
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

tl_new = '''    # Insert Keyframe (I), Ease toggle (E), Delete Key (X) buttons
    rect(220, tly + 4, 15, 16, 0x4A3C1E)
    draw_text(225, tly + 9, "I", 0xFFD24A)
    if cur_kf_eased() != 0:
        rect(238, tly + 4, 15, 16, 0x4A2E66)
        draw_text(243, tly + 9, "E", 0xE6B8FF)
    else:
        rect(238, tly + 4, 15, 16, C_BTN)
        draw_text(243, tly + 9, "E", C_DIM)
    rect(256, tly + 4, 15, 16, 0x4E292A)
    draw_text(261, tly + 9, "X", 0xFF8888)
    # Frame readout
    p = u64(addr(tbuf[0]))
    n = put_str(p, 0, "F")
    if cur_frame < 10:
        mem_set8(p + n, 48)
        n += 1
    n = put_dec(p, n, cur_frame)
    n = put_str(p, n, "/60")
    mem_set8(p + n, 0)
    draw_text(276, tly + 9, addr(tbuf[0]), C_TEXT)
    # Scrub track (x = 328..790, width 462)
    rect(328, tly + 6, 462, 12, 0x141822)
    rect(328, tly + 11, 462, 2, 0x2E364A)
    tf: u64 = 1
    while tf <= ANIM_END:
        tx_ = 328 + (tf - 1) * 460 / (ANIM_END - 1)
        if tf == 1 or (tf % 5) == 0:
            rect(tx_, tly + 6, 1, 5, 0x4A546E)
        tf += 1
    # Keyframe markers (purple if eased, gold if linear)
    ki2: u64 = 0
    while ki2 < nkf:
        kfr = u64(kf_fr[ki2])
        kx_ = 328 + (kfr - 1) * 460 / (ANIM_END - 1)
        if u64(kf_obj[ki2]) == sel:
            kc = 0xFFD24A
            if kf_ease[ki2] != 0:
                kc = 0xDD88FF
            rect(kx_ - 2, tly + 8, 5, 8, kc)
        else:
            rect(kx_ - 1, tly + 9, 3, 6, 0x887030)
        ki2 += 1
    # Playhead
    px_h = 328 + (cur_frame - 1) * 460 / (ANIM_END - 1)
    rect(px_h - 1, tly + 3, 3, 18, 0x66EEBB)
    if rename_on != 0:
        rhx: u64 = PANEL + 14
        rhy: u64 = TOPBAR + 10
        rect(rhx, rhy, 300, 24, 0x1B1F2B)
        rect(rhx, rhy, 300, 1, 0x88CCFF)
        rect(rhx, rhy + 23, 300, 1, 0x88CCFF)
        p = u64(addr(tbuf[0]))
        n = put_str(p, 0, "RENAME: ")
        ri_: u64 = 0
        while ri_ < rename_len and n < 100:
            mem_set8(p + n, u64(rename_buf[ri_]))
            n += 1
            ri_ += 1
        n = put_str(p, n, "|")
        mem_set8(p + n, 0)
        draw_text(rhx + 10, rhy + 8, addr(tbuf[0]), 0x88CCFF)'''

rep(tl_old, tl_new, "timeline E/X buttons + rename HUD")

# 14. handle_key(): inline rename input, Alt+R rename, Alt+E ease, Alt+K del key, Shift+K clear keys (obj) / knife (edit)
rename_key_handler = '''    if rename_on != 0:
        if e == 0 and code == 0x01:
            rename_on = 0
            set_status("Rename cancelled", 0)
            show()
            return
        if e == 0 and code == 0x1C:
            commit_rename()
            show()
            log_state("rename")
            return
        if e == 0 and code == 0x0E:
            if rename_len > 0:
                rename_len -= 1
                rename_buf[rename_len] = 0
                show()
            return
        ch_r: u64 = 0
        if e == 0 and code >= 0x02 and code <= 0x0B:
            if code == 0x0B:
                ch_r = 48
            else:
                ch_r = 48 + (code - 1)
        elif e == 0 and code == 0x0C and shift != 0:
            ch_r = 95
        elif e == 0:
            # QWERTY letter decode for scancodes
            if code == 0x10:
                ch_r = 113
            elif code == 0x11:
                ch_r = 119
            elif code == 0x12:
                ch_r = 101
            elif code == 0x13:
                ch_r = 114
            elif code == 0x14:
                ch_r = 116
            elif code == 0x15:
                ch_r = 121
            elif code == 0x16:
                ch_r = 117
            elif code == 0x17:
                ch_r = 105
            elif code == 0x18:
                ch_r = 111
            elif code == 0x19:
                ch_r = 112
            elif code == 0x1E:
                ch_r = 97
            elif code == 0x1F:
                ch_r = 115
            elif code == 0x20:
                ch_r = 100
            elif code == 0x21:
                ch_r = 102
            elif code == 0x22:
                ch_r = 103
            elif code == 0x23:
                ch_r = 104
            elif code == 0x24:
                ch_r = 106
            elif code == 0x25:
                ch_r = 107
            elif code == 0x26:
                ch_r = 108
            elif code == 0x2C:
                ch_r = 122
            elif code == 0x2D:
                ch_r = 120
            elif code == 0x2E:
                ch_r = 99
            elif code == 0x2F:
                ch_r = 118
            elif code == 0x30:
                ch_r = 98
            elif code == 0x31:
                ch_r = 110
            elif code == 0x32:
                ch_r = 109
        if ch_r != 0 and rename_len < 24:
            rename_buf[rename_len] = u8(ch_r)
            rename_len += 1
            rename_buf[rename_len] = 0
            show()
        return
'''

rep(
    "    # Modal transform active:",
    rename_key_handler + "    # Modal transform active:",
    "handle_key rename mode"
)

rep(
    "    elif e == 0 and code == 0x13:\n"
    "        if ctrl != 0:\n"
    "            do_redo()\n"
    "        elif shift != 0 and edit_mode != 0:\n"
    "            edit_spin()\n",
    "    elif e == 0 and code == 0x13:\n"
    "        if ctrl != 0:\n"
    "            do_redo()\n"
    "        elif alt != 0 and edit_mode == 0:\n"
    "            start_rename()\n"
    "        elif shift != 0 and edit_mode != 0:\n"
    "            edit_spin()\n",
    "key Alt+R rename"
)

rep(
    "    elif e == 0 and code == 0x25:\n"
    "        cycle_color()\n",
    "    elif e == 0 and code == 0x25:\n"
    "        if edit_mode != 0 and shift != 0:\n"
    "            edit_knife()\n"
    "        elif edit_mode == 0 and alt != 0:\n"
    "            do_kf_del(0)\n"
    "        elif edit_mode == 0 and shift != 0:\n"
    "            do_kf_del(1)\n"
    "        else:\n"
    "            cycle_color()\n",
    "key Shift+K knife/clear, Alt+K del key"
)

rep(
    "    elif e == 0 and code == 0x12:\n"
    "        if edit_mode != 0:\n"
    "            edit_extrude()\n"
    "        else:\n"
    "            do_export()\n",
    "    elif e == 0 and code == 0x12:\n"
    "        if edit_mode != 0:\n"
    "            edit_extrude()\n"
    "        elif alt != 0:\n"
    "            do_kf_ease()\n"
    "        else:\n"
    "            do_export()\n",
    "key Alt+E ease toggle"
)

# 15. handle_button(): Camera FOV / Light INT -/+ clicks, Outliner click-to-select, Timeline E/X + updated scrub track
rep(
    "            # Tab clicks: OBJECTS | MODS\n",
    "            # Camera FOV / Light INT -/+ buttons in SELECTED box\n"
    "            if my >= 376 and my <= 389 and sel != 999 and sel < nnames and obj_on[sel] != 0:\n"
    "                if otype[sel] == 9:\n"
    "                    if mx >= 132 and mx < 150:\n"
    "                        do_set_cam_fov(0.0 - 0.15)\n"
    "                        show()\n"
    '                        log_state("cam_prop")\n'
    "                    elif mx >= 153 and mx < 171:\n"
    "                        do_set_cam_fov(0.15)\n"
    "                        show()\n"
    '                        log_state("cam_prop")\n'
    "                elif otype[sel] == 10:\n"
    "                    if mx >= 132 and mx < 150:\n"
    "                        do_set_light_int(0.0 - 0.2)\n"
    "                        show()\n"
    '                        log_state("light_prop")\n'
    "                    elif mx >= 153 and mx < 171:\n"
    "                        do_set_light_int(0.2)\n"
    "                        show()\n"
    '                        log_state("light_prop")\n'
    "            # Tab clicks: OBJECTS | MODS\n",
    "handle_button cam FOV & light INT"
)

rep(
    "            elif panel_tab == 1 and my >= 412 and my < 425:\n",
    "            elif panel_tab == 0 and my >= 413 and my < 518 and mx >= 8 and mx < PANEL - 8:\n"
    "                live_c: u64[64]\n"
    "                nl_c: u64 = 0\n"
    "                sp_c: u64 = 0\n"
    "                oc_: u64 = 0\n"
    "                while oc_ < nnames:\n"
    "                    if obj_on[oc_] != 0:\n"
    "                        if oc_ == sel:\n"
    "                            sp_c = nl_c\n"
    "                        live_c[nl_c] = oc_\n"
    "                        nl_c += 1\n"
    "                    oc_ += 1\n"
    "                fst_c: u64 = 0\n"
    "                if sel != 999 and sp_c >= 7:\n"
    "                    fst_c = sp_c - 6\n"
    "                row_c = u64(my - 413) / 15\n"
    "                if fst_c + row_c < nl_c:\n"
    "                    sel = live_c[fst_c + row_c]\n"
    "                    clear_osel()\n"
    "                    show()\n"
    '                    log_state("outliner")\n'
    "            elif panel_tab == 1 and my >= 412 and my < 425:\n",
    "handle_button outliner click-to-select"
)

rep(
    "            elif mx >= 220 and mx < 237:\n"
    "                do_keyframe()\n"
    "                show()\n"
    '                log_state("timeline")\n'
    "            elif mx >= 294 and mx <= 790:\n"
    "                tl_scrub = 1\n"
    "                rx_t = mx - 296\n"
    "                if rx_t < 0:\n"
    "                    rx_t = 0\n"
    "                if rx_t > 490:\n"
    "                    rx_t = 490\n"
    "                set_frame(1 + u64(rx_t) * (ANIM_END - 1) / 490)\n"
    "                show()\n"
    '                log_state("timeline")\n',
    "            elif mx >= 220 and mx < 236:\n"
    "                do_keyframe()\n"
    "                show()\n"
    '                log_state("timeline")\n'
    "            elif mx >= 238 and mx < 254:\n"
    "                do_kf_ease()\n"
    "                show()\n"
    '                log_state("timeline")\n'
    "            elif mx >= 256 and mx < 272:\n"
    "                do_kf_del(shift)\n"
    "                show()\n"
    '                log_state("timeline")\n'
    "            elif mx >= 326 and mx <= 792:\n"
    "                tl_scrub = 1\n"
    "                rx_t = mx - 328\n"
    "                if rx_t < 0:\n"
    "                    rx_t = 0\n"
    "                if rx_t > 460:\n"
    "                    rx_t = 460\n"
    "                set_frame(1 + u64(rx_t) * (ANIM_END - 1) / 460)\n"
    "                show()\n"
    '                log_state("timeline")\n',
    "handle_button timeline E/X + scrub"
)

rep(
    "        rx_t = last_mx - 296\n"
    "        if rx_t < 0:\n"
    "            rx_t = 0\n"
    "        if rx_t > 490:\n"
    "            rx_t = 490\n"
    "        nf_ = 1 + u64(rx_t) * (ANIM_END - 1) / 490\n",
    "        rx_t = last_mx - 328\n"
    "        if rx_t < 0:\n"
    "            rx_t = 0\n"
    "        if rx_t > 460:\n"
    "            rx_t = 460\n"
    "        nf_ = 1 + u64(rx_t) * (ANIM_END - 1) / 460\n",
    "handle_move timeline scrub"
)

open(path, "w").write(src)
print("Successfully patched kiln.cud for Stage 15!")
