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

# 1. tri_gouraud_rgb: swap (tu1, tv1) <-> (tu2, tv2) when area < 0.0
rep(
    "    cu: f64 = plu[i2]\n    cv: f64 = plv[i2]\n    cd: f64 = pld[i2]\n"
    "    area: f64 = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)\n"
    "    if kabs(area) < 0.5:\n        return\n"
    "    if area < 0.0:\n"
    "        t: f64 = bx\n        bx = cx\n        cx = t\n"
    "        t = by\n        by = cy\n        cy = t\n"
    "        t = bz\n        bz = cz\n        cz = t\n"
    "        t = r1v\n        r1v = r2v\n        r2v = t\n"
    "        t = g1v\n        g1v = g2v\n        g2v = t\n"
    "        t = b1v\n        b1v = b2v\n        b2v = t\n"
    "        t = bu\n        bu = cu\n        cu = t\n"
    "        t = bv\n        bv = cv\n        cv = t\n"
    "        t = bd\n        bd = cd\n        cd = t\n"
    "        area = 0.0 - area\n",
    "    cu: f64 = plu[i2]\n    cv: f64 = plv[i2]\n    cd: f64 = pld[i2]\n"
    "    tu0: f64 = tri_u0\n    tv0: f64 = tri_v0\n"
    "    tu1: f64 = tri_u1\n    tv1: f64 = tri_v1\n"
    "    tu2: f64 = tri_u2\n    tv2: f64 = tri_v2\n"
    "    area: f64 = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)\n"
    "    if kabs(area) < 0.5:\n        return\n"
    "    if area < 0.0:\n"
    "        t: f64 = bx\n        bx = cx\n        cx = t\n"
    "        t = by\n        by = cy\n        cy = t\n"
    "        t = bz\n        bz = cz\n        cz = t\n"
    "        t = r1v\n        r1v = r2v\n        r2v = t\n"
    "        t = g1v\n        g1v = g2v\n        g2v = t\n"
    "        t = b1v\n        b1v = b2v\n        b2v = t\n"
    "        t = bu\n        bu = cu\n        cu = t\n"
    "        t = bv\n        bv = cv\n        cv = t\n"
    "        t = bd\n        bd = cd\n        cd = t\n"
    "        t = tu1\n        tu1 = tu2\n        tu2 = t\n"
    "        t = tv1\n        tv1 = tv2\n        tv2 = t\n"
    "        area = 0.0 - area\n",
    "tri_gouraud_rgb UV swap"
)

# 2. tri_gouraud_rgb: perspective-correct 1/z UVs + shadow acne bias (+720)
g_tex_old = '''    if tri_tex != 0:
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
            y += 1'''

g_tex_new = '''    if tri_tex != 0:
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
        dizy: f64 = fy0 * iz0 + fy1 * iz1 + fy2 * iz2
        uzr: f64 = (e0f * uz0 + e1f * uz1 + e2f * uz2) * ia
        duzx: f64 = fx0 * uz0 + fx1 * uz1 + fx2 * uz2
        duzy: f64 = fy0 * uz0 + fy1 * uz1 + fy2 * uz2
        vzr: f64 = (e0f * vz0 + e1f * vz1 + e2f * vz2) * ia
        dvzx: f64 = fx0 * vz0 + fx1 * vz1 + fx2 * vz2
        dvzy: f64 = fy0 * vz0 + fy1 * vz1 + fy2 * vz2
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
            iz = izr
            uz = uzr
            vz_ = vzr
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
                        invw: f64 = 65536.0 / iz
                        tu: i64 = i64(uz * invw)
                        tv: i64 = i64(vz_ * invw)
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
                iz = iz + dizx
                uz = uz + duzx
                vz_ = vz_ + dvzx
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
            izr = izr + dizy
            uzr = uzr + duzy
            vzr = vzr + dvzy
            sur += sduy
            svr += sdvy
            sdr += sddy
            y += 1'''

rep(g_tex_old, g_tex_new, "tri_gouraud_rgb persp UVs + shadow bias")

# 3. tri_smap: swap (tu1, tv1) <-> (tu2, tv2) when area < 0.0
rep(
    "    cu: f64 = plu[i2]\n    cv: f64 = plv[i2]\n    cd: f64 = pld[i2]\n"
    "    area: f64 = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)\n"
    "    if kabs(area) < 0.5:\n        return\n"
    "    if area < 0.0:\n"
    "        t: f64 = bx\n        bx = cx\n        cx = t\n"
    "        t = by\n        by = cy\n        cy = t\n"
    "        t = bz\n        bz = cz\n        cz = t\n"
    "        t = bu\n        bu = cu\n        cu = t\n"
    "        t = bv\n        bv = cv\n        cv = t\n"
    "        t = bd\n        bd = cd\n        cd = t\n"
    "        area = 0.0 - area\n",
    "    cu: f64 = plu[i2]\n    cv: f64 = plv[i2]\n    cd: f64 = pld[i2]\n"
    "    tu0: f64 = tri_u0\n    tv0: f64 = tri_v0\n"
    "    tu1: f64 = tri_u1\n    tv1: f64 = tri_v1\n"
    "    tu2: f64 = tri_u2\n    tv2: f64 = tri_v2\n"
    "    area: f64 = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)\n"
    "    if kabs(area) < 0.5:\n        return\n"
    "    if area < 0.0:\n"
    "        t: f64 = bx\n        bx = cx\n        cx = t\n"
    "        t = by\n        by = cy\n        cy = t\n"
    "        t = bz\n        bz = cz\n        cz = t\n"
    "        t = bu\n        bu = cu\n        cu = t\n"
    "        t = bv\n        bv = cv\n        cv = t\n"
    "        t = bd\n        bd = cd\n        cd = t\n"
    "        t = tu1\n        tu1 = tu2\n        tu2 = t\n"
    "        t = tv1\n        tv1 = tv2\n        tv2 = t\n"
    "        area = 0.0 - area\n",
    "tri_smap UV swap"
)

# 4. tri_smap: perspective-correct 1/z UVs
s_tex_old = '''        tu0 = tri_u0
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

s_tex_new = '''        iz0: f64 = 1.0 / az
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
        dizy: f64 = fy0 * iz0 + fy1 * iz1 + fy2 * iz2
        uzr: f64 = (e0f * uz0 + e1f * uz1 + e2f * uz2) * ia
        duzx: f64 = fx0 * uz0 + fx1 * uz1 + fx2 * uz2
        duzy: f64 = fy0 * uz0 + fy1 * uz1 + fy2 * uz2
        vzr: f64 = (e0f * vz0 + e1f * vz1 + e2f * vz2) * ia
        dvzx: f64 = fx0 * vz0 + fx1 * vz1 + fx2 * vz2
        dvzy: f64 = fy0 * vz0 + fy1 * vz1 + fy2 * vz2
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
            iz = izr
            uz = uzr
            vz_ = vzr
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
                        invw: f64 = 65536.0 / iz
                        tu: i64 = i64(uz * invw)
                        tv: i64 = i64(vz_ * invw)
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
                                cmp = i32((ld >> 4) + 520)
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
                iz = iz + dizx
                uz = uz + duzx
                vz_ = vz_ + dvzx
                lu += sdux
                lv += sdvx
                ld += sddx
                x += 1
            r0 += sy0
            r1 += sy1
            r2 += sy2
            zr = zr + dzy
            izr = izr + dizy
            uzr = uzr + duzy
            vzr = vzr + dvzy
            sur += sduy
            svr += sdvy
            sdr += sddy
            y += 1'''

rep(s_tex_old, s_tex_new, "tri_smap persp UVs + shadow bias")

open(path, "w").write(src)
print("Applied perspective-correct UV + winding swap + shadow-acne fix!")
