#!/usr/bin/env python3
"""Extract kiln.obj and kiln.stl from an Incudela FS disk image and validate their geometry."""
import struct, sys, os

FFS_MAGIC = 0x3153464547524F46  # "FORGEFS1"

def read_ffs_files(img_path, names):
    data = open(img_path, "rb").read()
    # Locate the FORGEFS1 superblock (4 KiB aligned)
    sig = struct.pack("<Q", FFS_MAGIC)
    sb_off = -1
    pos = 0
    while True:
        j = data.find(sig, pos)
        if j < 0:
            break
        if j % 4096 == 0:
            sb_off = j
            break
        pos = j + 1
    if sb_off < 0:
        raise RuntimeError("4 KiB-aligned FORGEFS1 superblock not found in " + img_path)
    # Inode table is block 1 (4096 bytes after superblock): 64 inodes x 64 bytes
    # Per inode: 5 u64s name (40 bytes), u64 size, u64 start_blk, u64 nblk
    it_off = sb_off + 4096
    found = {}
    for i in range(64):
        ent = data[it_off + i * 64 : it_off + (i + 1) * 64]
        raw_name = ent[:40]
        if raw_name[0] == 0:
            continue
        name = raw_name.split(b"\x00", 1)[0].decode("ascii", errors="replace")
        size, start_blk, nblk = struct.unpack("<QQQ", ent[40:64])
        if name in names:
            file_off = sb_off + start_blk * 4096
            found[name] = data[file_off : file_off + size]
    return found

def validate_obj(raw):
    text = raw.decode("ascii")
    objs, verts, faces = [], [], []
    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if parts[0] in ("mtllib", "usemtl"):
            continue
        if parts[0] == "o":
            objs.append(parts[1])
        elif parts[0] == "v":
            assert len(parts) == 4, f"OBJ line {lineno}: bad vertex {line}"
            verts.append(tuple(float(x) for x in parts[1:4]))
        elif parts[0] == "vt":
            assert len(parts) == 3, f"OBJ line {lineno}: bad uv {line}"
            _ = (float(parts[1]), float(parts[2]))
        elif parts[0] == "f":
            assert len(parts) in (4, 5), f"OBJ line {lineno}: bad face {line}"
            idxs = [int(x.split("/")[0]) for x in parts[1:]]
            faces.append(idxs)
        else:
            raise AssertionError(f"OBJ line {lineno}: unexpected {line}")
    nv = len(verts)
    assert nv > 0 and len(faces) > 0, "Empty OBJ"
    for idxs in faces:
        for idx in idxs:
            assert 1 <= idx <= nv, f"OBJ index out of range: {idx} (nv={nv})"
    xs = [v[0] for v in verts]
    ys = [v[1] for v in verts]
    zs = [v[2] for v in verts]
    return {
        "objects": objs,
        "vertices": nv,
        "faces": len(faces),
        "bbox": ((min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs))),
    }

def validate_stl(raw):
    text = raw.decode("ascii")
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    assert lines[0].startswith("solid "), f"Bad STL header: {lines[0]}"
    assert lines[-1].startswith("endsolid "), f"Bad STL footer: {lines[-1]}"
    facets = 0
    i = 1
    while i < len(lines) - 1:
        assert lines[i].startswith("facet normal "), f"Line {i}: {lines[i]}"
        n = [float(x) for x in lines[i].split()[2:5]]
        assert len(n) == 3
        assert lines[i + 1] == "outer loop"
        for k in range(3):
            vp = lines[i + 2 + k].split()
            assert vp[0] == "vertex" and len(vp) == 4
            _ = [float(x) for x in vp[1:4]]
        assert lines[i + 5] == "endloop"
        assert lines[i + 6] == "endfacet"
        facets += 1
        i += 7
    assert facets > 0
    return {"facets": facets}


def validate_glb(raw):
    import json
    assert len(raw) >= 28, "GLB too small"
    magic, version, total_len = struct.unpack_from("<III", raw, 0)
    assert magic == 0x46546C67, f"Bad GLB magic {hex(magic)}"
    assert version == 2, f"Bad GLB version {version}"
    assert total_len == len(raw), f"GLB length mismatch {total_len} vs {len(raw)}"
    jlen, jtype = struct.unpack_from("<II", raw, 12)
    assert jtype == 0x4E4F534A, f"Bad JSON chunk type {hex(jtype)}"
    assert jlen % 4 == 0, "JSON chunk not 4-byte aligned"
    doc = json.loads(raw[20:20+jlen].decode("utf-8"))
    assert doc["asset"]["version"] == "2.0"
    boff0 = 20 + jlen
    blen, btype = struct.unpack_from("<II", raw, boff0)
    assert btype == 0x004E4942, f"Bad BIN chunk type {hex(btype)}"
    assert blen % 4 == 0 and boff0 + 8 + blen == len(raw)
    assert len(doc["buffers"]) == 1 and doc["buffers"][0]["byteLength"] == blen
    for bv in doc["bufferViews"]:
        assert bv["byteOffset"] + bv["byteLength"] <= blen
    for acc in doc["accessors"]:
        assert acc["count"] > 0
        if "min" in acc and "max" in acc:
            for k in range(3):
                assert acc["min"][k] <= acc["max"][k] + 1e-5
    nodes = doc.get("nodes", [])
    meshes = doc.get("meshes", [])
    mats = doc.get("materials", [])
    assert len(nodes) == len(meshes) and len(mats) == len(meshes) and len(meshes) > 0
    children_count = sum(len(n.get("children", [])) for n in nodes)
    png_info = None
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
    return {"bytes": len(raw), "meshes": len(meshes), "nodes": len(nodes), "materials": len(mats), "children": children_count, "png": png_info}

if __name__ == "__main__":
    img = sys.argv[1]
    out_dir = sys.argv[2] if len(sys.argv) > 2 else "."
    files = read_ffs_files(img, {"kiln.obj", "kiln.stl", "kiln.mtl", "render.ppm", "seq00.ppm", "seq01.ppm", "seq02.ppm", "seq03.ppm", "kiln.glb"})
    assert "kiln.obj" in files, "kiln.obj not found on disk"
    assert "kiln.stl" in files, "kiln.stl not found on disk"
    os.makedirs(out_dir, exist_ok=True)
    for k, v in files.items():
        open(os.path.join(out_dir, k), "wb").write(v)
    obj_info = validate_obj(files["kiln.obj"])
    if "kiln.glb" in files:
        gi = validate_glb(files["kiln.glb"])
        print(f"GLB VALID: {gi['bytes']} bytes, {gi['meshes']} meshes, {gi['nodes']} nodes ({gi['children']} parented), {gi['materials']} PBR materials")
        if gi.get("png"):
            pw, ph, pnb = gi["png"]
            print(f"PNG VALID: {pw}x{ph} RGB ({pnb} bytes embedded in kiln.glb)")
    stl_info = validate_stl(files["kiln.stl"])
    print(f"OBJ VALID: {len(files['kiln.obj'])} bytes, {len(obj_info['objects'])} objects ({', '.join(obj_info['objects'])}), {obj_info['vertices']} vertices, {obj_info['faces']} faces")
    print(f"  bbox X={obj_info['bbox'][0][0]:.2f}..{obj_info['bbox'][0][1]:.2f} Y={obj_info['bbox'][1][0]:.2f}..{obj_info['bbox'][1][1]:.2f} Z={obj_info['bbox'][2][0]:.2f}..{obj_info['bbox'][2][1]:.2f}")
    print(f"STL VALID: {len(files['kiln.stl'])} bytes, {stl_info['facets']} triangles")
    if "kiln.mtl" in files:
        mtl_txt = files["kiln.mtl"].decode("ascii")
        mats = [ln.split()[1] for ln in mtl_txt.splitlines() if ln.startswith("newmtl ")]
        assert len(mats) == len(obj_info["objects"]), f"MTL count {len(mats)} != OBJ objects {len(obj_info['objects'])}"
        obj_txt = files["kiln.obj"].decode("ascii")
        assert "mtllib kiln.mtl" in obj_txt, "OBJ missing mtllib kiln.mtl"
        for m in mats:
            assert f"usemtl {m}" in obj_txt, f"OBJ missing usemtl {m}"
        assert "Kd " in mtl_txt and "Ks " in mtl_txt and "Ns " in mtl_txt
        print(f"MTL VALID: {len(files['kiln.mtl'])} bytes, {len(mats)} materials")

    if "render.ppm" in files:
        raw = files["render.ppm"]
        nl3 = raw.find(b"\n", raw.find(b"\n", raw.find(b"\n") + 1) + 1)
        hdr = raw[:nl3].decode("ascii").split()
        assert hdr[0] == "P6", f"Bad PPM header: {hdr}"
        rw, rh, mv = int(hdr[1]), int(hdr[2]), int(hdr[3])
        body = raw[nl3 + 1:]
        assert len(body) == rw * rh * 3, f"Bad PPM size: {len(body)} != {rw*rh*3}"
        from PIL import Image
        im = Image.frombytes("RGB", (rw, rh), body)
        png_path = os.path.join(out_dir, "render.png")
        im.save(png_path)
        print(f"PPM VALID: {rw}x{rh}, {len(raw)} bytes -> {png_path}")

    seq_ok = 0
    for sf in range(4):
        fn = f"seq0{sf}.ppm"
        if fn in files:
            raw = files[fn]
            nl3 = raw.find(b"\n", raw.find(b"\n", raw.find(b"\n") + 1) + 1)
            hdr = raw[:nl3].decode("ascii").split()
            assert hdr[0] == "P6", f"Bad {fn} header: {hdr}"
            rw, rh, mv = int(hdr[1]), int(hdr[2]), int(hdr[3])
            body = raw[nl3 + 1:]
            assert len(body) == rw * rh * 3, f"Bad {fn} size: {len(body)} != {rw*rh*3}"
            from PIL import Image
            im = Image.frombytes("RGB", (rw, rh), body)
            png_path = os.path.join(out_dir, f"seq0{sf}.png")
            im.save(png_path)
            seq_ok += 1
    if seq_ok > 0:
        print(f"SEQ VALID: {seq_ok} frames (600x450) -> {out_dir}/seq00..0{seq_ok-1}.png")
