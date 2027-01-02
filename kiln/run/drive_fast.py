#!/usr/bin/env python3
import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "..", ".."))
# Test harness: boot the Kiln desktop ISO in QEMU, send monitor commands at given serial markers or delays,
# take screendumps, convert to PNG with Blender is not needed (PPM->PNG via Python zlib).
import subprocess, sys, os, time, socket, struct, zlib, json
run = (_KILN_HOME + '/run')
name = sys.argv[1]
script = json.loads(sys.argv[2])  # list of [wait_seconds, [commands...], shotname or ""]
os.chdir(run)
for f in os.listdir("."):
    if f.startswith("mon-" + name):
        os.remove(f)
mon_in = "mon-%s.in" % name
mon_out = "mon-%s.out" % name
os.mkfifo(mon_in); os.mkfifo(mon_out)
Q = ["qemu-system-x86_64", "-cpu", "max", "-display", "none", "-no-reboot", "-net", "none", "-m", "256", "-smp", "4",
     "-serial", "file:%s/%s.serial" % (run, name),
     "-chardev", "pipe,id=mon,path=%s/mon-%s" % (run, name), "-monitor", "chardev:mon",
     "-drive", "file=os/vdisk.img,format=raw,if=none,id=vd,readonly=on", "-device", "virtio-blk-pci,drive=vd",
     "-boot", "d", "-cdrom", os.environ.get("ISO", "iso/desktop.iso")]
nv_img = os.environ.get("NV") or os.environ.get("NVME")
if nv_img:
    Q += ["-drive", "file=" + nv_img + ",format=raw,if=none,id=nv,cache=writethrough", "-device", "nvme,drive=nv,serial=forge-nv0"]
import sys as _sys42
if (_KILN_HOME + '/run') not in _sys42.path:
    _sys42.path.insert(0, (_KILN_HOME + '/run'))
import qemu_cleanup as _qc42
_owned42 = _qc42.start_qemu(Q, name)
p = _owned42.proc
_normal42 = False
try:
    fi = os.open(mon_in, os.O_RDWR)
    fo = os.open(mon_out, os.O_RDWR)
    def cmd(c):
        os.write(fi, (c + "\n").encode())
        time.sleep(0.25)
    def ppm_to_png(src, dst):
        d = open(src, "rb").read()
        parts = d.split(maxsplit=4)
        w, h = int(parts[1]), int(parts[2])
        px = parts[4]
        raw = b"".join(b"\x00" + px[y*w*3:(y+1)*w*3] for y in range(h))
        def chunk(t, b):
            return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b) & 0xffffffff)
        png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
        open(dst, "wb").write(png)
    _t=time.time()
    while time.time()-_t < 120:
        try:
            _s=open(run+"/"+name+".serial",errors="replace").read()
        except FileNotFoundError:
            _s=""
        if "PANIC" in _s or ("desktop: input ready" in _s and "kiln: window 1," in _s):
            break
        time.sleep(0.5)
    time.sleep(3)
    for wait, cmds, shot in script:
        for c in cmds:
            cmd(c)
        time.sleep(wait)
        if shot:
            ppm = "%s/%s-%s.ppm" % (run, name, shot)
            if os.path.exists(ppm):
                os.remove(ppm)
            cmd("screendump " + ppm)
            time.sleep(1.5)
            ppm_to_png(ppm, "%s/../shots/%s-%s.png" % (run, name, shot))
            print("shot", shot)
    cmd("quit")
    _normal42 = True
finally:
    _owned42.stop(graceful=_normal42)
print(open(name + ".serial", errors="replace").read()[-3000:])
