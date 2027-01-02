#!/usr/bin/env python3
import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
from pathlib import Path

kiln_p = Path((_KILN_REPO + '/examples/user/kiln.cud'))
src = kiln_p.read_text()

def rep(old, new, label):
    global src
    assert old in src, f"Missing anchor: {label}"
    assert src.count(old) == 1, f"Ambiguous anchor ({src.count(old)}): {label}"
    src = src.replace(old, new, 1)
    print(f"OK: {label}")

# 1. Parse new opcodes 59..61 (set_spot_prop, set_col, set_vis)
rep('''            elif tok_is("smooth_brush") != 0:
                kind = 58''',
'''            elif tok_is("smooth_brush") != 0:
                kind = 58
            elif tok_is("set_spot_prop") != 0:
                kind = 59
            elif tok_is("set_col") != 0:
                kind = 60
            elif tok_is("set_vis") != 0:
                kind = 61''', "parse_line opcodes 59..61")

rep('''if is_add != 0 or (kind >= 2 and kind <= 4) or kind == 7 or (kind >= 10 and kind <= 32) or (kind >= 37 and kind <= 58):''',
'''if is_add != 0 or (kind >= 2 and kind <= 4) or kind == 7 or (kind >= 10 and kind <= 32) or (kind >= 37 and kind <= 61):''',
    "parse_line name= validation up to 61")

# 2. Add Stage 18 globals (ospot_ang, ospot_aim, ocoll, lt_co, lt_ci)
rep('''lt_dx: f64[3]
lt_dy: f64[3]
lt_dz: f64[3]''',
'''lt_dx: f64[3]
lt_dy: f64[3]
lt_dz: f64[3]
lt_co: f64[3]
lt_ci: f64[3]
ospot_ang: f64[64]
ospot_aim: u64[64]
ocoll: u8[64]''', "Stage 18 globals")

# 3. Upgrade SMAP_N 256 -> 512 (smap: i32[262144])
rep('''SMAP_N = 256
smap: i32[65536]''',
'''SMAP_N = 512
smap: i32[262144]''', "SMAP_N 512x512")

# 4. Initialize Stage 18 arrays (and ohid[i]=0) in replay()
rep('''        olit_mode[i] = 0
        opar[i] = 999
        ouv_mode[i] = 0
        otex_sc[i] = 1.0''',
'''        olit_mode[i] = 0
        opar[i] = 999
        ouv_mode[i] = 0
        otex_sc[i] = 1.0
        ospot_ang[i] = 0.72
        ospot_aim[i] = 999
        ocoll[i] = 0
        ohid[i] = 0''', "replay init Stage 18 arrays + ohid")

# 5. Execute ops 59..61 in replay()
rep('''            elif k == 58 and obj_on[o] != 0:
                do_smooth_brush_obj(o)
                live_ops += 1''',
'''            elif k == 58 and obj_on[o] != 0:
                do_smooth_brush_obj(o)
                live_ops += 1
            elif k == 59 and obj_on[o] != 0:
                ca_ = op_px[i]
                if ca_ >= 0.45 and ca_ <= 0.94:
                    ospot_ang[o] = ca_
                if op_rname[i] < 256:
                    tp = u64(addr(rnames[0])) + op_rname[i] * 64
                    if mem_get8(tp) == 110 and mem_get8(tp + 1) == 111 and mem_get8(tp + 2) == 110 and mem_get8(tp + 3) == 101 and mem_get8(tp + 4) == 0:
                        ospot_aim[o] = 999
                    elif mem_get8(tp) != 0:
                        ao_ = find_dname(tp)
                        if ao_ == 999:
                            ao_ = find_name(tp)
                        if ao_ != 999 and ao_ != o and obj_on[ao_] != 0:
                            ospot_aim[o] = ao_
                live_ops += 1
            elif k == 60 and obj_on[o] != 0:
                ocoll[o] = u8(u64(op_a[i]) & 3)
                live_ops += 1
            elif k == 61 and obj_on[o] != 0:
                if op_a[i] != 0.0:
                    ohid[o] = 0
                else:
                    ohid[o] = 1
                live_ops += 1''', "replay ops 59..61")

# 6. Upgrade smap_tri and build_shadow_map to 512x512
rep('''    if maxx > 256:
        maxx = 256
    if maxy > 256:
        maxy = 256''',
'''    if maxx > 512:
        maxx = 512
    if maxy > 512:
        maxy = 512''', "smap_tri clamp 512")

rep('''        ld = dr
        row = u64(y) * 256''',
'''        ld = dr
        row = u64(y) * 512''', "smap_tri row stride 512")

rep('''    sm_ox = minu
    sm_oy = minv
    sm_sx = 250.0 / spu
    sm_sy = 250.0 / spv
    sm64: ptr[u64] = ptr[u64](addr(smap[0]))
    sm_neg: u64 = u64(u32(i32(0 - 2000000000)))
    sm_pair: u64 = sm_neg | (sm_neg << 32)
    zi: u64 = 0
    while zi < 32768:
        sm64[zi] = sm_pair
        zi += 1''',
'''    sm_ox = minu
    sm_oy = minv
    sm_sx = 504.0 / spu
    sm_sy = 504.0 / spv
    sm64: ptr[u64] = ptr[u64](addr(smap[0]))
    sm_neg: u64 = u64(u32(i32(0 - 2000000000)))
    sm_pair: u64 = sm_neg | (sm_neg << 32)
    zi: u64 = 0
    while zi < 131072:
        sm64[zi] = sm_pair
        zi += 1''', "build_shadow_map 512x512 clear & scale")

# 7. Fast 3x3 soft PCF (4-corner early-out) in tri_gouraud_rgb (both tex and untex) and tri_smap (both tex and untex)
# 7a. tri_gouraud_rgb textured branch
rep('''                        if shadows_on != 0:
                            su = lu >> 16
                            sv = lv >> 16
                            if su >= 0 and su < 255 and sv >= 0 and sv < 255:
                                cmp = i32((ld >> 4) + 720)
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
                                    tmul = (tmul * (256 - ssc * 28)) >> 8''',
'''                        if shadows_on != 0:
                            su = lu >> 16
                            sv = lv >> 16
                            if su >= 1 and su < 511 and sv >= 1 and sv < 511:
                                cmp = i32((ld >> 4) + 640)
                                sidx = u64(sv) * 512 + u64(su)
                                ssc: i64 = 0
                                if smp[sidx - 513] > cmp:
                                    ssc += 1
                                if smp[sidx - 511] > cmp:
                                    ssc += 1
                                if smp[sidx + 511] > cmp:
                                    ssc += 1
                                if smp[sidx + 513] > cmp:
                                    ssc += 1
                                if ssc == 4:
                                    ssc = 9
                                elif ssc > 0:
                                    if smp[sidx] > cmp:
                                        ssc += 1
                                    if smp[sidx - 512] > cmp:
                                        ssc += 1
                                    if smp[sidx + 512] > cmp:
                                        ssc += 1
                                    if smp[sidx - 1] > cmp:
                                        ssc += 1
                                    if smp[sidx + 1] > cmp:
                                        ssc += 1
                                if ssc > 0:
                                    tmul = (tmul * (256 - ssc * 12)) >> 8''', "tri_gouraud_rgb tex 512x512 3x3 PCF")

# 7b. tri_gouraud_rgb untextured shadowed branch
rep('''                        su = lu >> 16
                        sv = lv >> 16
                        if su >= 0 and su < 255 and sv >= 0 and sv < 255:
                            cmp = i32((ld >> 4) + 380)
                            sidx = u64(sv) * 256 + u64(su)
                            t0: i64 = 0
                            if smp[sidx] > cmp:
                                t0 = 1
                            t3: i64 = 0
                            if smp[sidx + 257] > cmp:
                                t3 = 1
                            sc: i64 = 0
                            if t0 != 0 and t3 != 0:
                                sc = 4
                            elif t0 != t3:
                                sc = 1
                                if smp[sidx + 1] > cmp:
                                    sc += 1
                                if smp[sidx + 256] > cmp:
                                    sc += 1
                            if sc > 0:
                                mult = 256 - sc * 28''',
'''                        su = lu >> 16
                        sv = lv >> 16
                        if su >= 1 and su < 511 and sv >= 1 and sv < 511:
                            cmp = i32((ld >> 4) + 380)
                            sidx = u64(sv) * 512 + u64(su)
                            sc: i64 = 0
                            if smp[sidx - 513] > cmp:
                                sc += 1
                            if smp[sidx - 511] > cmp:
                                sc += 1
                            if smp[sidx + 511] > cmp:
                                sc += 1
                            if smp[sidx + 513] > cmp:
                                sc += 1
                            if sc == 4:
                                sc = 9
                            elif sc > 0:
                                if smp[sidx] > cmp:
                                    sc += 1
                                if smp[sidx - 512] > cmp:
                                    sc += 1
                                if smp[sidx + 512] > cmp:
                                    sc += 1
                                if smp[sidx - 1] > cmp:
                                    sc += 1
                                if smp[sidx + 1] > cmp:
                                    sc += 1
                            if sc > 0:
                                mult = 256 - sc * 12''', "tri_gouraud_rgb untex 512x512 3x3 PCF")

# 7c. tri_smap textured branch
rep('''                        if shadows_on != 0 and face_lit != 0:
                            su = lu >> 16
                            sv = lv >> 16
                            if su >= 0 and su < 255 and sv >= 0 and sv < 255:
                                cmp = i32(ld >> 4) + face_sbias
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
                                    mult = 256 - ssc * 28''',
'''                        if shadows_on != 0 and face_lit != 0:
                            su = lu >> 16
                            sv = lv >> 16
                            if su >= 1 and su < 511 and sv >= 1 and sv < 511:
                                cmp = i32(ld >> 4) + face_sbias
                                sidx = u64(sv) * 512 + u64(su)
                                ssc: i64 = 0
                                if smp[sidx - 513] > cmp:
                                    ssc += 1
                                if smp[sidx - 511] > cmp:
                                    ssc += 1
                                if smp[sidx + 511] > cmp:
                                    ssc += 1
                                if smp[sidx + 513] > cmp:
                                    ssc += 1
                                if ssc == 4:
                                    ssc = 9
                                elif ssc > 0:
                                    if smp[sidx] > cmp:
                                        ssc += 1
                                    if smp[sidx - 512] > cmp:
                                        ssc += 1
                                    if smp[sidx + 512] > cmp:
                                        ssc += 1
                                    if smp[sidx - 1] > cmp:
                                        ssc += 1
                                    if smp[sidx + 1] > cmp:
                                        ssc += 1
                                if ssc > 0:
                                    mult = 256 - ssc * 12''', "tri_smap tex 512x512 3x3 PCF")

# 7d. tri_smap untextured shadowed branch (10-level soft penumbra LUT!)
rep('''    elif shadows_on != 0 and face_lit != 0:
        pcf: u32[5]
        pcf[0] = c_lit
        pcf[1] = u32(shade(tri_col, 0.89))
        pcf[2] = u32(shade(tri_col, 0.78))
        pcf[3] = u32(shade(tri_col, 0.67))
        pcf[4] = u32(tri_shcol)
        c_sh: u32 = pcf[4]''',
'''    elif shadows_on != 0 and face_lit != 0:
        pcf: u32[10]
        pcf[0] = c_lit
        pcf[1] = u32(shade(tri_col, 0.95))
        pcf[2] = u32(shade(tri_col, 0.90))
        pcf[3] = u32(shade(tri_col, 0.85))
        pcf[4] = u32(shade(tri_col, 0.80))
        pcf[5] = u32(shade(tri_col, 0.75))
        pcf[6] = u32(shade(tri_col, 0.70))
        pcf[7] = u32(shade(tri_col, 0.65))
        pcf[8] = u32(shade(tri_col, 0.60))
        pcf[9] = u32(tri_shcol)
        c_sh: u32 = pcf[9]''', "tri_smap untex 10-level PCF LUT")

rep('''                        if su >= 0 and su < 255 and sv >= 0 and sv < 255:
                            cmp = i32(ld >> 4) + face_sbias
                            sidx = u64(sv) * 256 + u64(su)
                            t0: u64 = 0
                            if smp[sidx] > cmp:
                                t0 = 1
                            t3: u64 = 0
                            if smp[sidx + 257] > cmp:
                                t3 = 1
                            if t0 == 0 and t3 == 0:
                                col = c_lit
                            elif t0 != 0 and t3 != 0:
                                col = c_sh
                            else:
                                sc: u64 = 1
                                if smp[sidx + 1] > cmp:
                                    sc += 1
                                if smp[sidx + 256] > cmp:
                                    sc += 1
                                col = pcf[sc]''',
'''                        if su >= 1 and su < 511 and sv >= 1 and sv < 511:
                            cmp = i32(ld >> 4) + face_sbias
                            sidx = u64(sv) * 512 + u64(su)
                            sc: u64 = 0
                            if smp[sidx - 513] > cmp:
                                sc += 1
                            if smp[sidx - 511] > cmp:
                                sc += 1
                            if smp[sidx + 511] > cmp:
                                sc += 1
                            if smp[sidx + 513] > cmp:
                                sc += 1
                            if sc == 0:
                                col = c_lit
                            elif sc == 4:
                                col = c_sh
                            else:
                                if smp[sidx] > cmp:
                                    sc += 1
                                if smp[sidx - 512] > cmp:
                                    sc += 1
                                if smp[sidx + 512] > cmp:
                                    sc += 1
                                if smp[sidx - 1] > cmp:
                                    sc += 1
                                if smp[sidx + 1] > cmp:
                                    sc += 1
                                col = pcf[sc]''', "tri_smap untex 512x512 3x3 PCF")

# 8. Spot cone angle + aim target in eval_blinn() and render()
rep('''                if lt_pnt[li] == 2:
                    # Spot light cone falloff (cos_outer=0.72, cos_inner=0.90)
                    scos = (0.0 - lx) * lt_dx[li] + (0.0 - ly) * lt_dy[li] + (0.0 - lz) * lt_dz[li]
                    if scos <= 0.72:
                        att = 0.0
                    elif scos < 0.90:
                        st_ = (scos - 0.72) / 0.18
                        att = att * st_ * st_ * (3.0 - 2.0 * st_)''',
'''                if lt_pnt[li] == 2:
                    scos = (0.0 - lx) * lt_dx[li] + (0.0 - ly) * lt_dy[li] + (0.0 - lz) * lt_dz[li]
                    co_ = lt_co[li]
                    ci_ = lt_ci[li]
                    if scos <= co_:
                        att = 0.0
                    elif scos < ci_:
                        st_ = (scos - co_) / (ci_ - co_)
                        att = att * st_ * st_ * (3.0 - 2.0 * st_)''', "eval_blinn per-light spot cone")

rep('''                if olit_mode[lo_scan] == 2:
                    # Aim spot light toward scene center (0.0, 0.7, 0.0)
                    sdx = 0.0 - lx_
                    sdy = 0.7 - ly_
                    sdz = 0.0 - lz_
                    sdl = sqrt(sdx * sdx + sdy * sdy + sdz * sdz)
                    if sdl > 0.001:
                        lt_dx[nlits] = sdx / sdl
                        lt_dy[nlits] = sdy / sdl
                        lt_dz[nlits] = sdz / sdl
                    else:
                        lt_dx[nlits] = 0.0
                        lt_dy[nlits] = 0.0 - 1.0
                        lt_dz[nlits] = 0.0''',
'''                if olit_mode[lo_scan] == 2:
                    tx_: f64 = 0.0
                    ty_: f64 = 0.7
                    tz_: f64 = 0.0
                    ao_ = ospot_aim[lo_scan]
                    if ao_ != 999 and ao_ < nnames and obj_on[ao_] != 0:
                        tx_ = centroid(ao_, 0)
                        ty_ = centroid(ao_, 1)
                        tz_ = centroid(ao_, 2)
                    sdx = tx_ - lx_
                    sdy = ty_ - ly_
                    sdz = tz_ - lz_
                    sdl = sqrt(sdx * sdx + sdy * sdy + sdz * sdz)
                    if sdl > 0.001:
                        lt_dx[nlits] = sdx / sdl
                        lt_dy[nlits] = sdy / sdl
                        lt_dz[nlits] = sdz / sdl
                    else:
                        lt_dx[nlits] = 0.0
                        lt_dy[nlits] = 0.0 - 1.0
                        lt_dz[nlits] = 0.0
                    co_s = ospot_ang[lo_scan]
                    ci_s = co_s + 0.14
                    if ci_s > 0.98:
                        ci_s = 0.98
                    lt_co[nlits] = co_s
                    lt_ci[nlits] = ci_s''', "render() per-light spot aim & cone")

# 9. Add Stage 18 actions: do_set_spot_ang, do_set_spot_aim, do_cycle_coll, do_set_vis, and op_short_name()
rep('''@unsafe
def do_toggle_light_mode():''',
'''def op_short_name(k: u64) -> ptr[u8]:
    if k == 1:
        return "add_box"
    elif k == 2:
        return "move"
    elif k == 3:
        return "rotate"
    elif k == 4:
        return "scale"
    elif k == 7:
        return "delete"
    elif k == 8:
        return "add_pyr"
    elif k == 9:
        return "add_cyl"
    elif k == 10:
        return "color"
    elif k == 28:
        return "add_sph"
    elif k == 29:
        return "add_tor"
    elif k == 43:
        return "set_tex"
    elif k == 46:
        return "add_cam"
    elif k == 47:
        return "add_lit"
    elif k == 53:
        return "rename"
    elif k == 54:
        return "knife"
    elif k == 55:
        return "parent"
    elif k == 56:
        return "lit_mod"
    elif k == 57:
        return "uv_proj"
    elif k == 58:
        return "smooth"
    elif k == 59:
        return "spot"
    elif k == 60:
        return "collect"
    elif k == 61:
        return "set_vis"
    return "edit_op"

@unsafe
def do_set_spot_ang(delta: f64):
    if ensure_sel() == 0 or otype[sel] != 10:
        return
    na = ospot_ang[sel] + delta
    if na < 0.50:
        na = 0.50
    if na > 0.92:
        na = 0.92
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "set_spot_prop name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " a=")
    n = put_num(p, n, na)
    n = put_str(p, n, " to=")
    if ospot_aim[sel] != 999 and obj_on[ospot_aim[sel]] != 0:
        n = put_str(p, n, name_ptr(ospot_aim[sel]))
    else:
        n = put_str(p, n, "none")
    mem_set8(p + n, 10)
    n += 1
    append_line(p, n)
    set_status("Spot cone angle updated", 0)
    log_state("spot_prop")

@unsafe
def do_set_spot_aim():
    if ensure_sel() == 0 or otype[sel] != 10:
        return
    tgt: u64 = 999
    if ospot_aim[sel] == 999:
        k: u64 = 0
        while k < nnames:
            if k != sel and obj_on[k] != 0 and osel[k] != 0 and otype[k] != 9 and otype[k] != 10:
                tgt = k
                break
            k += 1
        if tgt == 999:
            k = sel
            while k > 0:
                k -= 1
                if obj_on[k] != 0 and otype[k] != 9 and otype[k] != 10:
                    tgt = k
                    break
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "set_spot_prop name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " a=")
    n = put_num(p, n, ospot_ang[sel])
    n = put_str(p, n, " to=")
    if tgt != 999:
        n = put_str(p, n, name_ptr(tgt))
    else:
        n = put_str(p, n, "none")
    mem_set8(p + n, 10)
    n += 1
    append_line(p, n)
    if tgt != 999:
        set_status("Spot aimed at target", 0)
    else:
        set_status("Spot aimed at center", 0)
    log_state("spot_prop")

@unsafe
def do_cycle_coll():
    if ensure_sel() == 0:
        return
    nc = (u64(ocoll[sel]) + 1) & 3
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "set_col name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " m=")
    n = put_dec(p, n, nc)
    mem_set8(p + n, 10)
    n += 1
    append_line(p, n)
    if nc == 0:
        set_status("Collection: Main", 0)
    elif nc == 1:
        set_status("Collection: Props", 0)
    elif nc == 2:
        set_status("Collection: Rig", 0)
    else:
        set_status("Collection: FX", 0)
    log_state("set_col")

@unsafe
def do_set_vis(o: u64, vis_on: u64):
    if o >= nnames or obj_on[o] == 0:
        return
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "set_vis name=")
    n = put_str(p, n, name_ptr(o))
    n = put_str(p, n, " on=")
    n = put_dec(p, n, vis_on)
    mem_set8(p + n, 10)
    n += 1
    append_line(p, n)
    smap_dirty = 1
    log_state("outliner_vis")

@unsafe
def do_toggle_light_mode():''', "Stage 18 actions + op_short_name")

# 10. 3-Tab Sidebar (OBJS | MODS | HIST) + Collection Badges + HISTORY Scrubber Panel
rep('''    # Tab bar: OBJECTS | MODS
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
        draw_text(142, 400, addr(tbuf[0]), 0xFFD24A)''',
'''    # Tab bar: OBJS | MODS | HIST
    c_t0 = 0x1F2433
    c_t1 = 0x1F2433
    c_t2 = 0x1F2433
    if panel_tab == 0:
        c_t0 = 0x333D58
    elif panel_tab == 1:
        c_t1 = 0x333D58
    else:
        c_t2 = 0x333D58
    rect(8, 396, 56, 14, c_t0)
    rect(66, 396, 56, 14, c_t1)
    rect(124, 396, 56, 14, c_t2)
    ocol_t = C_DIM
    if panel_tab == 0:
        ocol_t = C_ACCENT
    draw_text(12, 400, "OBJS", ocol_t)
    p = u64(addr(tbuf[0]))
    n = put_dec(p, 0, live_count())
    mem_set8(p + n, 0)
    draw_text(44, 400, addr(tbuf[0]), C_TEXT)
    mcol = C_DIM
    if panel_tab == 1:
        mcol = C_ACCENT
    elif sel != 999 and sel < nnames and obj_on[sel] != 0 and omod_n[sel] > 0:
        mcol = 0xFFD24A
    draw_text(72, 400, "MODS", mcol)
    if sel != 999 and sel < nnames and obj_on[sel] != 0 and omod_n[sel] > 0:
        p = u64(addr(tbuf[0]))
        n = put_dec(p, 0, omod_n[sel])
        mem_set8(p + n, 0)
        draw_text(104, 400, addr(tbuf[0]), 0xFFD24A)
    hcol = C_DIM
    if panel_tab == 2:
        hcol = C_ACCENT
    draw_text(132, 400, "HIST", hcol)''', "3-tab bar OBJS | MODS | HIST")

# Collection badge (M/P/R/F) on Outliner rows
rep('''            if ohid[o] != 0:
                draw_text(nx_o, y, name_ptr(o), C_DIM)
                draw_text(PANEL - 30, y, "[H]", 0xE07070)
            else:
                draw_text(nx_o, y, name_ptr(o), col2)
                draw_text(PANEL - 30, y, "[V]", C_DIM)''',
'''            cc_ = u64(ocoll[o])
            if cc_ == 1:
                draw_text(PANEL - 44, y, "P", 0xFFD24A)
            elif cc_ == 2:
                draw_text(PANEL - 44, y, "R", 0x70E8A0)
            elif cc_ == 3:
                draw_text(PANEL - 44, y, "F", 0xC888FF)
            else:
                draw_text(PANEL - 44, y, "M", C_DIM)
            if ohid[o] != 0:
                draw_text(nx_o, y, name_ptr(o), C_DIM)
                draw_text(PANEL - 30, y, "[H]", 0xE07070)
            else:
                draw_text(nx_o, y, name_ptr(o), col2)
                draw_text(PANEL - 30, y, "[V]", C_DIM)''', "Outliner collection badges M/P/R/F")

# Render HISTORY tab when panel_tab == 2
rep('''    else:
        # Modifier Panel: quick-add row + up to 4 stacked modifier cards''',
'''    elif panel_tab == 2:
        # History Scrubber Panel: click any row to jump directly to that journal head!
        hfst: u64 = 0
        if head >= 6:
            hfst = head - 5
        if hfst + 7 > nops + 1 and nops + 1 >= 7:
            hfst = nops + 1 - 7
        hy: u64 = 416
        hrow: u64 = 0
        while hrow < 7 and hfst + hrow <= nops:
            hi_ = hfst + hrow
            hcol2 = C_TEXT
            if hi_ == head:
                hcol2 = C_ACCENT
                rect(8, hy - 3, PANEL - 16, 13, 0x333D58)
            elif hi_ > head:
                hcol2 = C_DIM
            p = u64(addr(tbuf[0]))
            n = put_str(p, 0, "#")
            n = put_dec(p, n, hi_)
            n = put_str(p, n, " ")
            if hi_ == 0:
                n = put_str(p, n, "init")
            else:
                n = put_str(p, n, op_short_name(op_kind[hi_ - 1]))
            mem_set8(p + n, 0)
            draw_text(14, hy, addr(tbuf[0]), hcol2)
            hy += 15
            hrow += 1
    else:
        # Modifier Panel: quick-add row + up to 4 stacked modifier cards''', "HISTORY tab UI rendering")

# 11. Tab clicks (OBJS | MODS | HIST), journaled Outliner [V]/[H], and HISTORY row click-to-jump
rep('''            # Tab clicks: OBJECTS | MODS
            if my >= 395 and my <= 410:
                if mx >= 8 and mx < 94:
                    panel_tab = 0
                    show()
                elif mx >= 95 and mx < 182:
                    panel_tab = 1
                    show()
            elif panel_tab == 0 and my >= 413 and my < 518 and mx >= 8 and mx < PANEL - 8:
                live_c: u64[64]
                nl_c: u64 = 0
                sp_c: u64 = 0
                oc_: u64 = 0
                while oc_ < nnames:
                    if obj_on[oc_] != 0:
                        if oc_ == sel:
                            sp_c = nl_c
                        live_c[nl_c] = oc_
                        nl_c += 1
                    oc_ += 1
                fst_c: u64 = 0
                if sel != 999 and sp_c >= 7:
                    fst_c = sp_c - 6
                row_c = u64(my - 413) / 15
                if fst_c + row_c < nl_c:
                    tgt_o = live_c[fst_c + row_c]
                    if mx >= PANEL - 34:
                        if ohid[tgt_o] != 0:
                            ohid[tgt_o] = 0
                        else:
                            ohid[tgt_o] = 1
                        show()
                        log_state("outliner_vis")
                    else:
                        sel = tgt_o
                        clear_osel()
                        show()
                        log_state("outliner")''',
'''            # Tab clicks: OBJS | MODS | HIST
            if my >= 395 and my <= 410:
                if mx >= 8 and mx < 65:
                    panel_tab = 0
                    show()
                elif mx >= 66 and mx < 123:
                    panel_tab = 1
                    show()
                elif mx >= 124 and mx < 182:
                    panel_tab = 2
                    show()
            elif panel_tab == 2 and my >= 413 and my < 518 and mx >= 8 and mx < PANEL - 8:
                hfst_c: u64 = 0
                if head >= 6:
                    hfst_c = head - 5
                if hfst_c + 7 > nops + 1 and nops + 1 >= 7:
                    hfst_c = nops + 1 - 7
                row_h = u64(my - 413) / 15
                if hfst_c + row_h <= nops:
                    head = hfst_c + row_h
                    replay(head)
                    smap_dirty = 1
                    show()
                    log_state("hist_jump")
            elif panel_tab == 0 and my >= 413 and my < 518 and mx >= 8 and mx < PANEL - 8:
                live_c: u64[64]
                nl_c: u64 = 0
                sp_c: u64 = 0
                oc_: u64 = 0
                while oc_ < nnames:
                    if obj_on[oc_] != 0:
                        if oc_ == sel:
                            sp_c = nl_c
                        live_c[nl_c] = oc_
                        nl_c += 1
                    oc_ += 1
                fst_c: u64 = 0
                if sel != 999 and sp_c >= 7:
                    fst_c = sp_c - 6
                row_c = u64(my - 413) / 15
                if fst_c + row_c < nl_c:
                    tgt_o = live_c[fst_c + row_c]
                    if mx >= PANEL - 34:
                        nv_on: u64 = 0
                        if ohid[tgt_o] != 0:
                            nv_on = 1
                        do_set_vis(tgt_o, nv_on)
                        show()
                    else:
                        sel = tgt_o
                        clear_osel()
                        show()
                        log_state("outliner")''', "Tab clicks + HIST jump + journaled set_vis")

# 12. Keybindings: Alt+G (Collection cycle), Alt+A (Spot Aim), Alt+[ / Alt+] (Spot Cone Angle)
rep('''    elif e == 0 and code == 0x22:
        if shift != 0:
            action(7)
        else:
            modal_start(1, 0, 0)
            return''',
'''    elif e == 0 and code == 0x22:
        if alt != 0 and edit_mode == 0:
            do_cycle_coll()
        elif shift != 0:
            action(7)
        else:
            modal_start(1, 0, 0)
            return
    elif e == 0 and code == 0x1E and alt != 0 and edit_mode == 0:
        do_set_spot_aim()
    elif e == 0 and code == 0x1A and alt != 0 and edit_mode == 0:
        do_set_spot_ang(0.08)
    elif e == 0 and code == 0x1B and alt != 0 and edit_mode == 0:
        do_set_spot_ang(0.0 - 0.08)''', "Keybindings Alt+G, Alt+A, Alt+[, Alt+]")

kiln_p.write_text(src)
print("Successfully wrote Stage 18 kiln.cud! Total bytes:", len(src))
