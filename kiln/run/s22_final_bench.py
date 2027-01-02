#!/usr/bin/env python3
import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "..", ".."))
import sys as _sys42
if (_KILN_HOME + '/run') not in _sys42.path:
    _sys42.path.insert(0, (_KILN_HOME + '/run'))
import qemu_cleanup as _qc42
import os, sys, json, subprocess, shutil
run=(_KILN_HOME + '/run')
root=(_KILN_HOME)
disk=run+"/os/nv-s22final.img"

def go(name, steps, envextra):
    env=os.environ.copy()
    env.pop("NVME",None)
    env.update(NV=disk, ISO="iso/desktop-hd.iso")
    env.update(envextra)
    _qc42.run_driver([sys.executable,run+"/drive.py",name,json.dumps(steps),"65"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT,timeout=240,check=True)
    txt=open(run+"/"+name+".serial",errors="replace").read()
    print("===",name,"===")
    for l in txt.splitlines():
        if "kiln: " in l:
            l=l[l.index("kiln: "):]
            if any(k in l for k in ["replay","render no-AA","resize ","imported","recovered","checksum"]):
                extra=""
                try:
                    if "resize " in l:
                        p=l.split()
                        aa=int(p[4]); no=int(p[6])
                        extra=f"  => {aa/3e6:.1f} ms AA / {no/3e6:.1f} ms no-AA"
                except Exception: pass
                print(l+extra)
    print("panic=", "PANIC" in txt, "bounds=", "bounds check failed" in txt, flush=True)

try:
    shutil.copyfile(run+"/os/nv-base.img",disk)
    go("s22finalhd",[[1,["sendkey f9"],""],[2,["sendkey f9"],""],[2,["sendkey f9"],""],
      [2,["sendkey f9"],""],[2,["sendkey f9"],""],[2,["sendkey f9"],""],[1,["sendkey f9"],"s22final"],[2,[],""]], {})
    shutil.copyfile(run+"/os/nv-base.img",disk)
    open("/tmp/s22final_auto.jnl","w").write("import_obj name=suzanne k=1 g=0\nmod_add name=suzanne m=2 a=3 b=0\ncamera yaw=25 pitch=18 dist=7.8\n")
    for nm,sp in [("import.obj","/tmp/at15_suzanne.obj"),("autosave.jnl","/tmp/s22final_auto.jnl")]:
        subprocess.run([sys.executable,run+"/inject_obj.py",disk,nm,sp],check=True,stdout=subprocess.DEVNULL)
    dy=26+8*20
    moves=[]
    first=True
    while dy>0:
        step=min(75,dy); moves.append(f"mouse_move {20 if first else 0} {step}"); dy-=step; first=False
    steps=[[1.5,["sendkey f9"],""],[0.4,["mouse_move -120 -120"]*12,""],
      [0.5,["mouse_move 94 32","mouse_button 1","mouse_button 0"],""],
      [6,moves+["mouse_button 1","mouse_button 0"],""],
      [10,["sendkey f9"],""],[10,["sendkey f9"],""],[10,["sendkey f9"],""]]
    go("s22finaldense",steps,{})
finally:
    if os.path.exists(disk): os.remove(disk)
