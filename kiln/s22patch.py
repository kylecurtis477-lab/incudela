#!/usr/bin/env python3
"""Stage 22 patcher"""
import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
import os

# 1. Patch appwin.cudi
appwin_path = (_KILN_REPO + '/examples/kernel/appwin.cudi')
appwin = open(appwin_path).read()
if 'if id == 14:' not in appwin:
    old = '    if id == 13:\n        return "tex0.tga"\n    return "imp7.obj"'
    new = '    if id == 13:\n        return "tex0.tga"\n    if id == 14:\n        return "kiln.glb"\n    return "imp7.obj"'
    assert old in appwin, "appwin.cudi anchor not found"
    appwin = appwin.replace(old, new, 1)
    open(appwin_path, "w").write(appwin)
    print("Patched appwin.cudi (slot 14 = kiln.glb)")

# 2. Patch drive.py
drive_path = (_KILN_HOME + '/run/drive.py')
drive = open(drive_path).read()
old_nv = 'if os.environ.get("NV"):\n    Q += ["-drive", "file=" + os.environ["NV"] + ",format=raw,if=none,id=nv,cache=writethrough", "-device", "nvme,drive=nv,serial=forge-nv0"]'
new_nv = 'nv_img = os.environ.get("NV") or os.environ.get("NVME")\nif nv_img:\n    Q += ["-drive", "file=" + nv_img + ",format=raw,if=none,id=nv,cache=writethrough", "-device", "nvme,drive=nv,serial=forge-nv0"]'
if old_nv in drive:
    drive = drive.replace(old_nv, new_nv, 1)
    open(drive_path, "w").write(drive)
    print("Patched drive.py (NV or NVME)")

# 3. Patch extract_export.py (validate embedded PNG in kiln.glb)
ext_path = (_KILN_HOME + '/run/extract_export.py')
ext = open(ext_path).read()
if "PNG VALID:" not in ext:
    old_ret = '    return {"bytes": len(raw), "meshes": len(meshes), "nodes": len(nodes), "materials": len(mats), "children": children_count}'
    new_ret = '''    png_info = None
    imgs = doc.get("images", [])
    if imgs:
        import zlib
        im0 = imgs[0]
        assert im0.get("mimeType") == "image/png", f"Unexpected mimeType {im0.get('mimeType')}"
        bv = doc["bufferViews"][im0["bufferView"]]
        pbytes = raw[boff0 + 8 + bv["byteOffset"] : boff0 + 8 + bv["byteOffset"] + bv["byteLength"]]
        assert pbytes[:8] == b"\x89PNG\r\n\x1a\n", "Bad PNG magic in GLB"
        pos = 8
        pw = ph = 0
        idat = bytearray()
        while pos < len(pbytes):
            clen, ctype = struct.unpack_from(">I4s", pbytes, pos)
            cdata = pbytes[pos + 8 : pos + 8 + clen]
            ccrc = struct.unpack_from(">I", pbytes, pos + 8 + clen)[0]
            assert (zlib.crc32(ctype + cdata) & 0xffffffff) == ccrc, f"Bad PNG CRC in {ctype}"
            if ctype == b"IHDR":
                pw, ph, bd, ct = struct.unpack_from(">IIBB", cdata, 0)
                assert bd == 8 and ct == 2, f"Unexpected PNG format bd={bd} ct={ct}"
            elif ctype == b"IDAT":
                idat.extend(cdata)
            pos += 12 + clen
        raw_px = zlib.decompress(bytes(idat))
        assert len(raw_px) == ph * (1 + pw * 3), f"Bad decompressed PNG size {len(raw_px)} vs {ph * (1 + pw * 3)}"
        png_info = (pw, ph, len(pbytes))
    return {"bytes": len(raw), "meshes": len(meshes), "nodes": len(nodes), "materials": len(mats), "children": children_count, "png": png_info}'''
    assert old_ret in ext, "extract_export.py return anchor not found"
    ext = ext.replace(old_ret, new_ret, 1)
    old_pr = '        print(f"GLB VALID: {gi[\'bytes\']} bytes, {gi[\'meshes\']} meshes, {gi[\'nodes\']} nodes ({gi[\'children\']} parented), {gi[\'materials\']} PBR materials")'
    new_pr = '''        print(f"GLB VALID: {gi['bytes']} bytes, {gi['meshes']} meshes, {gi['nodes']} nodes ({gi['children']} parented), {gi['materials']} PBR materials")
        if gi.get("png"):
            pw, ph, pnb = gi["png"]
            print(f"PNG VALID: {pw}x{ph} RGB ({pnb} bytes embedded in kiln.glb)")'''
    assert old_pr in ext, "extract_export.py print anchor not found"
    ext = ext.replace(old_pr, new_pr, 1)
    open(ext_path, "w").write(ext)
    print("Patched extract_export.py (embedded PNG validation)")

# 4. Patch kiln.cud
kiln_path = (_KILN_REPO + '/examples/user/kiln.cud')
src = open(kiln_path).read()

# 4a. Journal kind=62 import_glb
if 'tok_is("import_glb")' not in src:
    old = '            elif tok_is("set_vis") != 0:\n                kind = 61'
    new = '            elif tok_is("set_vis") != 0:\n                kind = 61\n            elif tok_is("import_glb") != 0:\n                kind = 62'
    assert old in src, "journal kind=61 anchor not found"
    src = src.replace(old, new, 1)

    old2 = '            if kind == 1 or kind == 8 or kind == 9 or kind == 25 or kind == 28 or kind == 29 or kind == 33 or kind == 46 or kind == 47:'
    new2 = '            if kind == 1 or kind == 8 or kind == 9 or kind == 25 or kind == 28 or kind == 29 or kind == 33 or kind == 46 or kind == 47 or kind == 62:'
    assert old2 in src, "is_add anchor not found"
    src = src.replace(old2, new2, 1)

    old3 = '                if is_add != 0 or (kind >= 2 and kind <= 4) or kind == 7 or (kind >= 10 and kind <= 32) or (kind >= 37 and kind <= 61):'
    new3 = '                if is_add != 0 or (kind >= 2 and kind <= 4) or kind == 7 or (kind >= 10 and kind <= 32) or (kind >= 37 and kind <= 62):'
    assert old3 in src, "kind<=61 anchor not found"
    src = src.replace(old3, new3, 1)

# 4b. Upgrade do_subsurf to O(V+E+F) + O(1) hash table + 32k edges / 65k faces + lv cap 3
if "cc_ht: u16[65536]" not in src:
    old_cc = '''# Catmull-Clark smooth subdivision surface (1 pass)
cc_fx: f64[65536]
cc_fy: f64[65536]
cc_fz: f64[65536]
cc_ea: u16[8192]
cc_eb: u16[8192]
cc_ef0: u16[8192]
cc_ef1: u16[8192]
cc_ex: f64[8192]
cc_ey: f64[8192]
cc_ez: f64[8192]
cc_ne: u64
cc_vx: f64[65536]
cc_vy: f64[65536]
cc_vz: f64[65536]
cc_oldf: u16[16384]
cc_oldfn: u8[65536]

def cc_find_or_add_edge(a: u64, b: u64, f: u64) -> u64:
    u = a
    v = b
    if u > v:
        t = u
        u = v
        v = t
    i: u64 = 0
    while i < cc_ne:
        if u64(cc_ea[i]) == u and u64(cc_eb[i]) == v:
            if cc_ef1[i] == 9999:
                cc_ef1[i] = u16(f)
            return i
        i += 1
    if cc_ne >= 8192:
        return 9999
    idx = cc_ne
    cc_ea[idx] = u16(u)
    cc_eb[idx] = u16(v)
    cc_ef0[idx] = u16(f)
    cc_ef1[idx] = 9999
    cc_ne += 1
    return idx

def cc_find_edge(a: u64, b: u64) -> u64:
    u = a
    v = b
    if u > v:
        t = u
        u = v
        v = t
    i: u64 = 0
    while i < cc_ne:
        if u64(cc_ea[i]) == u and u64(cc_eb[i]) == v:
            return i
        i += 1
    return 9999

def do_subsurf(o: u64):
    nv = onv[o]
    nf = onf[o]
    if nv < 3 or nf == 0:
        return
    # count new faces and build edge table
    new_nf: u64 = 0
    cc_ne = 0
    f: u64 = 0
    while f < nf:
        fn = gfn(o, f)
        new_nf += fn
        sx: f64 = 0.0
        sy: f64 = 0.0
        sz: f64 = 0.0
        k: u64 = 0
        while k < fn:
            vi = gfv(o, f, k)
            cc_oldf[f * 4 + k] = u16(vi)
            sx = sx + gx(o, vi)
            sy = sy + gy(o, vi)
            sz = sz + gz(o, vi)
            vn = gfv(o, f, (k + 1) % fn)
            if cc_find_or_add_edge(vi, vn, f) == 9999:
                return
            k += 1
        cc_oldfn[f] = u8(fn)
        inv = 1.0 / f64(fn)
        cc_fx[f] = sx * inv
        cc_fy[f] = sy * inv
        cc_fz[f] = sz * inv
        f += 1
    new_nv = nv + cc_ne + nf
    if new_nv > MAXV or new_nf > MAXF:
        return
    # edge points
    ei: u64 = 0
    while ei < cc_ne:
        ea = u64(cc_ea[ei])
        eb = u64(cc_eb[ei])
        if cc_ef1[ei] != 9999:
            f0 = u64(cc_ef0[ei])
            f1 = u64(cc_ef1[ei])
            cc_ex[ei] = (gx(o, ea) + gx(o, eb) + cc_fx[f0] + cc_fx[f1]) * 0.25
            cc_ey[ei] = (gy(o, ea) + gy(o, eb) + cc_fy[f0] + cc_fy[f1]) * 0.25
            cc_ez[ei] = (gz(o, ea) + gz(o, eb) + cc_fz[f0] + cc_fz[f1]) * 0.25
        else:
            cc_ex[ei] = (gx(o, ea) + gx(o, eb)) * 0.5
            cc_ey[ei] = (gy(o, ea) + gy(o, eb)) * 0.5
            cc_ez[ei] = (gz(o, ea) + gz(o, eb)) * 0.5
        ei += 1
    # updated original vertices
    v: u64 = 0
    while v < nv:
        qx: f64 = 0.0
        qy: f64 = 0.0
        qz: f64 = 0.0
        qf: u64 = 0
        f = 0
        while f < nf:
            fn = u64(cc_oldfn[f])
            k = 0
            while k < fn:
                if u64(cc_oldf[f * 4 + k]) == v:
                    qx = qx + cc_fx[f]
                    qy = qy + cc_fy[f]
                    qz = qz + cc_fz[f]
                    qf += 1
                    break
                k += 1
            f += 1
        rx: f64 = 0.0
        ry: f64 = 0.0
        rz: f64 = 0.0
        re: u64 = 0
        bx: f64 = 0.0
        by: f64 = 0.0
        bz: f64 = 0.0
        rb: u64 = 0
        ei = 0
        while ei < cc_ne:
            ea = u64(cc_ea[ei])
            eb = u64(cc_eb[ei])
            if ea == v or eb == v:
                mx = (gx(o, ea) + gx(o, eb)) * 0.5
                my = (gy(o, ea) + gy(o, eb)) * 0.5
                mz = (gz(o, ea) + gz(o, eb)) * 0.5
                rx = rx + mx
                ry = ry + my
                rz = rz + mz
                re += 1
                if cc_ef1[ei] == 9999:
                    bx = bx + mx
                    by = by + my
                    bz = bz + mz
                    rb += 1
            ei += 1
        if rb >= 2:
            invb = 1.0 / f64(rb)
            cc_vx[v] = (bx * invb) * 0.5 + gx(o, v) * 0.5
            cc_vy[v] = (by * invb) * 0.5 + gy(o, v) * 0.5
            cc_vz[v] = (bz * invb) * 0.5 + gz(o, v) * 0.5
        elif qf >= 3 and re == qf:
            fn_f = f64(qf)
            cc_vx[v] = (qx / fn_f + 2.0 * (rx / fn_f) + (fn_f - 3.0) * gx(o, v)) / fn_f
            cc_vy[v] = (qy / fn_f + 2.0 * (ry / fn_f) + (fn_f - 3.0) * gy(o, v)) / fn_f
            cc_vz[v] = (qz / fn_f + 2.0 * (rz / fn_f) + (fn_f - 3.0) * gz(o, v)) / fn_f
        else:
            cc_vx[v] = gx(o, v)
            cc_vy[v] = gy(o, v)
            cc_vz[v] = gz(o, v)
        v += 1'''

    new_cc = '''# Catmull-Clark smooth subdivision surface (1 pass, O(V+E+F) with hash table, up to 65k verts/faces)
cc_fx: f64[65536]
cc_fy: f64[65536]
cc_fz: f64[65536]
cc_ea: u16[32768]
cc_eb: u16[32768]
cc_ef0: u16[32768]
cc_ef1: u16[32768]
cc_ex: f64[32768]
cc_ey: f64[32768]
cc_ez: f64[32768]
cc_ne: u64
cc_vx: f64[65536]
cc_vy: f64[65536]
cc_vz: f64[65536]
cc_oldf: u16[65536]
cc_oldfn: u8[65536]
cc_ht: u16[65536]
cc_rx: f64[16384]
cc_ry: f64[16384]
cc_rz: f64[16384]
cc_bx: f64[16384]
cc_by: f64[16384]
cc_bz: f64[16384]
cc_qf: u16[16384]
cc_re: u16[16384]
cc_rb: u16[16384]

def cc_find_or_add_edge(a: u64, b: u64, f: u64) -> u64:
    u = a
    v = b
    if u > v:
        t = u
        u = v
        v = t
    h: u64 = ((u * 73856093) ^ (v * 19349663)) & 65535
    probes: u64 = 0
    while probes < 65536:
        cur = u64(cc_ht[h])
        if cur == 65535:
            if cc_ne >= 32768:
                return 65535
            idx = cc_ne
            cc_ea[idx] = u16(u)
            cc_eb[idx] = u16(v)
            cc_ef0[idx] = u16(f)
            cc_ef1[idx] = 65535
            cc_ht[h] = u16(idx)
            cc_ne += 1
            return idx
        if u64(cc_ea[cur]) == u and u64(cc_eb[cur]) == v:
            if cc_ef1[cur] == 65535:
                cc_ef1[cur] = u16(f)
            return cur
        h = (h + 1) & 65535
        probes += 1
    return 65535

def cc_find_edge(a: u64, b: u64) -> u64:
    u = a
    v = b
    if u > v:
        t = u
        u = v
        v = t
    h: u64 = ((u * 73856093) ^ (v * 19349663)) & 65535
    probes: u64 = 0
    while probes < 65536:
        cur = u64(cc_ht[h])
        if cur == 65535:
            return 65535
        if u64(cc_ea[cur]) == u and u64(cc_eb[cur]) == v:
            return cur
        h = (h + 1) & 65535
        probes += 1
    return 65535

def do_subsurf(o: u64):
    nv = onv[o]
    nf = onf[o]
    if nv < 3 or nf == 0 or nv > 16384 or nf > 16384:
        return
    hi: u64 = 0
    while hi < 65536:
        cc_ht[hi] = 65535
        hi += 1
    new_nf: u64 = 0
    cc_ne = 0
    f: u64 = 0
    while f < nf:
        fn = gfn(o, f)
        new_nf += fn
        sx: f64 = 0.0
        sy: f64 = 0.0
        sz: f64 = 0.0
        k: u64 = 0
        while k < fn:
            vi = gfv(o, f, k)
            cc_oldf[f * 4 + k] = u16(vi)
            sx = sx + gx(o, vi)
            sy = sy + gy(o, vi)
            sz = sz + gz(o, vi)
            vn = gfv(o, f, (k + 1) % fn)
            if cc_find_or_add_edge(vi, vn, f) == 65535:
                return
            k += 1
        cc_oldfn[f] = u8(fn)
        inv = 1.0 / f64(fn)
        cc_fx[f] = sx * inv
        cc_fy[f] = sy * inv
        cc_fz[f] = sz * inv
        f += 1
    new_nv = nv + cc_ne + nf
    if new_nv > MAXV or new_nf > MAXF:
        return
    ei: u64 = 0
    while ei < cc_ne:
        ea = u64(cc_ea[ei])
        eb = u64(cc_eb[ei])
        if cc_ef1[ei] != 65535:
            f0 = u64(cc_ef0[ei])
            f1 = u64(cc_ef1[ei])
            cc_ex[ei] = (gx(o, ea) + gx(o, eb) + cc_fx[f0] + cc_fx[f1]) * 0.25
            cc_ey[ei] = (gy(o, ea) + gy(o, eb) + cc_fy[f0] + cc_fy[f1]) * 0.25
            cc_ez[ei] = (gz(o, ea) + gz(o, eb) + cc_fz[f0] + cc_fz[f1]) * 0.25
        else:
            cc_ex[ei] = (gx(o, ea) + gx(o, eb)) * 0.5
            cc_ey[ei] = (gy(o, ea) + gy(o, eb)) * 0.5
            cc_ez[ei] = (gz(o, ea) + gz(o, eb)) * 0.5
        ei += 1
    v: u64 = 0
    while v < nv:
        cc_vx[v] = 0.0
        cc_vy[v] = 0.0
        cc_vz[v] = 0.0
        cc_rx[v] = 0.0
        cc_ry[v] = 0.0
        cc_rz[v] = 0.0
        cc_bx[v] = 0.0
        cc_by[v] = 0.0
        cc_bz[v] = 0.0
        cc_qf[v] = 0
        cc_re[v] = 0
        cc_rb[v] = 0
        v += 1
    f = 0
    while f < nf:
        fn = u64(cc_oldfn[f])
        fx0 = cc_fx[f]
        fy0 = cc_fy[f]
        fz0 = cc_fz[f]
        k = 0
        while k < fn:
            vi = u64(cc_oldf[f * 4 + k])
            cc_vx[vi] = cc_vx[vi] + fx0
            cc_vy[vi] = cc_vy[vi] + fy0
            cc_vz[vi] = cc_vz[vi] + fz0
            cc_qf[vi] = cc_qf[vi] + 1
            k += 1
        f += 1
    ei = 0
    while ei < cc_ne:
        ea = u64(cc_ea[ei])
        eb = u64(cc_eb[ei])
        mx = (gx(o, ea) + gx(o, eb)) * 0.5
        my = (gy(o, ea) + gy(o, eb)) * 0.5
        mz = (gz(o, ea) + gz(o, eb)) * 0.5
        cc_rx[ea] = cc_rx[ea] + mx
        cc_ry[ea] = cc_ry[ea] + my
        cc_rz[ea] = cc_rz[ea] + mz
        cc_re[ea] = cc_re[ea] + 1
        cc_rx[eb] = cc_rx[eb] + mx
        cc_ry[eb] = cc_ry[eb] + my
        cc_rz[eb] = cc_rz[eb] + mz
        cc_re[eb] = cc_re[eb] + 1
        if cc_ef1[ei] == 65535:
            cc_bx[ea] = cc_bx[ea] + mx
            cc_by[ea] = cc_by[ea] + my
            cc_bz[ea] = cc_bz[ea] + mz
            cc_rb[ea] = cc_rb[ea] + 1
            cc_bx[eb] = cc_bx[eb] + mx
            cc_by[eb] = cc_by[eb] + my
            cc_bz[eb] = cc_bz[eb] + mz
            cc_rb[eb] = cc_rb[eb] + 1
        ei += 1
    v = 0
    while v < nv:
        rb = u64(cc_rb[v])
        qf = u64(cc_qf[v])
        re = u64(cc_re[v])
        if rb >= 2:
            invb = 1.0 / f64(rb)
            cc_vx[v] = (cc_bx[v] * invb) * 0.5 + gx(o, v) * 0.5
            cc_vy[v] = (cc_by[v] * invb) * 0.5 + gy(o, v) * 0.5
            cc_vz[v] = (cc_bz[v] * invb) * 0.5 + gz(o, v) * 0.5
        elif qf >= 3 and re == qf:
            fn_f = f64(qf)
            cc_vx[v] = (cc_vx[v] / fn_f + 2.0 * (cc_rx[v] / fn_f) + (fn_f - 3.0) * gx(o, v)) / fn_f
            cc_vy[v] = (cc_vy[v] / fn_f + 2.0 * (cc_ry[v] / fn_f) + (fn_f - 3.0) * gy(o, v)) / fn_f
            cc_vz[v] = (cc_vz[v] / fn_f + 2.0 * (cc_rz[v] / fn_f) + (fn_f - 3.0) * gz(o, v)) / fn_f
        else:
            cc_vx[v] = gx(o, v)
            cc_vy[v] = gy(o, v)
            cc_vz[v] = gz(o, v)
        v += 1'''
    assert old_cc in src, "do_subsurf anchor not found"
    src = src.replace(old_cc, new_cc, 1)

    old_lv = '    elif mt == 2:\n        lv = u64(p1)\n        if lv < 1:\n            lv = 1\n        if lv > 2:\n            lv = 2'
    new_lv = '    elif mt == 2:\n        lv = u64(p1)\n        if lv < 1:\n            lv = 1\n        if lv > 3:\n            lv = 3'
    assert old_lv in src, "subsurf lv cap anchor not found"
    src = src.replace(old_lv, new_lv, 1)

# 4c. Replay k == 62 (import_glb)
if "elif k == 62:" not in src:
    old_k33 = '''            elif k == 33:
                if load_obj_into(o, u64(op_a[i]), u64(op_d[i])) != 0:
                    if op_x[i] != 0.0 or op_y[i] != 0.0 or op_z[i] != 0.0:
                        v0 = 0
                        while v0 < onv[o]:
                            setv(o, v0, gx(o, v0) + op_x[i], gy(o, v0) + op_y[i], gz(o, v0) + op_z[i])
                            v0 += 1
                    obj_on[o] = 1
                    nobj += 1
                live_ops += 1'''
    new_k33 = old_k33 + '''
            elif k == 62:
                if load_glb_into(o, u64(op_a[i]), u64(op_d[i])) != 0:
                    obj_on[o] = 1
                    nobj += 1
                live_ops += 1'''
    assert old_k33 in src, "k==33 replay anchor not found"
    src = src.replace(old_k33, new_k33, 1)

# 4d. Optimize clear_ss_band (8px u64 z-clear) and downsample_band (4px 64-bit flat-span fast-path)
old_clr = '''    fp64: ptr[u64] = ptr[u64](ss)
    zp: ptr[f64] = ptr[f64](zb)
    sw: u64 = SW
    y_end: u64 = SH - STATUS_H - TIMELINE_H
    vh: f64 = f64(y_end - TOPBAR)
    y: u64 = y0
    while y < y1:
        t: f64 = f64(y - TOPBAR) / vh
        r: u64 = u64(30.0 + 22.0 * t)
        g: u64 = u64(34.0 + 24.0 * t)
        b: u64 = u64(46.0 + 26.0 * t)
        if f12_mode != 0:
            r = u64(24.0 + 36.0 * t)
            g = u64(30.0 + 42.0 * t)
            b = u64(44.0 + 54.0 * t)
        col = u32((r << 16) | (g << 8) | b)
        col64: u64 = u64(col) | (u64(col) << 32)
        row = y * sw
        row2 = row >> 1
        x: u64 = PANEL
        x2: u64 = PANEL >> 1
        while x + 4 <= sw:
            fp64[row2 + x2] = col64
            fp64[row2 + x2 + 1] = col64
            zp[row + x] = 0.0
            zp[row + x + 1] = 0.0
            zp[row + x + 2] = 0.0
            zp[row + x + 3] = 0.0
            x += 4
            x2 += 2
        while x < sw:
            fp64[row2 + x2] = col64
            zp[row + x] = 0.0
            zp[row + x + 1] = 0.0
            x += 2
            x2 += 1
        y += 1'''
new_clr = '''    fp64: ptr[u64] = ptr[u64](ss)
    zp64: ptr[u64] = ptr[u64](zb)
    sw: u64 = SW
    y_end: u64 = SH - STATUS_H - TIMELINE_H
    vh: f64 = f64(y_end - TOPBAR)
    y: u64 = y0
    while y < y1:
        t: f64 = f64(y - TOPBAR) / vh
        r: u64 = u64(30.0 + 22.0 * t)
        g: u64 = u64(34.0 + 24.0 * t)
        b: u64 = u64(46.0 + 26.0 * t)
        if f12_mode != 0:
            r = u64(24.0 + 36.0 * t)
            g = u64(30.0 + 42.0 * t)
            b = u64(44.0 + 54.0 * t)
        col = u32((r << 16) | (g << 8) | b)
        col64: u64 = u64(col) | (u64(col) << 32)
        row = y * sw
        row2 = row >> 1
        x: u64 = PANEL
        x2: u64 = PANEL >> 1
        while x + 8 <= sw:
            fp64[row2 + x2] = col64
            fp64[row2 + x2 + 1] = col64
            fp64[row2 + x2 + 2] = col64
            fp64[row2 + x2 + 3] = col64
            zp64[row + x] = 0
            zp64[row + x + 1] = 0
            zp64[row + x + 2] = 0
            zp64[row + x + 3] = 0
            zp64[row + x + 4] = 0
            zp64[row + x + 5] = 0
            zp64[row + x + 6] = 0
            zp64[row + x + 7] = 0
            x += 8
            x2 += 4
        while x < sw:
            fp64[row2 + x2] = col64
            zp64[row + x] = 0
            zp64[row + x + 1] = 0
            x += 2
            x2 += 1
        y += 1'''
if old_clr in src:
    src = src.replace(old_clr, new_clr, 1)

old_ds = '''            fp[row + PANEL] = sp2[row + PANEL]
            fp[row + kw - 1] = sp2[row + kw - 1]
            idx = row + PANEL + 1
            end_idx = row + kw - 1
            l = u64(sp2[idx - 1])
            c = u64(sp2[idx])
            while idx < end_idx:
                r = u64(sp2[idx + 1])
                if c == l and c == r:
                    u = u64(sp2[idx - kw])
                    d = u64(sp2[idx + kw])
                    if (((c ^ u) | (c ^ d)) & 0xE0E0E0) == 0:
                        fp[idx] = u32(c)
                        if idx + 2 < end_idx and u64(sp2[idx + 2]) == c and (((c ^ u64(sp2[idx + 1 - kw])) | (c ^ u64(sp2[idx + 1 + kw]))) & 0xE0E0E0) == 0:
                            fp[idx + 1] = u32(c)
                            idx += 1
                    else:
                        rr = (((c >> 16) & 255) * 6 + ((u >> 16) & 255) + ((d >> 16) & 255)) >> 3
                        gg = (((c >> 8) & 255) * 6 + ((u >> 8) & 255) + ((d >> 8) & 255)) >> 3
                        bb = ((c & 255) * 6 + (u & 255) + (d & 255)) >> 3
                        fp[idx] = u32((rr << 16) | (gg << 8) | bb)'''
new_ds = '''            fp[row + PANEL] = sp2[row + PANEL]
            fp[row + kw - 1] = sp2[row + kw - 1]
            idx = row + PANEL + 1
            end_idx = row + kw - 1
            kw2: u64 = kw >> 1
            l = u64(sp2[idx - 1])
            c = u64(sp2[idx])
            while idx < end_idx:
                r = u64(sp2[idx + 1])
                if c == l and c == r:
                    u = u64(sp2[idx - kw])
                    d = u64(sp2[idx + kw])
                    if (((c ^ u) | (c ^ d)) & 0xE0E0E0) == 0:
                        fp[idx] = u32(c)
                        if (idx & 1) != 0 and idx + 5 < end_idx:
                            c64: u64 = c | (c << 32)
                            u64_ = u | (u << 32)
                            d64_ = d | (d << 32)
                            i2: u64 = (idx + 1) >> 1
                            if sp64[i2] == c64 and sp64[i2 + 1] == c64 and u64(sp2[idx + 5]) == c and sp64[i2 - kw2] == u64_ and sp64[i2 + 1 - kw2] == u64_ and sp64[i2 + kw2] == d64_ and sp64[i2 + 1 + kw2] == d64_:
                                fp64[i2] = c64
                                fp64[i2 + 1] = c64
                                idx += 4
                                r = c
                        elif idx + 2 < end_idx and u64(sp2[idx + 2]) == c and (((c ^ u64(sp2[idx + 1 - kw])) | (c ^ u64(sp2[idx + 1 + kw]))) & 0xE0E0E0) == 0:
                            fp[idx + 1] = u32(c)
                            idx += 1
                    else:
                        rr = (((c >> 16) & 255) * 6 + ((u >> 16) & 255) + ((d >> 16) & 255)) >> 3
                        gg = (((c >> 8) & 255) * 6 + ((u >> 8) & 255) + ((d >> 8) & 255)) >> 3
                        bb = ((c & 255) * 6 + (u & 255) + (d & 255)) >> 3
                        fp[idx] = u32((rr << 16) | (gg << 8) | bb)'''
assert old_ds in src, "downsample_band anchor not found"
src = src.replace(old_ds, new_ds, 1)

# 4e. Update cycle_tex status text for nt == 6
old_ct = '        else:\n            set_status("Texture: Marble", 0)'
new_ct = '        elif nt == 5:\n            set_status("Texture: Marble", 0)\n        else:\n            set_status("Texture: Image", 0)'
if old_ct in src:
    src = src.replace(old_ct, new_ct, 1)

# 4f. Fix do_load_img_tex (alloc glb_bin, cycle PPM <-> TGA, emit set_tex name=... m=6)
old_lt = '''@unsafe
def do_load_img_tex():
    r = syscall4(439, win, glb_bin, 262144, 12)
    ok: u64 = 0
    if r > 0 and r < 0x8000000000000000:
        ok = parse_ppm_tex(glb_bin, r)
    if ok == 0:
        r = syscall4(439, win, glb_bin, 262144, 13)
        if r > 0 and r < 0x8000000000000000:
            ok = parse_tga_tex(glb_bin, r)
    if ok == 0:
        set_status("No valid tex0.ppm or tex0.tga found (<=256x256)", 1)
        return
    if sel != 999:
        p = u64(addr(linebuf[0]))
        n = put_str(p, 0, "tex ")
        n = put_str(p, n, name_ptr(sel))
        n = put_str(p, n, " 6\\n")
        if append_line(p, n) != 0:
            replay(head)
    out("kiln: loaded image texture ")
    out_u64(img_tw)
    out("x")
    out_u64(img_th)
    out("\\n")
    flush()
    set_status("Loaded image texture (PPM/TGA)", 0)'''

new_lt = '''img_src_kind: u64

@unsafe
def do_load_img_tex():
    if glb_bin == 0:
        glb_bin = mem_alloc(524288)
    if glb_bin == 0:
        set_status("Image texture OOM", 1)
        return
    ok: u64 = 0
    got_tga: u64 = 0
    if img_src_kind == 1:
        r = syscall4(439, win, glb_bin, 262144, 13)
        if r > 0 and r < 0x8000000000000000:
            ok = parse_tga_tex(glb_bin, r)
            if ok != 0:
                got_tga = 1
                img_src_kind = 2
    if ok == 0:
        r = syscall4(439, win, glb_bin, 262144, 12)
        if r > 0 and r < 0x8000000000000000:
            ok = parse_ppm_tex(glb_bin, r)
            if ok != 0:
                img_src_kind = 1
    if ok == 0:
        r = syscall4(439, win, glb_bin, 262144, 13)
        if r > 0 and r < 0x8000000000000000:
            ok = parse_tga_tex(glb_bin, r)
            if ok != 0:
                got_tga = 1
                img_src_kind = 2
    if ok == 0:
        set_status("No valid tex0.ppm or tex0.tga found (<=256x256)", 1)
        return
    if sel != 999:
        p = u64(addr(linebuf[0]))
        n = put_str(p, 0, "set_tex name=")
        n = put_str(p, n, name_ptr(sel))
        n = put_str(p, n, " m=6\\n")
        if append_line(p, n) != 0:
            replay(head)
    if got_tga != 0:
        out("kiln: loaded TGA image texture ")
    else:
        out("kiln: loaded PPM image texture ")
    out_u64(img_tw)
    out("x")
    out_u64(img_th)
    out("\\n")
    flush()
    if got_tga != 0:
        set_status("Loaded TGA image texture", 0)
    else:
        set_status("Loaded PPM image texture", 0)'''
assert old_lt in src, "do_load_img_tex anchor not found"
src = src.replace(old_lt, new_lt, 1)

# 4g. Add glTF 2.0 .glb Import (before do_export_glb)
glb_import_code = '''# Stage 22: glTF 2.0 .glb Import (round-trips Kiln exports: meshes, transforms, hierarchy, PBR colors, embedded PNG)
gi_buf: u64
gi_len: u64
gi_cached: u64
gi_json: u64
gi_jlen: u64
gi_bin: u64
gi_blen: u64
gi_nbv: u64
gi_bv_off: u64[256]
gi_bv_len: u64[256]
gi_nacc: u64
gi_acc_bv: u64[256]
gi_acc_cnt: u64[256]
gi_acc_off: u64[256]
gi_acc_ct: u64[256]
gi_nmat: u64
gi_mat_col: u64[64]
gi_mat_typ: u64[64]
gi_mat_tex: u64[64]
gi_nmesh: u64
gi_m_pos: u64[64]
gi_m_uv: u64[64]
gi_m_idx: u64[64]
gi_m_mat: u64[64]
gi_nnode: u64
gi_nd_mesh: u64[64]
gi_nd_par: u64[64]
gi_nd_tx: f64[64]
gi_nd_ty: f64[64]
gi_nd_tz: f64[64]
gi_nd_wx: f64[64]
gi_nd_wy: f64[64]
gi_nd_wz: f64[64]
gi_img_bv: u64
gi_f32_tmp: f64

@unsafe
def f32_bits_to_f64(bits: u32) -> f64:
    b: u64 = u64(bits)
    sign: u64 = (b >> 31) & 1
    exp: u64 = (b >> 23) & 255
    mant: u64 = b & 0x7FFFFF
    if exp == 0:
        return 0.0
    if exp == 255:
        return 0.0
    dexp: u64 = exp + 896
    dbits: u64 = (sign << 63) | (dexp << 52) | (mant << 29)
    ptr[u64](addr(gi_f32_tmp))[0] = dbits
    return gi_f32_tmp

@unsafe
def gi_u32(base: u64, off: u64) -> u32:
    b0 = u64(mem_get8(base + off))
    b1 = u64(mem_get8(base + off + 1))
    b2 = u64(mem_get8(base + off + 2))
    b3 = u64(mem_get8(base + off + 3))
    return u32(b0 | (b1 << 8) | (b2 << 16) | (b3 << 24))

@unsafe
def gi_u16(base: u64, off: u64) -> u64:
    return u64(mem_get8(base + off)) | (u64(mem_get8(base + off + 1)) << 8)

@unsafe
def gi_be32(base: u64, off: u64) -> u64:
    return (u64(mem_get8(base + off)) << 24) | (u64(mem_get8(base + off + 1)) << 16) | (u64(mem_get8(base + off + 2)) << 8) | u64(mem_get8(base + off + 3))

@unsafe
def png_decode_img_tex(base: u64, ln: u64) -> u64:
    if ln < 45:
        return 0
    if mem_get8(base) != 137 or mem_get8(base + 1) != 80 or mem_get8(base + 2) != 78 or mem_get8(base + 3) != 71:
        return 0
    pos: u64 = 8
    pw: u64 = 0
    ph: u64 = 0
    idat_p: u64 = 0
    idat_l: u64 = 0
    while pos + 12 <= ln:
        clen = gi_be32(base, pos)
        t0 = u64(mem_get8(base + pos + 4))
        t1 = u64(mem_get8(base + pos + 5))
        t2 = u64(mem_get8(base + pos + 6))
        t3 = u64(mem_get8(base + pos + 7))
        if pos + 12 + clen > ln:
            break
        if t0 == 73 and t1 == 72 and t2 == 68 and t3 == 82 and clen >= 13:
            pw = gi_be32(base, pos + 8)
            ph = gi_be32(base, pos + 12)
        elif t0 == 73 and t1 == 68 and t2 == 65 and t3 == 84 and clen > 6:
            idat_p = base + pos + 8
            idat_l = clen
        pos += 12 + clen
    if pw == 0 or ph == 0 or pw > 256 or ph > 256 or idat_p == 0:
        return 0
    zpos: u64 = 2
    zend: u64 = idat_l - 4
    row_bytes: u64 = 1 + pw * 3
    y: u64 = 0
    rx: u64 = 0
    b_rem: u64 = 0
    while zpos < zend and y < ph:
        if b_rem == 0:
            if zpos + 5 > zend:
                break
            bf = u64(mem_get8(idat_p + zpos))
            if (bf & 6) != 0:
                return 0
            b_rem = gi_u16(idat_p, zpos + 1)
            zpos += 5
        if zpos + b_rem > zend:
            b_rem = zend - zpos
        while b_rem > 0 and y < ph:
            if rx == 0:
                zpos += 1
                b_rem -= 1
                rx = 1
            elif b_rem >= 3 and rx + 3 <= row_bytes:
                r_ = u64(mem_get8(idat_p + zpos))
                g_ = u64(mem_get8(idat_p + zpos + 1))
                b_ = u64(mem_get8(idat_p + zpos + 2))
                px = (rx - 1) / 3
                img_tex[y * pw + px] = u32((r_ << 16) | (g_ << 8) | b_)
                zpos += 3
                b_rem -= 3
                rx += 3
                if rx >= row_bytes:
                    rx = 0
                    y += 1
            else:
                zpos += 1
                b_rem -= 1
                rx += 1
                if rx >= row_bytes:
                    rx = 0
                    y += 1
    if y != ph:
        return 0
    img_tw = pw
    img_th = ph
    img_loaded = 1
    return 1

@unsafe
def gi_skip_ws(p: u64, i: u64, n: u64) -> u64:
    while i < n:
        c = mem_get8(p + i)
        if c == 32 or c == 9 or c == 10 or c == 13:
            i += 1
        else:
            break
    return i

@unsafe
def gi_match_key(p: u64, i: u64, n: u64, key: ptr[u8]) -> u64:
    i = gi_skip_ws(p, i, n)
    if i >= n or mem_get8(p + i) != 34:
        return 0
    i += 1
    k: u64 = 0
    while key[k] != 0:
        if i >= n or mem_get8(p + i) != key[k]:
            return 0
        i += 1
        k += 1
    if i >= n or mem_get8(p + i) != 34:
        return 0
    i = gi_skip_ws(p, i + 1, n)
    if i >= n or mem_get8(p + i) != 58:
        return 0
    return gi_skip_ws(p, i + 1, n)

@unsafe
def gi_skip_val(p: u64, i: u64, n: u64) -> u64:
    i = gi_skip_ws(p, i, n)
    if i >= n:
        return n
    c = mem_get8(p + i)
    if c == 34:
        i += 1
        while i < n:
            ch = mem_get8(p + i)
            if ch == 92:
                i += 2
            elif ch == 34:
                return i + 1
            else:
                i += 1
        return n
    if c == 123 or c == 91:
        dep: u64 = 1
        i += 1
        in_s: u64 = 0
        while i < n and dep > 0:
            ch = mem_get8(p + i)
            if in_s != 0:
                if ch == 92:
                    i += 1
                elif ch == 34:
                    in_s = 0
            else:
                if ch == 34:
                    in_s = 1
                elif ch == 123 or ch == 91:
                    dep += 1
                elif ch == 125 or ch == 93:
                    dep -= 1
            i += 1
        return i
    while i < n:
        ch = mem_get8(p + i)
        if ch == 44 or ch == 125 or ch == 93 or ch == 32 or ch == 10 or ch == 13 or ch == 9:
            break
        i += 1
    return i

gi_num_val: f64
gi_int_val: u64

@unsafe
def gi_parse_num(p: u64, i: u64, n: u64) -> u64:
    i = gi_skip_ws(p, i, n)
    neg: u64 = 0
    if i < n and mem_get8(p + i) == 45:
        neg = 1
        i += 1
    iv: u64 = 0
    while i < n:
        c = mem_get8(p + i)
        if c >= 48 and c <= 57:
            iv = iv * 10 + u64(c - 48)
            i += 1
        else:
            break
    fv: f64 = f64(iv)
    if i < n and mem_get8(p + i) == 46:
        i += 1
        sc: f64 = 0.1
        while i < n:
            c = mem_get8(p + i)
            if c >= 48 and c <= 57:
                fv = fv + f64(c - 48) * sc
                sc = sc * 0.1
                i += 1
            else:
                break
    if neg != 0:
        fv = 0.0 - fv
    gi_int_val = iv
    gi_num_val = fv
    return i

@unsafe
def gi_find_in_obj(p: u64, s: u64, e: u64, key: ptr[u8]) -> u64:
    i = gi_skip_ws(p, s, e)
    if i >= e or mem_get8(p + i) != 123:
        return 0
    i += 1
    while i < e:
        i = gi_skip_ws(p, i, e)
        if i >= e or mem_get8(p + i) == 125:
            return 0
        m = gi_match_key(p, i, e, key)
        if m != 0:
            return m
        i = gi_skip_val(p, i, e)
        i = gi_skip_ws(p, i, e)
        if i < e and mem_get8(p + i) == 58:
            i = gi_skip_val(p, i + 1, e)
        i = gi_skip_ws(p, i, e)
        if i < e and mem_get8(p + i) == 44:
            i += 1
    return 0

@unsafe
def fetch_glb_slot(slot_id: u64) -> u64:
    if gi_buf == 0:
        gi_buf = mem_alloc(524288)
    if gi_buf == 0:
        return 0
    tot: u64 = 0
    blk: u64 = 0
    while tot < 524288:
        want: u64 = 524288 - tot
        if want > 32768:
            want = 32768
        r = syscall4(439, win, gi_buf + tot, want, (slot_id & 15) | (blk << 5))
        if r == 0 or r >= 0x8000000000000000:
            break
        tot += r
        if r < want:
            break
        blk += 1
    gi_len = tot
    return tot

@unsafe
def parse_glb_cache(slot_id: u64) -> u64:
    if gi_cached == 1 and gi_len > 28:
        return 1
    ln = fetch_glb_slot(slot_id)
    if ln < 28:
        return 0
    if gi_u32(gi_buf, 0) != 0x46546C67 or gi_u32(gi_buf, 4) != 2:
        return 0
    jlen = u64(gi_u32(gi_buf, 12))
    if gi_u32(gi_buf, 16) != 0x4E4F534A or 20 + jlen + 8 > ln:
        return 0
    gi_json = gi_buf + 20
    gi_jlen = jlen
    boff0 = 20 + jlen
    blen = u64(gi_u32(gi_buf, boff0))
    if gi_u32(gi_buf, boff0 + 4) != 0x004E4942 or boff0 + 8 + blen > ln:
        return 0
    gi_bin = gi_buf + boff0 + 8
    gi_blen = blen
    gi_nbv = 0
    gi_nacc = 0
    gi_nmat = 0
    gi_nmesh = 0
    gi_nnode = 0
    gi_img_bv = 9999
    p = gi_find_in_obj(gi_json, 0, gi_jlen, "bufferViews")
    if p != 0 and mem_get8(gi_json + p) == 91:
        ae = gi_skip_val(gi_json, p, gi_jlen)
        i = p + 1
        while i < ae and gi_nbv < 256:
            i = gi_skip_ws(gi_json, i, ae)
            if i >= ae or mem_get8(gi_json + i) == 93:
                break
            oe = gi_skip_val(gi_json, i, ae)
            gi_bv_off[gi_nbv] = 0
            gi_bv_len[gi_nbv] = 0
            v = gi_find_in_obj(gi_json, i, oe, "byteOffset")
            if v != 0:
                gi_parse_num(gi_json, v, oe)
                gi_bv_off[gi_nbv] = gi_int_val
            v = gi_find_in_obj(gi_json, i, oe, "byteLength")
            if v != 0:
                gi_parse_num(gi_json, v, oe)
                gi_bv_len[gi_nbv] = gi_int_val
            gi_nbv += 1
            i = gi_skip_ws(gi_json, oe, ae)
            if i < ae and mem_get8(gi_json + i) == 44:
                i += 1
    p = gi_find_in_obj(gi_json, 0, gi_jlen, "accessors")
    if p != 0 and mem_get8(gi_json + p) == 91:
        ae = gi_skip_val(gi_json, p, gi_jlen)
        i = p + 1
        while i < ae and gi_nacc < 256:
            i = gi_skip_ws(gi_json, i, ae)
            if i >= ae or mem_get8(gi_json + i) == 93:
                break
            oe = gi_skip_val(gi_json, i, ae)
            gi_acc_bv[gi_nacc] = 0
            gi_acc_cnt[gi_nacc] = 0
            gi_acc_off[gi_nacc] = 0
            gi_acc_ct[gi_nacc] = 5126
            v = gi_find_in_obj(gi_json, i, oe, "bufferView")
            if v != 0:
                gi_parse_num(gi_json, v, oe)
                gi_acc_bv[gi_nacc] = gi_int_val
            v = gi_find_in_obj(gi_json, i, oe, "count")
            if v != 0:
                gi_parse_num(gi_json, v, oe)
                gi_acc_cnt[gi_nacc] = gi_int_val
            v = gi_find_in_obj(gi_json, i, oe, "byteOffset")
            if v != 0:
                gi_parse_num(gi_json, v, oe)
                gi_acc_off[gi_nacc] = gi_int_val
            v = gi_find_in_obj(gi_json, i, oe, "componentType")
            if v != 0:
                gi_parse_num(gi_json, v, oe)
                gi_acc_ct[gi_nacc] = gi_int_val
            gi_nacc += 1
            i = gi_skip_ws(gi_json, oe, ae)
            if i < ae and mem_get8(gi_json + i) == 44:
                i += 1
    p = gi_find_in_obj(gi_json, 0, gi_jlen, "materials")
    if p != 0 and mem_get8(gi_json + p) == 91:
        ae = gi_skip_val(gi_json, p, gi_jlen)
        i = p + 1
        while i < ae and gi_nmat < 64:
            i = gi_skip_ws(gi_json, i, ae)
            if i >= ae or mem_get8(gi_json + i) == 93:
                break
            oe = gi_skip_val(gi_json, i, ae)
            gi_mat_col[gi_nmat] = 0xC8B8A4
            gi_mat_typ[gi_nmat] = 0
            gi_mat_tex[gi_nmat] = 0
            pbr = gi_find_in_obj(gi_json, i, oe, "pbrMetallicRoughness")
            if pbr != 0:
                pe = gi_skip_val(gi_json, pbr, oe)
                bcf = gi_find_in_obj(gi_json, pbr, pe, "baseColorFactor")
                if bcf != 0 and mem_get8(gi_json + bcf) == 91:
                    q = gi_parse_num(gi_json, bcf + 1, pe)
                    lr = gi_num_val
                    q = gi_skip_ws(gi_json, q, pe)
                    if q < pe and mem_get8(gi_json + q) == 44:
                        q += 1
                    q = gi_parse_num(gi_json, q, pe)
                    lg = gi_num_val
                    q = gi_skip_ws(gi_json, q, pe)
                    if q < pe and mem_get8(gi_json + q) == 44:
                        q += 1
                    q = gi_parse_num(gi_json, q, pe)
                    lb = gi_num_val
                    if lr < 0.0:
                        lr = 0.0
                    if lg < 0.0:
                        lg = 0.0
                    if lb < 0.0:
                        lb = 0.0
                    sr = u64(sqrt(lr) * 255.0 + 0.5)
                    sg = u64(sqrt(lg) * 255.0 + 0.5)
                    sb = u64(sqrt(lb) * 255.0 + 0.5)
                    if sr > 255:
                        sr = 255
                    if sg > 255:
                        sg = 255
                    if sb > 255:
                        sb = 255
                    gi_mat_col[gi_nmat] = (sr << 16) | (sg << 8) | sb
                mf = gi_find_in_obj(gi_json, pbr, pe, "metallicFactor")
                if mf != 0:
                    gi_parse_num(gi_json, mf, pe)
                    if gi_num_val > 0.5:
                        gi_mat_typ[gi_nmat] = 2
                rf = gi_find_in_obj(gi_json, pbr, pe, "roughnessFactor")
                if rf != 0 and gi_mat_typ[gi_nmat] == 0:
                    gi_parse_num(gi_json, rf, pe)
                    if gi_num_val < 0.4:
                        gi_mat_typ[gi_nmat] = 1
                bt = gi_find_in_obj(gi_json, pbr, pe, "baseColorTexture")
                if bt != 0:
                    gi_mat_tex[gi_nmat] = 1
            gi_nmat += 1
            i = gi_skip_ws(gi_json, oe, ae)
            if i < ae and mem_get8(gi_json + i) == 44:
                i += 1
    p = gi_find_in_obj(gi_json, 0, gi_jlen, "images")
    if p != 0 and mem_get8(gi_json + p) == 91:
        ae = gi_skip_val(gi_json, p, gi_jlen)
        i = gi_skip_ws(gi_json, p + 1, ae)
        if i < ae and mem_get8(gi_json + i) == 123:
            oe = gi_skip_val(gi_json, i, ae)
            v = gi_find_in_obj(gi_json, i, oe, "bufferView")
            if v != 0:
                gi_parse_num(gi_json, v, oe)
                gi_img_bv = gi_int_val
    p = gi_find_in_obj(gi_json, 0, gi_jlen, "meshes")
    if p != 0 and mem_get8(gi_json + p) == 91:
        ae = gi_skip_val(gi_json, p, gi_jlen)
        i = p + 1
        while i < ae and gi_nmesh < 64:
            i = gi_skip_ws(gi_json, i, ae)
            if i >= ae or mem_get8(gi_json + i) == 93:
                break
            oe = gi_skip_val(gi_json, i, ae)
            gi_m_pos[gi_nmesh] = 9999
            gi_m_uv[gi_nmesh] = 9999
            gi_m_idx[gi_nmesh] = 9999
            gi_m_mat[gi_nmesh] = 9999
            pr = gi_find_in_obj(gi_json, i, oe, "primitives")
            if pr != 0 and mem_get8(gi_json + pr) == 91:
                pe = gi_skip_val(gi_json, pr, oe)
                p0 = gi_skip_ws(gi_json, pr + 1, pe)
                if p0 < pe and mem_get8(gi_json + p0) == 123:
                    p0e = gi_skip_val(gi_json, p0, pe)
                    at = gi_find_in_obj(gi_json, p0, p0e, "attributes")
                    if at != 0:
                        ate = gi_skip_val(gi_json, at, p0e)
                        v = gi_find_in_obj(gi_json, at, ate, "POSITION")
                        if v != 0:
                            gi_parse_num(gi_json, v, ate)
                            gi_m_pos[gi_nmesh] = gi_int_val
                        v = gi_find_in_obj(gi_json, at, ate, "TEXCOORD_0")
                        if v != 0:
                            gi_parse_num(gi_json, v, ate)
                            gi_m_uv[gi_nmesh] = gi_int_val
                    v = gi_find_in_obj(gi_json, p0, p0e, "indices")
                    if v != 0:
                        gi_parse_num(gi_json, v, p0e)
                        gi_m_idx[gi_nmesh] = gi_int_val
                    v = gi_find_in_obj(gi_json, p0, p0e, "material")
                    if v != 0:
                        gi_parse_num(gi_json, v, p0e)
                        gi_m_mat[gi_nmesh] = gi_int_val
            gi_nmesh += 1
            i = gi_skip_ws(gi_json, oe, ae)
            if i < ae and mem_get8(gi_json + i) == 44:
                i += 1
    p = gi_find_in_obj(gi_json, 0, gi_jlen, "nodes")
    if p != 0 and mem_get8(gi_json + p) == 91:
        ae = gi_skip_val(gi_json, p, gi_jlen)
        ni: u64 = 0
        while ni < 64:
            gi_nd_par[ni] = 999
            ni += 1
        i = p + 1
        while i < ae and gi_nnode < 64:
            i = gi_skip_ws(gi_json, i, ae)
            if i >= ae or mem_get8(gi_json + i) == 93:
                break
            oe = gi_skip_val(gi_json, i, ae)
            gi_nd_mesh[gi_nnode] = 9999
            gi_nd_tx[gi_nnode] = 0.0
            gi_nd_ty[gi_nnode] = 0.0
            gi_nd_tz[gi_nnode] = 0.0
            v = gi_find_in_obj(gi_json, i, oe, "mesh")
            if v != 0:
                gi_parse_num(gi_json, v, oe)
                gi_nd_mesh[gi_nnode] = gi_int_val
            v = gi_find_in_obj(gi_json, i, oe, "translation")
            if v != 0 and mem_get8(gi_json + v) == 91:
                q = gi_parse_num(gi_json, v + 1, oe)
                gi_nd_tx[gi_nnode] = gi_num_val
                q = gi_skip_ws(gi_json, q, oe)
                if q < oe and mem_get8(gi_json + q) == 44:
                    q += 1
                q = gi_parse_num(gi_json, q, oe)
                gi_nd_ty[gi_nnode] = gi_num_val
                q = gi_skip_ws(gi_json, q, oe)
                if q < oe and mem_get8(gi_json + q) == 44:
                    q += 1
                q = gi_parse_num(gi_json, q, oe)
                gi_nd_tz[gi_nnode] = gi_num_val
            v = gi_find_in_obj(gi_json, i, oe, "children")
            if v != 0 and mem_get8(gi_json + v) == 91:
                ce = gi_skip_val(gi_json, v, oe)
                q = v + 1
                while q < ce:
                    q = gi_skip_ws(gi_json, q, ce)
                    if q >= ce or mem_get8(gi_json + q) == 93:
                        break
                    q = gi_parse_num(gi_json, q, ce)
                    if gi_int_val < 64:
                        gi_nd_par[gi_int_val] = gi_nnode
                    q = gi_skip_ws(gi_json, q, ce)
                    if q < ce and mem_get8(gi_json + q) == 44:
                        q += 1
            gi_nnode += 1
            i = gi_skip_ws(gi_json, oe, ae)
            if i < ae and mem_get8(gi_json + i) == 44:
                i += 1
    ni = 0
    while ni < gi_nnode:
        wx = gi_nd_tx[ni]
        wy = gi_nd_ty[ni]
        wz = gi_nd_tz[ni]
        cur = gi_nd_par[ni]
        dep: u64 = 0
        while cur != 999 and cur < gi_nnode and dep < 16:
            wx = wx + gi_nd_tx[cur]
            wy = wy + gi_nd_ty[cur]
            wz = wz + gi_nd_tz[cur]
            cur = gi_nd_par[cur]
            dep += 1
        gi_nd_wx[ni] = wx
        gi_nd_wy[ni] = wy
        gi_nd_wz[ni] = wz
        ni += 1
    if gi_img_bv < gi_nbv:
        poff = gi_bv_off[gi_img_bv]
        plen = gi_bv_len[gi_img_bv]
        if poff + plen <= gi_blen:
            png_decode_img_tex(gi_bin + poff, plen)
    gi_cached = 1
    return 1

@unsafe
def load_glb_into(o: u64, slot_id: u64, ni: u64) -> u64:
    if parse_glb_cache(slot_id) == 0:
        return 0
    if ni >= gi_nnode:
        return 0
    mi = gi_nd_mesh[ni]
    if mi >= gi_nmesh:
        return 0
    pa = gi_m_pos[mi]
    if pa >= gi_nacc:
        return 0
    pbv = gi_acc_bv[pa]
    if pbv >= gi_nbv:
        return 0
    vc = gi_acc_cnt[pa]
    if vc == 0 or vc > MAXV:
        return 0
    pbase = gi_bin + gi_bv_off[pbv] + gi_acc_off[pa]
    if gi_bv_off[pbv] + gi_acc_off[pa] + vc * 12 > gi_blen:
        return 0
    wx = gi_nd_wx[ni]
    wy = gi_nd_wy[ni]
    wz = gi_nd_wz[ni]
    onv[o] = 0
    onf[o] = 0
    v: u64 = 0
    while v < vc:
        x = f32_bits_to_f64(gi_u32(pbase, v * 12)) + wx
        y = f32_bits_to_f64(gi_u32(pbase, v * 12 + 4)) + wy
        z = f32_bits_to_f64(gi_u32(pbase, v * 12 + 8)) + wz
        add_v(o, x, y, z)
        v += 1
    has_uv: u64 = 0
    ubase: u64 = 0
    ua = gi_m_uv[mi]
    if ua < gi_nacc and gi_acc_bv[ua] < gi_nbv and gi_acc_cnt[ua] >= vc:
        ubv = gi_acc_bv[ua]
        if gi_bv_off[ubv] + gi_acc_off[ua] + vc * 8 <= gi_blen:
            ubase = gi_bin + gi_bv_off[ubv] + gi_acc_off[ua]
            has_uv = 1
    ia = gi_m_idx[mi]
    if ia < gi_nacc and gi_acc_bv[ia] < gi_nbv:
        ibv = gi_acc_bv[ia]
        ic = gi_acc_cnt[ia]
        ict = gi_acc_ct[ia]
        ibase = gi_bin + gi_bv_off[ibv] + gi_acc_off[ia]
        ti: u64 = 0
        while ti + 2 < ic and onf[o] < MAXF:
            i0: u64 = 0
            i1: u64 = 0
            i2: u64 = 0
            if ict == 5123:
                i0 = gi_u16(ibase, ti * 2)
                i1 = gi_u16(ibase, (ti + 1) * 2)
                i2 = gi_u16(ibase, (ti + 2) * 2)
            else:
                i0 = u64(gi_u32(ibase, ti * 4))
                i1 = u64(gi_u32(ibase, (ti + 1) * 4))
                i2 = u64(gi_u32(ibase, (ti + 2) * 4))
            if i0 < vc and i1 < vc and i2 < vc:
                fi = onf[o]
                add_f3(o, i0, i1, i2, 0)
                if has_uv != 0:
                    set_uv(o, fi, 0, f32_bits_to_f64(gi_u32(ubase, i0 * 8)), f32_bits_to_f64(gi_u32(ubase, i0 * 8 + 4)))
                    set_uv(o, fi, 1, f32_bits_to_f64(gi_u32(ubase, i1 * 8)), f32_bits_to_f64(gi_u32(ubase, i1 * 8 + 4)))
                    set_uv(o, fi, 2, f32_bits_to_f64(gi_u32(ubase, i2 * 8)), f32_bits_to_f64(gi_u32(ubase, i2 * 8 + 4)))
            ti += 3
    else:
        ti = 0
        while ti + 2 < vc and onf[o] < MAXF:
            fi = onf[o]
            add_f3(o, ti, ti + 1, ti + 2, 0)
            if has_uv != 0:
                set_uv(o, fi, 0, f32_bits_to_f64(gi_u32(ubase, ti * 8)), f32_bits_to_f64(gi_u32(ubase, ti * 8 + 4)))
                set_uv(o, fi, 1, f32_bits_to_f64(gi_u32(ubase, (ti + 1) * 8)), f32_bits_to_f64(gi_u32(ubase, (ti + 1) * 8 + 4)))
                set_uv(o, fi, 2, f32_bits_to_f64(gi_u32(ubase, (ti + 2) * 8)), f32_bits_to_f64(gi_u32(ubase, (ti + 2) * 8 + 4)))
            ti += 3
    if has_uv == 0:
        gen_box_uvs(o)
    m_idx = gi_m_mat[mi]
    if m_idx < gi_nmat:
        ocol[o] = gi_mat_col[m_idx]
        omat[o] = gi_mat_typ[m_idx]
        if gi_mat_tex[m_idx] != 0 and img_loaded != 0:
            otex[o] = 6
    otype[o] = 4
    return 1

gi_imp_oid: u64[64]

@unsafe
def do_import_glb():
    gi_cached = 0
    if parse_glb_cache(14) == 0 or gi_nnode == 0:
        set_status("GLB import failed: no kiln.glb on disk", 1)
        out("kiln: glb import failed\n")
        flush()
        return
    p = u64(addr(linebuf[0]))
    ni: u64 = 0
    added: u64 = 0
    while ni < gi_nnode and nnames < MAXOBJ:
        gi_imp_oid[ni] = 999
        if gi_nd_mesh[ni] < gi_nmesh:
            n = put_str(p, 0, "import_glb name=glb")
            n = put_dec(p, n, added_n)
            added_n += 1
            n = put_str(p, n, " k=14 g=")
            n = put_dec(p, n, ni)
            mem_set8(p + n, 10)
            n += 1
            if append_line(p, n) != 0:
                gi_imp_oid[ni] = nnames - 1
                added += 1
        ni += 1
    ni = 0
    par_links: u64 = 0
    while ni < gi_nnode:
        pn = gi_nd_par[ni]
        if gi_imp_oid[ni] != 999 and pn != 999 and pn < gi_nnode and gi_imp_oid[pn] != 999:
            n = put_str(p, 0, "parent name=")
            n = put_str(p, n, name_ptr(gi_imp_oid[ni]))
            n = put_str(p, n, " to=")
            n = put_str(p, n, name_ptr(gi_imp_oid[pn]))
            mem_set8(p + n, 10)
            n += 1
            if append_line(p, n) != 0:
                par_links += 1
        ni += 1
    if added > 0:
        replay(head)
        sel = nnames - 1
        clear_osel()
        osel[sel] = 1
        out("kiln: imported glb ")
        out_u64(gi_len)
        out(" bytes nodes ")
        out_u64(added)
        out(" parented ")
        out_u64(par_links)
        if img_loaded != 0:
            out(" tex ")
            out_u64(img_tw)
            out("x")
            out_u64(img_th)
        out("\n")
        flush()
        set_status("Imported glTF .glb scene", 0)

'''

if "def do_import_glb():" not in src:
    anchor = "@unsafe\ndef do_export_glb():"
    assert anchor in src, "do_export_glb anchor not found"
    src = src.replace(anchor, glb_import_code + anchor, 1)

# 4h. Add File > Import GLB (menu 1 item 9, ddn=10, ddn_c=10)
if '"Import GLB"' not in src:
    src = src.replace('        ddn: u64 = 9\n        if menu_open == 2:', '        ddn: u64 = 10\n        if menu_open == 2:', 1)
    src = src.replace('            ddn_c: i64 = 9\n            if menu_open == 2:', '            ddn_c: i64 = 10\n            if menu_open == 2:', 1)
    old_md = '            draw_text(ddx + 10, dy_m + 160, "Recover Autosave", C_ACCENT)'
    new_md = '            draw_text(ddx + 10, dy_m + 160, "Recover Autosave", C_ACCENT)\n            draw_text(ddx + 10, dy_m + 180, "Import GLB", C_TEXT)'
    assert old_md in src, "menu draw anchor not found"
    src = src.replace(old_md, new_md, 1)
    old_mc = '                    elif mi_ == 8:\n                        do_recover_autosave()'
    new_mc = '                    elif mi_ == 8:\n                        do_recover_autosave()\n                    elif mi_ == 9:\n                        do_import_glb()'
    assert old_mc in src, "menu click anchor not found"
    src = src.replace(old_mc, new_mc, 1)

open(kiln_path, "w").write(src)
print("Patched kiln.cud successfully! Lines:", len(src.splitlines()))
