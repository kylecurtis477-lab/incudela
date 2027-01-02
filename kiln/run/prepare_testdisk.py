#!/usr/bin/env python3
"""Create initial Kiln test data disks from the freshly built EFI disk and small filesystem fixtures."""
import gzip, os, shutil, struct, subprocess, sys

here = os.path.dirname(os.path.abspath(__file__))
home = os.path.abspath(os.environ.get("KILN_HOME") or os.path.join(here, ".."))
repo = os.path.abspath(os.environ.get("KILN_REPO") or os.path.join(here, "..", ".."))
sys.path.insert(0, here)
import inject_obj

import uuid
FORGE = uuid.UUID("D0C2E3A1-6B7F-4F0A-9E11-466F72676546")

def create(target, filesystem):
    if os.path.exists(target):
        print("keeping existing", target)
        return
    tmp = target + ".tmp"
    try:
        shutil.copyfile(os.path.join(repo, "build", "efi", "disk.img"), tmp)
        subprocess.run([sys.executable, os.path.join(repo, "tools", "incudela-part.py"),
                        "create", tmp, "16", "--yes-add-incudela-partition"], check=True)
        with gzip.open(os.path.join(home, "fixtures", filesystem), "rb") as f:
            fs = f.read()
        with open(tmp, "r+b") as f:
            offsets = []
            f.seek(0)
            raw = open(tmp, "rb").read()
            elba, count, size = struct.unpack_from("<QII", raw, 512 + 72)
            forge = FORGE.bytes_le
            for n in range(count):
                e = raw[elba * 512 + n * size: elba * 512 + (n + 1) * size]
                if e[:16] == forge:
                    first, last = struct.unpack_from("<QQ", e, 32)
                    offsets.append((first * 512, (last - first + 1) * 512))
            if len(offsets) != 1 or offsets[0][1] != len(fs):
                raise RuntimeError("unexpected Incudela data partition layout")
            f.seek(offsets[0][0])
            f.write(fs)
        os.replace(tmp, target)
        print("created", target)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)

if __name__ == "__main__":
    osd = os.path.join(home, "run", "os")
    os.makedirs(osd, exist_ok=True)
    base = os.path.join(osd, "nv-base.img")
    restore = os.path.join(osd, "nv2.img")
    create(base, "base-fs.bin.gz")
    if not os.path.exists(restore):
        shutil.copyfile(base, restore)
        inject_obj.inject_file(restore, "kiln_a.jnl", os.path.join(home, "fixtures", "restore-kiln_a.jnl"))
    else:
        print("keeping existing", restore)
