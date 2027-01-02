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

# 1. Add spot-light direction arrays lt_dx/dy/dz[3] right after lt_pnt
rep('''lt_int: f64[3]
lt_pnt: u8[3]''',
'''lt_int: f64[3]
lt_pnt: u8[3]
lt_dx: f64[3]
lt_dy: f64[3]
lt_dz: f64[3]''', "spot light direction arrays")

# 2. Allow 6 texture modes (0..5: None, Checker, Brick, Noise, Wood, Marble) in replay()
rep('''otex[o] = u8(u64(op_a[i]) % 4)''',
'''otex[o] = u8(u64(op_a[i]) % 6)''', "replay set_tex % 6")

# 3. Allow 3 light modes (0=DIR, 1=PNT, 2=SPT) in replay() op 56
rep('''            elif k == 56 and obj_on[o] != 0:
                if op_a[i] != 0.0:
                    olit_mode[o] = 1
                else:
                    olit_mode[o] = 0
                live_ops += 1''',
'''            elif k == 56 and obj_on[o] != 0:
                lm_ = u64(op_a[i]) % 3
                olit_mode[o] = u8(lm_)
                live_ops += 1''', "replay set_light_mode 0..2 (DIR/PNT/SPT)")

# 4. Add fast bilinear noise + procedural texture filter eval_tex_mul(tex, tu, tv) right before tri_gouraud_rgb
rep('''@unsafe
def tri_gouraud_rgb(i0: u64, i1: u64, i2: u64):''',
'''def vnoise_hash(ix: i64, iy: i64) -> i64:
    nh = (ix * 374761393 + iy * 668265263)
    nh = (nh ^ (nh >> 13)) * 1274126177
    return (nh >> 16) & 255

def bilerp_noise(tu: i64, tv: i64) -> i64:
    ix = tu >> 13
    iy = tv >> 13
    fx = (tu & 8191) >> 5
    fy = (tv & 8191) >> 5
    n00 = vnoise_hash(ix, iy)
    n10 = vnoise_hash(ix + 1, iy)
    n01 = vnoise_hash(ix, iy + 1)
    n11 = vnoise_hash(ix + 1, iy + 1)
    nx0 = n00 + (((n10 - n00) * fx) >> 8)
    nx1 = n01 + (((n11 - n01) * fx) >> 8)
    return nx0 + (((nx1 - nx0) * fy) >> 8)

def eval_tex_mul(tex: u64, tu: i64, tv: i64) -> i64:
    if tex == 1:
        # Smooth anti-aliased Checker
        cx = tu >> 14
        cy = tv >> 14
        fx = tu & 16383
        fy = tv & 16383
        par = (cx ^ cy) & 1
        base_m: i64 = 256
        if par != 0:
            base_m = 148
        # soft 2-tap edge feather near cell boundary
        ex = fx
        if 16384 - fx < ex:
            ex = 16384 - fx
        ey = fy
        if 16384 - fy < ey:
            ey = 16384 - fy
        ed = ex
        if ey < ed:
            ed = ey
        if ed < 768:
            # blend toward midpoint 202 near edge
            return 202 + (((base_m - 202) * ed) / 768)
        return base_m
    elif tex == 2:
        # Anti-aliased Brick
        by_r = tv >> 14
        bf_y = tv & 16383
        bx_s = tu + ((by_r & 1) << 14)
        bf_x = bx_s & 32767
        brick_m: i64 = 256
        if ((by_r + (bx_s >> 15)) & 1) != 0:
            brick_m = 204
        if bf_y < 1400 or bf_x < 1400:
            return 136
        if bf_y < 2000:
            return 136 + (((brick_m - 136) * (bf_y - 1400)) / 600)
        if bf_x < 2000:
            return 136 + (((brick_m - 136) * (bf_x - 1400)) / 600)
        return brick_m
    elif tex == 3:
        # True 2x2 bilinear value noise
        nv = bilerp_noise(tu, tv)
        return 140 + ((nv * 116) >> 8)
    elif tex == 4:
        # Procedural Wood: concentric timber rings + bilinear noise grain wobble
        nv = bilerp_noise(tu >> 1, tv << 1)
        wx = (tu & 65535) - 32768
        wy = (tv & 65535) - 32768
        # radial ring coordinate + grain perturbation
        rad = ((wx * wx + wy * wy) >> 18) + (nv << 3)
        ring = rad & 4095
        if ring > 2048:
            ring = 4096 - ring
        # smooth parabolic ring wave (132..256)
        return 132 + ((ring * 124) >> 11)
    else:
        # Procedural Marble: smooth veined bands with bilinear turbulence
        t1 = bilerp_noise(tu, tv)
        t2 = bilerp_noise(tu << 1, tv << 1)
        turb = (t1 * 48) + (t2 * 24)
        ph = (tu * 2 + tv * 3 + turb) & 32767
        if ph > 16384:
            ph = 32768 - ph
        # sharp dark veins in bright stone (136..256)
        v = ph >> 6
        v2 = (v * v) >> 8
        return 136 + ((v2 * 120) >> 8)

@unsafe
def tri_gouraud_rgb(i0: u64, i1: u64, i2: u64):''', "bilinear filter + Wood & Marble eval_tex_mul")

# 5. Wire eval_tex_mul into tri_gouraud_rgb and tri_smap
rep('''                        tmul: i64 = 256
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
                                tmul = 208''',
'''                        tmul: i64 = eval_tex_mul(tri_tex, tu, tv)''', "tri_gouraud_rgb use eval_tex_mul")

rep('''                        col = c_lit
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
                                col = c_mid''',
'''                        tmul_f = u64(eval_tex_mul(tri_tex, tu, tv))
                        cu0 = u64(c_lit)
                        col = u32(((((cu0 >> 16) & 255) * tmul_f >> 8) << 16) | ((((cu0 >> 8) & 255) * tmul_f >> 8) << 8) | (((cu0 & 255) * tmul_f) >> 8))''',
    "tri_smap use eval_tex_mul")

# 6. Spot light cone attenuation in eval_blinn() and spot aim direction in render()
rep('''            if lt_pnt[li] != 0:
                dx = lx - px
                dy = ly - py
                dz = lz - pz
                d2 = dx * dx + dy * dy + dz * dz
                dist = sqrt(d2)
                if dist > 0.001:
                    lx = dx / dist
                    ly = dy / dist
                    lz = dz / dist
                att = 1.4 / (1.0 + 0.045 * dist + 0.025 * d2)''',
'''            if lt_pnt[li] != 0:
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
                if lt_pnt[li] == 2:
                    # Spot light cone falloff (cos_outer=0.72, cos_inner=0.90)
                    scos = (0.0 - lx) * lt_dx[li] + (0.0 - ly) * lt_dy[li] + (0.0 - lz) * lt_dz[li]
                    if scos <= 0.72:
                        att = 0.0
                    elif scos < 0.90:
                        st_ = (scos - 0.72) / 0.18
                        att = att * st_ * st_ * (3.0 - 2.0 * st_)''', "eval_blinn spot light cone falloff")

rep('''            if olit_mode[lo_scan] != 0:
                lt_px[nlits] = lx_
                lt_py[nlits] = ly_
                lt_pz[nlits] = lz_''',
'''            if olit_mode[lo_scan] != 0:
                lt_px[nlits] = lx_
                lt_py[nlits] = ly_
                lt_pz[nlits] = lz_
                if olit_mode[lo_scan] == 2:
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
                        lt_dz[nlits] = 0.0''', "render() spot light aim direction")

# 7. Slope-scaled + normal-offset shadow bias in compute_smooth_normals() (eliminates sphere speckle!)
rep('''    mat = u64(omat[o])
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
        v += 1''',
'''    mat = u64(omat[o])
    v = 0
    while v < nv:
        nl = sqrt(vnx[v] * vnx[v] + vny[v] * vny[v] + vnz[v] * vnz[v])
        nx_v: f64 = 0.0
        ny_v: f64 = 1.0
        nz_v: f64 = 0.0
        if nl > 0.0:
            nx_v = vnx[v] / nl
            ny_v = vny[v] / nl
            nz_v = vnz[v] / nl
        vxw_ = gx(o, v)
        vyw_ = gy(o, v)
        vzw_ = gz(o, v)
        eval_blinn(vxw_, vyw_, vzw_, nx_v, ny_v, nz_v, base, mat)
        vcr[v] = sh_r
        vcg[v] = sh_g
        vcb[v] = sh_b
        if shadows_on != 0:
            nd_s = nx_v * lit_lx + ny_v * lit_ly + nz_v * lit_lz
            if nd_s <= 0.06:
                pld[v] = pld[v] + 4.0
            else:
                slp = 1.0 - nd_s
                noff = 0.05 + 0.09 * slp
                svx = vxw_ + nx_v * noff
                svy = vyw_ + ny_v * noff
                svz = vzw_ + nz_v * noff
                plu[v] = (svx * sm_lrx + svy * sm_lry + svz * sm_lrz - sm_ox) * sm_sx
                plv[v] = (svx * sm_lux + svy * sm_luy + svz * sm_luz - sm_oy) * sm_sy
                pld[v] = (svx * lit_lx + svy * lit_ly + svz * lit_lz) + 0.04 + 0.16 * slp
        v += 1''', "compute_smooth_normals slope-scaled + normal-offset shadow bias")

# 8. Cycle light mode DIR -> PNT -> SPT -> DIR in do_toggle_light_mode() and SELECTED panel
rep('''@unsafe
def do_toggle_light_mode():
    if ensure_sel() == 0 or otype[sel] != 10:
        return
    nm_: u64 = 1
    if olit_mode[sel] != 0:
        nm_ = 0
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "set_light_mode name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " m=")
    n = put_dec(p, n, nm_)
    mem_set8(p + n, 10)
    n += 1
    append_line(p, n)
    if nm_ != 0:
        set_status("Light mode: POINT", 0)
    else:
        set_status("Light mode: DIR", 0)
    log_state("light_mode")''',
'''@unsafe
def do_toggle_light_mode():
    if ensure_sel() == 0 or otype[sel] != 10:
        return
    nm_: u64 = (u64(olit_mode[sel]) + 1) % 3
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "set_light_mode name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " m=")
    n = put_dec(p, n, nm_)
    mem_set8(p + n, 10)
    n += 1
    append_line(p, n)
    if nm_ == 2:
        set_status("Light mode: SPOT", 0)
    elif nm_ == 1:
        set_status("Light mode: POINT", 0)
    else:
        set_status("Light mode: DIR", 0)
    log_state("light_mode")''', "do_toggle_light_mode 3-way DIR/PNT/SPT")

rep('''            rect(92, 377, 34, 11, C_BTN)
            if olit_mode[sel] != 0:
                draw_text(97, 379, "PNT", 0xFFD24A)
            else:
                draw_text(97, 379, "DIR", C_TEXT)''',
'''            rect(92, 377, 34, 11, C_BTN)
            if olit_mode[sel] == 2:
                draw_text(97, 379, "SPT", 0x70E8A0)
            elif olit_mode[sel] == 1:
                draw_text(97, 379, "PNT", 0xFFD24A)
            else:
                draw_text(97, 379, "DIR", C_TEXT)''', "SELECTED panel SPT/PNT/DIR label")

# 9. Extend cycle_tex() to 6 textures (None, Checker, Brick, Noise, Wood, Marble)
rep('''def cycle_tex():
    if ensure_sel() == 0:
        return
    nt = (u64(otex[sel]) + 1) % 4
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "set_tex name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " m=")
    n = put_dec(p, n, nt)
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        if nt == 0:
            set_status("Texture: None", 0)
        elif nt == 1:
            set_status("Texture: Checker", 0)
        elif nt == 2:
            set_status("Texture: Brick", 0)
        else:
            set_status("Texture: Noise", 0)''',
'''def cycle_tex():
    if ensure_sel() == 0:
        return
    nt = (u64(otex[sel]) + 1) % 6
    p = u64(addr(linebuf[0]))
    n = put_str(p, 0, "set_tex name=")
    n = put_str(p, n, name_ptr(sel))
    n = put_str(p, n, " m=")
    n = put_dec(p, n, nt)
    mem_set8(p + n, 10)
    n += 1
    if append_line(p, n) != 0:
        if nt == 0:
            set_status("Texture: None", 0)
        elif nt == 1:
            set_status("Texture: Checker", 0)
        elif nt == 2:
            set_status("Texture: Brick", 0)
        elif nt == 3:
            set_status("Texture: Noise", 0)
        elif nt == 4:
            set_status("Texture: Wood", 0)
        else:
            set_status("Texture: Marble", 0)''', "cycle_tex 6 modes (Wood + Marble)")

# 10. Outliner clickable visibility eye icons ([V]/[H])
rep('''            if ohid[o] != 0:
                draw_text(nx_o, y, name_ptr(o), C_DIM)
                draw_text(PANEL - 30, y, "[H]", C_DIM)
            else:
                draw_text(nx_o, y, name_ptr(o), col2)''',
'''            if ohid[o] != 0:
                draw_text(nx_o, y, name_ptr(o), C_DIM)
                draw_text(PANEL - 30, y, "[H]", 0xE07070)
            else:
                draw_text(nx_o, y, name_ptr(o), col2)
                draw_text(PANEL - 30, y, "[V]", C_DIM)''', "Outliner [V]/[H] icons")

rep('''                if fst_c + row_c < nl_c:
                    sel = live_c[fst_c + row_c]
                    clear_osel()
                    show()
                    log_state("outliner")''',
'''                if fst_c + row_c < nl_c:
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
                        log_state("outliner")''', "Outliner click [V]/[H] toggle")

kiln_p.write_text(src)
print("Successfully wrote Stage 17 kiln.cud! Total bytes:", len(src))
