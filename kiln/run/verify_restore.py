#!/usr/bin/env python3
import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "..", ".."))
import subprocess, sys, os, time, shutil

import sys as _sys42
if (_KILN_HOME + '/run') not in _sys42.path:
    _sys42.path.insert(0, (_KILN_HOME + '/run'))
import qemu_cleanup as _qc42
run = (_KILN_HOME + '/run')
os.chdir(run)
count = int(sys.argv[1]) if len(sys.argv) > 1 else 5
prefix = sys.argv[2] if len(sys.argv) > 2 else "v4"
src_disk = sys.argv[3] if len(sys.argv) > 3 else "os/nv2.img"

passed = 0
failed = 0
panics = 0
blanks = 0
bounds = 0

for i in range(1, count + 1):
    name = f"{prefix}_{i:02d}"
    disk = f"os/{name}.img"
    serial = f"{name}.serial"
    if os.path.exists(serial):
        os.remove(serial)
    shutil.copyfile(src_disk, disk)
    t0 = time.time()
    Q = [
        "qemu-system-x86_64", "-cpu", "max", "-display", "none", "-no-reboot", "-net", "none",
        "-m", "256", "-smp", "4",
        "-serial", f"file:{run}/{serial}",
        "-drive", "file=os/vdisk.img,format=raw,if=none,id=vd,readonly=on",
        "-device", "virtio-blk-pci,drive=vd",
        "-boot", "d", "-cdrom", "iso/desktop.iso",
        "-drive", f"file={disk},format=raw,if=none,id=nv,cache=writethrough",
        "-device", "nvme,drive=nv,serial=forge-nv0",
    ]
    _owned42 = _qc42.start_qemu(Q, name, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    p = _owned42.proc
    try:
        status = "TIMEOUT"
        txt = ""
        while time.time() - t0 < 60:
            if os.path.exists(serial):
                txt = open(serial, errors="replace").read()
                if "PANIC" in txt:
                    status = "PANIC"
                    break
                if "bounds check failed" in txt:
                    status = "BOUNDS"
                    break
                if "desktop: input ready" in txt and ("kiln: loaded " in txt or ("loaded " in txt and " bytes, " in txt and " entries\n" in txt) or "kiln: window 1, 20 journal entries, 7 objects" in txt) and "kiln: window 1," in txt and "selfcheck PASS" in txt:
                    status = "PASS"
                    break
            if p.poll() is not None:
                txt = open(serial, errors="replace").read() if os.path.exists(serial) else ""
                if "PANIC" in txt:
                    status = "PANIC"
                else:
                    status = f"EXITED({p.returncode})"
                break
            time.sleep(0.1)
    finally:
        _owned42.stop()
    dt = time.time() - t0
    os.remove(disk)
    if status == "PASS":
        passed += 1
    else:
        failed += 1
        if status == "PANIC":
            panics += 1
        elif status == "BOUNDS":
            bounds += 1
        elif "desktop: input ready" in txt and "kiln: loaded " not in txt:
            status = "BLANK"
            blanks += 1
    print(f"{name}: {status} ({dt:.1f}s)", flush=True)

print(f"SUMMARY: total={count} pass={passed} fail={failed} panic={panics} blank={blanks} bounds={bounds}", flush=True)
sys.exit(0 if failed == 0 else 1)
