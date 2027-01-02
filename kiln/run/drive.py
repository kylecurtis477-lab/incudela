#!/usr/bin/env python3
import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "..", ".."))
# Test harness: boot the Kiln desktop ISO in QEMU, send monitor commands at given serial markers or delays,
# take screendumps, convert to PNG via Python zlib.
import subprocess, sys, os, time, struct, zlib, json
run = (_KILN_HOME + '/run')
name = sys.argv[1]
script = json.loads(sys.argv[2])  # list of [wait_seconds, [commands...], shotname or "", optional marker]
os.chdir(run)
for f in os.listdir("."):
    if f.startswith("mon-" + name):
        os.remove(f)
mon_in = "mon-%s.in" % name
mon_out = "mon-%s.out" % name
serial_path = "%s/%s.serial" % (run, name)
os.mkfifo(mon_in); os.mkfifo(mon_out)
Q = ["qemu-system-x86_64", "-cpu", "max", "-display", "none", "-no-reboot", "-net", "none", "-m", "256", "-smp", "4",
     "-serial", "file:" + serial_path,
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
FAST = os.environ.get("KILN_AUTOTEST_FAST") == "1"
_normal42 = False
try:
    fi = os.open(mon_in, os.O_RDWR)
    fo = os.open(mon_out, os.O_RDWR)

    def cmd(c):
        os.write(fi, (c + "\n").encode())
        time.sleep(0.12 if FAST else 0.25)

    def wait_marker(marker, timeout_s, start_pos=0, post_sleep=0.4):
        t0 = time.time()
        while time.time() - t0 < timeout_s:
            if os.path.exists(serial_path):
                try:
                    with open(serial_path, "rb") as sf:
                        sf.seek(start_pos)
                        chunk = sf.read().decode("utf-8", errors="replace")
                    if "PANIC" in chunk or marker in chunk:
                        time.sleep(post_sleep)
                        return True
                except Exception:
                    pass
            time.sleep(0.05)
        dt = time.time() - t0
        tail = ""
        if os.path.exists(serial_path):
            try:
                tail = open(serial_path, errors="replace").read()[-500:]
            except Exception:
                pass
        msg = f"[drive] TIMEOUT waiting for marker {marker!r} after {dt:.1f}s (name={name}, start_pos={start_pos})\nSERIAL TAIL:\n{tail}\n"
        sys.stderr.write(msg)
        sys.stderr.flush()
        try:
            with open(f"{run}/{name}.timeout.log", "a") as tf:
                tf.write(msg)
        except Exception:
            pass
        return False

    def ppm_to_png(src, dst):
        d = open(src, "rb").read()
        parts = d.split(maxsplit=4)
        w, h = int(parts[1]), int(parts[2])
        px = parts[4]
        raw = b"".join(b"\x00" + px[y*w*3:(y+1)*w*3] for y in range(h))
        def chunk(t, b):
            return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b) & 0xffffffff)
        png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 1 if FAST else 9)) + chunk(b"IEND", b"")
        open(dst, "wb").write(png)

    def ready_counts(cmds):
        keys = buttons = moves = 0
        for c in cmds:
            if c.startswith("sendkey "):
                key = c.split()[1]
                # Preserve the original duration for animation playback.
                if key == "spc":
                    return None
                last = key.split("-")[-1]
                if last in ("ctrl", "shift", "alt"):
                    return None
                keys += 1
            elif c.startswith("mouse_button "):
                buttons += 1
            elif c.startswith("mouse_move "):
                _, dx, dy = c.split()
                if int(dx) or int(dy):
                    moves += 1
            else:
                return None
        if not cmds:
            return None
        return keys, buttons, moves

    def counts_ready(chunk, expected):
        keys, buttons, moves = expected
        return (chunk.count("kiln: done key") >= keys
                and chunk.count("kiln: done button") >= buttons
                and chunk.count("kiln: done move") >= moves)

    def wait_ready(cmds, start_pos, timeout_s, trailing=True):
        expected = ready_counts(cmds)
        if expected is None:
            if trailing:
                time.sleep(timeout_s)
            return False
        t0 = time.time()
        while time.time() - t0 < timeout_s:
            try:
                with open(serial_path, "rb") as sf:
                    sf.seek(start_pos)
                    chunk = sf.read().decode("utf-8", errors="replace")
            except OSError:
                chunk = ""
            if "PANIC" in chunk:
                return False
            if counts_ready(chunk, expected):
                time.sleep(0.08)
                return True
            time.sleep(0.05)
        return False

    boot_ceil = max(90.0, float(sys.argv[3])) if len(sys.argv) > 3 else 120.0
    # Wait for Kiln startup completion ("kiln: window " appears after selfcheck+initial draw; fallback "desktop: input ready")
    if not wait_marker("kiln: window ", boot_ceil, start_pos=0, post_sleep=0.5 if FAST else 1.2):
        wait_marker("desktop: input ready", 10.0, start_pos=0, post_sleep=1.5)

    for step in script:
        wait = float(step[0])
        cmds = step[1]
        shot = step[2]
        marker = step[3] if len(step) > 3 else ""
        pos0 = os.path.getsize(serial_path) if os.path.exists(serial_path) else 0
        for c in cmds:
            cmd(c)
        if marker:
            ok = wait_marker(marker, max(wait, 10.0), start_pos=pos0, post_sleep=0.10 if FAST else 0.5)
            if FAST and ok:
                # Wait until the operation has also redrawn. Bound this extra wait.
                # Failure operations may emit another marker, so only check if needed below.
                wait_ready(cmds, pos0, 2.0, trailing=False)
        elif FAST:
            wait_ready(cmds, pos0, wait)
        else:
            time.sleep(wait)
        if shot:
            ppm = "%s/%s-%s.ppm" % (run, name, shot)
            if os.path.exists(ppm):
                os.remove(ppm)
            cmd("screendump " + ppm)
            if FAST:
                import re as _re42
                ts = time.time()
                while time.time() - ts < 1.2:
                    try:
                        with open(ppm, "rb") as sf:
                            head42 = []
                            pos42 = 0
                            data42 = sf.read(128)
                        fields42 = data42.split(None, 4)
                        if len(fields42) == 5 and fields42[0] == b"P6":
                            w42, h42 = int(fields42[1]), int(fields42[2])
                            # QEMU writes a P6 header followed by one whitespace byte.
                            offset42 = data42.find(fields42[3], 3)
                            # Find the max-value token using the full header length.
                            tokens42 = _re42.match(rb"P6\s+\d+\s+\d+\s+\d+\s", data42)
                            if tokens42 and os.path.getsize(ppm) >= tokens42.end() + w42 * h42 * 3:
                                break
                    except OSError:
                        pass
                    time.sleep(0.05)
            else:
                time.sleep(1.2)
            ppm_to_png(ppm, "%s/../shots/%s-%s.png" % (run, name, shot))
            print("shot", shot)
    cmd("quit")
    _normal42 = True
finally:
    _owned42.stop(graceful=_normal42)
print(open(serial_path, errors="replace").read()[-3000:])

