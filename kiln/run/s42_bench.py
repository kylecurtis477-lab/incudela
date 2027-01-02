#!/usr/bin/env python3
import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "..", ".."))
import os, sys, json, statistics, subprocess, shutil, re
run = (_KILN_HOME + '/run')
root = (_KILN_HOME)
sys.path.insert(0, run)
import qemu_cleanup as _qc42

disk = run + "/os/nv-s42-bench.img"
jpath = "/tmp/s42_bench.jnl"
current = (_KILN_REPO + '/build/user/kiln.elf')
bins = [("S41", root + "/backup-stage41/kiln.elf"), ("S42", (_KILN_HOME + '/run/os/s42-bench.elf'))]
env = dict(os.environ, NV=disk, ISO="iso/desktop.iso")
env.pop("NVME", None)
env.pop("KILN_AUTOTEST_FAST", None)
os.chdir(run)

def install_elf(elf):
    subprocess.run(["mcopy", "-o", "-i", (_KILN_REPO + '/build/efi/disk.img@@1M'), elf, "::/EFI/Incudela/bin/kiln"], check=True)
    subprocess.run(["bash", root + "/mkiso.sh"], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["mcopy", "-o", "-i", run + "/os/vdisk.img@@1M", elf, "::/EFI/Incudela/bin/kiln"], check=True)

def click(idx):
    dy = 26 + idx * 20
    m = []
    first = True
    while dy > 0:
        st = min(75, dy)
        m.append("mouse_move %d %d" % (20 if first else 0, st))
        dy -= st
        first = False
    return [[.4, ["mouse_move -120 -120"] * 12, ""], [.5, ["mouse_move 94 32", "mouse_button 1", "mouse_button 0"], ""], [5.5, m + ["mouse_button 1", "mouse_button 0"], ""]]

data = {"S41": [], "S42": []}
try:
    shutil.copyfile(current, bins[1][1])
    with open(jpath, "w") as f:
        f.write("import_obj name=suzanne k=1 g=0\nmod_add name=suzanne m=2 a=3 b=0\nsmooth name=suzanne\ncamera yaw=25 pitch=18 dist=7.8\n")
    for it in range(2):
        order = bins if it % 2 == 0 else list(reversed(bins))
        for tag, elf in order:
            install_elf(elf)
            shutil.copyfile(run + "/os/nv-base.img", disk)
            for nm, sp in [("import.obj", "/tmp/at15_suzanne.obj"), ("autosave.jnl", jpath)]:
                subprocess.run([sys.executable, run + "/inject_obj.py", disk, nm, sp], check=True, stdout=subprocess.DEVNULL)
            name = "s42bench_%s_%d" % (tag, it)
            ser = run + "/" + name + ".serial"
            if os.path.exists(ser):
                os.remove(ser)
            steps = [[1.5, ["sendkey f9"], ""]] + click(8) + [[5.5, ["sendkey f9"], ""], [6.0, [], ""]]
            _qc42.run_driver([sys.executable, run + "/drive_fast.py", name, json.dumps(steps), "60"],
                             env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, timeout=130, check=True)
            txt = open(ser, errors="replace").read()
            sta = orb = fs = None
            for l in txt.splitlines():
                m = re.search(r"kiln: resize 1600x900 edge-AA (\d+)", l)
                if m: sta = int(m.group(1)) / 2.4e6
                m = re.search(r"kiln: orbit 1600x900 edge-AA (\d+)", l)
                if m: orb = int(m.group(1)) / 2.4e6
                if "phase_cyc res=1600x900" in l and "proj_shade=0" in l:
                    m = re.search(r"fshad=(\d+)", l)
                    if m: fs = int(m.group(1)) / 2.4e6
            print(tag, it, "load", open("/proc/loadavg").read().split()[0], "static", sta, "orbit", orb, "floor shadow", fs, flush=True)
            if None in (sta, orb, fs) or "PANIC" in txt:
                raise RuntimeError("benchmark run incomplete: " + name)
            data[tag].append((sta, orb, fs))
    for tag, vals in data.items():
        print(tag, "median static, orbit, floor shadow:", [round(statistics.median(v[i] for v in vals), 2) for i in range(3)], flush=True)
finally:
    try:
        install_elf(bins[1][1] if os.path.exists(bins[1][1]) else current)
    finally:
        for p in (disk, bins[1][1]):
            if os.path.exists(p):
                os.remove(p)
