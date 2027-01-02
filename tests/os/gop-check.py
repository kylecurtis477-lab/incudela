#!/usr/bin/env python3
# tests/os/gop-check.py: run one native UEFI boot and strictly check its GOP handoff.
#   gop-check.py native|switch HARNESS NAME LOG TIMEOUT MARKERS FBTEXT -- qemu args...
#   gop-check.py --check native|switch LOG PPM GENERATIONS
# native: OVMF's default 1280x800 EDID mode must be kept without calling SetMode.
# switch: OVMF starts at 800x600; the loader must set a 1024x768 mode.
# All original harness markers and framebuffer checks still run. Existing FAIL/HANG
# lines are preserved verbatim, and additional checks are folded into the same result.

import os
import re
import subprocess
import sys
from pathlib import Path

CONFIG = {
    "native": (1280, 800),
    "switch": (1024, 768),
}


def check(kind, log, ppm, generations):
    w, h = CONFIG[kind]
    bad = []
    try:
        text = Path(log).read_bytes().decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n")
    except OSError as e:
        return [f"cannot read log: {e}"]
    lines = text.split("\n")

    loader_end = lines.index("exiting boot services...") if "exiting boot services..." in lines else -1
    if loader_end < 0:
        bad.append("missing ExitBootServices")
    loader = lines[:loader_end] if loader_end >= 0 else []
    gop = [s for s in text.split("\n") if s.startswith("GOP ") or s.startswith("no GOP")]
    if len(gop) != 2 or [s for s in loader if s.startswith("GOP ")] != gop:
        bad.append(f"expected two loader GOP lines, got {gop}")
    else:
        if kind == "native":
            m = re.fullmatch(r"GOP modes ([0-9]+), kept native mode", gop[0])
            if not m or int(m.group(1)) == 0:
                bad.append(f"expected native GOP mode to be kept: {gop[0]}")
        else:
            m = re.fullmatch(r"GOP modes ([0-9]+), set mode ([0-9]+)", gop[0])
            if not m or not (0 <= int(m.group(2)) < int(m.group(1))):
                bad.append(f"expected loader to switch GOP mode: {gop[0]}")
        m2 = re.fullmatch(rf"GOP {w}x{h} fb 0x([0-9a-fA-F]{{16}})", gop[1])
        if not m2 or int(m2.group(1), 16) == 0:
            bad.append(f"expected GOP {w}x{h}, got {gop[1]}")

    if ", set mode " in text and kind == "native":
        bad.append("native boot switched modes")
    if "kept native mode" in text and kind == "switch":
        bad.append("fallback boot kept the native mode")
    for s in ("kept firmware mode", "no GOP;", "GOP pixel format not RGBX/BGRX"):
        if s in text:
            bad.append(f"unexpected loader message: {s}")

    consoles = [s for s in lines if s.startswith("Incudela kernel: framebuffer console")]
    want_console = f"Incudela kernel: framebuffer console {w}x{h} (8x16 font)"
    if consoles != [want_console] * generations:
        bad.append(f"expected {generations} kernel console(s) at {w}x{h} with 8x16 font, got {consoles}")

    fb = [s for s in lines if s.startswith("[fb] ")]
    fb_pattern = (
        rf'\[fb\] {w}x{h} row([0-9]+)="fb console: double-buffered {w // 8}x{h // 16} cells, .*back == front.*" '
        rf'{w}x{h} row([0-9]+)="KERNEL OK"(?: .*)?'
    )
    fm = re.fullmatch(fb_pattern, fb[0]) if len(fb) == 1 else None
    if not fm or int(fm.group(2)) != int(fm.group(1)) + 1:
        bad.append(f"framebuffer text does not match {w}x{h}: {fb}")

    try:
        data = Path(ppm).read_bytes()
        m = re.match(rb"P6\s+([0-9]+)\s+([0-9]+)\s+([0-9]+)\s", data)
        if not m:
            bad.append("invalid PPM screendump")
        else:
            dims = tuple(int(m.group(i)) for i in (1, 2, 3))
            if dims != (w, h, 255) or len(data) - m.end() != w * h * 3:
                bad.append(f"screendump {dims}, {len(data) - m.end()} bytes; expected complete {w}x{h} screendump")
    except OSError as e:
        bad.append(f"cannot read screendump: {e}")
    return bad


def stamp(path):
    try:
        s = path.stat()
        return (s.st_ino, s.st_mtime_ns, s.st_ctime_ns, s.st_size)
    except FileNotFoundError:
        return None


def main():
    a = sys.argv[1:]
    if len(a) == 5 and a[0] == "--check" and a[1] in CONFIG:
        bad = check(a[1], a[2], a[3], int(a[4]))
        for b in bad:
            print(b)
        return 1 if bad else 0
    if len(a) < 7 or a[0] not in CONFIG or "--" not in a:
        print("usage: gop-check.py native|switch HARNESS NAME LOG TIMEOUT MARKERS FBTEXT -- qemu args...", file=sys.stderr)
        return 2

    kind, harness = a[0], a[1:]
    name, log = harness[1], Path(harness[2])
    ppm = Path(os.path.abspath(log)).parent / f"{name}.ppm"
    if kind == "native":
        generations = 2  # efi-loader-gpt runs its default shell and kexec session
    else:
        generations = 1  # bootpol-config-strict skips shell and kexec
    before = [stamp(log), stamp(ppm)]

    p = subprocess.run(harness, stdout=subprocess.PIPE, text=True, errors="replace")
    output = p.stdout.splitlines()
    results = [i for i, s in enumerate(output) if s.startswith(f"PASS os/{name} ") or s == f"PASS os/{name}"
               or s.startswith(f"FAIL os/{name} ") or s == f"FAIL os/{name}"]
    if len(results) != 1:
        sys.stdout.write(p.stdout)
        print(f"FAIL os/{name} (GOP check: expected one harness result, harness rc={p.returncode})")
        return p.returncode or 1

    i = results[0]
    if output[i].startswith(f"PASS os/{name}"):
        bad = check(kind, log, ppm, generations)
        if p.returncode != 0:
            bad.append(f"harness rc={p.returncode}")
        if before[0] == stamp(log) or before[1] == stamp(ppm):
            bad.append("log or screendump was not updated by this boot")
        if bad:
            output[i] = f"FAIL os/{name} (GOP {kind}: {'; '.join(bad)})"
        else:
            w, h = CONFIG[kind]
            output[i] += f" [GOP {kind} {w}x{h}: loader, {generations} kernel console(s), framebuffer]"
    for s in output:
        print(s)
    return p.returncode


if __name__ == "__main__":
    sys.exit(main())
