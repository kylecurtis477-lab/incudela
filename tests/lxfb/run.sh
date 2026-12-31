#!/bin/bash
# tests/lxfb/run.sh (graphics-0258): host-only checks for the Linux /dev/fb0 device (examples/kernel/lxfb.cudi) and
# its glibc client (tools/glibc/lxfb.c). The boot checks are in tests/os/run.sh (run lxfb / run lxfbdeny) and
# tests/os/desktop.sh (the surface on screen). No QEMU here.
#   abi            the kernel's fbdev ioctl numbers and struct offsets match the host's <linux/fb.h>: the ioctl
#                  requests, fb_var_screeninfo (160 bytes) and fb_fix_screeninfo (80 bytes) fields the kernel fills
#   client-host    lxfb.c builds with -Wall -Wextra -Werror against the pinned glibc 2.41 and its host mode passes
#   wx             mmap of the device refuses PROT_EXEC before anything else, and no kernel page is mapped to user
#                  space (lxfb_mmap maps only fresh anonymous pages through sys_mmap / lx_map_fixed)
#   grant          the Linux open needs a held F_FB handle with the requested rights and goes through gr_use;
#                  sh run_app turns a manifest "dev PATH" line into a READ|WRITE|DUP handle
#   present-hooks  munmap / MAP_FIXED (lx_smap_drop_va) and exec / exit (lx_smap_sync_pid) present the shadows
cd "$(dirname "$0")/../.."
fail=0
ok() { echo "PASS lxfb-$1"; }
bad() { echo "FAIL lxfb-$1: $2"; fail=1; }
K=examples/kernel/lxfb.cudi
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
cat > $T/abi.c <<'C'
#include <linux/fb.h>
#include <sys/ioctl.h>
#include <stddef.h>
#include <stdio.h>
#define O(t, f) printf(#t "." #f " %zu\n", offsetof(struct t, f))
int main(void) {
    printf("FBIOGET_VSCREENINFO 0x%x\nFBIOPUT_VSCREENINFO 0x%x\nFBIOGET_FSCREENINFO 0x%x\nFBIOPAN_DISPLAY 0x%x\n",
           FBIOGET_VSCREENINFO, FBIOPUT_VSCREENINFO, FBIOGET_FSCREENINFO, FBIOPAN_DISPLAY);
    printf("FBIOBLANK 0x%x\nFBIO_WAITFORVSYNC 0x%lx\nFBIOGETCMAP 0x%x\nFBIOPUTCMAP 0x%x\n", FBIOBLANK,
           (unsigned long)FBIO_WAITFORVSYNC, FBIOGETCMAP, FBIOPUTCMAP);
    printf("var %zu\nfix %zu\n", sizeof(struct fb_var_screeninfo), sizeof(struct fb_fix_screeninfo));
    O(fb_var_screeninfo, xres); O(fb_var_screeninfo, yres); O(fb_var_screeninfo, xres_virtual);
    O(fb_var_screeninfo, yres_virtual); O(fb_var_screeninfo, xoffset); O(fb_var_screeninfo, yoffset);
    O(fb_var_screeninfo, bits_per_pixel); O(fb_var_screeninfo, red); O(fb_var_screeninfo, green);
    O(fb_var_screeninfo, blue); O(fb_var_screeninfo, height); O(fb_var_screeninfo, width);
    O(fb_fix_screeninfo, id); O(fb_fix_screeninfo, smem_start); O(fb_fix_screeninfo, smem_len);
    O(fb_fix_screeninfo, type); O(fb_fix_screeninfo, visual); O(fb_fix_screeninfo, line_length);
    printf("FB_VISUAL_TRUECOLOR %d\nFB_TYPE_PACKED_PIXELS %d\n", FB_VISUAL_TRUECOLOR, FB_TYPE_PACKED_PIXELS);
    return 0;
}
C
if cc -O2 -Wall -Werror -o $T/abi $T/abi.c && $T/abi > $T/abi.txt; then
  # what lxfb.cudi uses: u32 indices of fb_var_screeninfo (byte offset / 4) and byte offsets of fb_fix_screeninfo
  want="FBIOGET_VSCREENINFO 0x4600
FBIOPUT_VSCREENINFO 0x4601
FBIOGET_FSCREENINFO 0x4602
FBIOPAN_DISPLAY 0x4606
FBIOBLANK 0x4611
FBIO_WAITFORVSYNC 0x40044620
FBIOGETCMAP 0x4604
FBIOPUTCMAP 0x4605
var 160
fix 80
fb_var_screeninfo.xres 0
fb_var_screeninfo.yres 4
fb_var_screeninfo.xres_virtual 8
fb_var_screeninfo.yres_virtual 12
fb_var_screeninfo.xoffset 16
fb_var_screeninfo.yoffset 20
fb_var_screeninfo.bits_per_pixel 24
fb_var_screeninfo.red 32
fb_var_screeninfo.green 44
fb_var_screeninfo.blue 56
fb_var_screeninfo.height 88
fb_var_screeninfo.width 92
fb_fix_screeninfo.id 0
fb_fix_screeninfo.smem_start 16
fb_fix_screeninfo.smem_len 24
fb_fix_screeninfo.type 28
fb_fix_screeninfo.visual 36
fb_fix_screeninfo.line_length 48
FB_VISUAL_TRUECOLOR 2
FB_TYPE_PACKED_PIXELS 0"
  if [ "$want" != "$(cat $T/abi.txt)" ]; then
    bad abi "host <linux/fb.h> differs: $(diff <(echo "$want") $T/abi.txt | tr '\n' ' ')"
  elif ! python3 - $K <<'PY'
import re, sys
s = open(sys.argv[1]).read()
need = ["req == 0x4600 or req == 0x4601 or req == 0x4606", "req == 0x4602", "req == 0x40044620", "req == 0x4611",
        "req == 0x4604 or req == 0x4605", "user_ptr_ok(arg, 160)", "user_ptr_ok(arg, 80)",
        "v[0] = u32(LXFB_W)", "v[1] = u32(LXFB_H)", "v[2] = u32(LXFB_W)", "v[3] = u32(LXFB_H)", "v[6] = u32(32)",
        "v[8] = u32(16)", "v[9] = u32(8)", "v[11] = u32(8)", "v[12] = u32(8)", "v[15] = u32(8)",
        "v[22] = u32(0xFFFFFFFF)", "v[23] = u32(0xFFFFFFFF)", "v[4] != u32(0) or v[5] != u32(0)",
        "lx_le(b[:], 24, LXFB_LEN, 4)", "lx_le(b[:], 36, 2, 4)", "lx_le(b[:], 48, LXFB_LINE, 4)",
        "LXFB_LINE = 1280", "LXFB_LEN = 307200"]
miss = [n for n in need if n not in s]
if miss:
    sys.exit("missing: " + "; ".join(miss))
PY
  then bad abi "kernel source"; else ok "abi (ioctl numbers, fb_var_screeninfo 160 / fb_fix_screeninfo 80 offsets)"; fi
else
  bad abi "host <linux/fb.h> probe did not build"
fi
C=${GLIBC_CACHE:-/workspace/glibc-stage/cache}
CRT=/usr/lib/x86_64-linux-gnu
if [ -f "$C/libc.so" ] && [ -f "$C/ld.so" ]; then
  if cc -fPIE -O2 -Wall -Wextra -Werror -c tools/glibc/lxfb.c -o $T/lxfb.o && ln -s "$C/libc.so" $T/libc.so.6 \
     && gcc -pie -nostdlib -Wl,--build-id=none -o $T/lxfb "$CRT/Scrt1.o" "$CRT/crti.o" $T/lxfb.o \
          -Wl,--dynamic-linker,"$C/ld.so" $T/libc.so.6 "$CRT/crtn.o" \
     && out=$(timeout 30 "$C/ld.so" --library-path $T $T/lxfb host) && [ "$out" = "lxfb: PASS (2 checks, host)" ]; then
    ok "client-host ($out)"
  else
    bad client-host "${out:-build failed}"
  fi
else
  bad client-host "pinned glibc cache $C missing"
fi
python3 - $K <<'PY' && ok "wx (PROT_EXEC refused first, only sys_mmap / lx_map_fixed pages mapped)" || bad wx "lxfb_mmap"
import re, sys
s = open(sys.argv[1]).read()
f = s[s.index("def lxfb_mmap("):s.index("def lxfb_var(")]
body = [l.strip() for l in f.splitlines()[1:] if l.strip() and not l.strip().startswith("#")]
assert body[0] == "p = cur_proc()" and body[1] == "if (prot & 4) != 0:" and body[2] == "return EACCES", body[:3]
assert "map_page" not in f and "user_map" not in f and "@unsafe" not in s
assert "va = lx_map_fixed(a, n)" in f and "va = sys_mmap(n)" in f
PY
python3 - $K examples/user/sh.cud examples/kernel/linux.cudi <<'PY' && ok "grant (held F_FB handle with the rights asked, gr_use; sh dev lines)" || bad grant "open path"
import sys
s = open(sys.argv[1]).read()
f = s[s.index("def lxfb_lx_open("):s.index("def lxfb_store(")]
assert "d.type == F_FB and (p.fdr[i] & want) == want" in f and 'gr_use(d.gid, "open")' in f
assert 'cap_deny(p, "open", addr(path[0]))' in f and f.rstrip().endswith("return EACCES")
sh = open(sys.argv[2]).read()
assert "mf[i] == 100 and mf[i + 1] == 101 and mf[i + 2] == 118 and mf[i + 3] == 32" in sh
assert "r = CAP_READ | CAP_WRITE | CAP_DUP" in sh
lx = open(sys.argv[3]).read()
o = lx[lx.index("def lx_openat("):]
assert o.index("lxfb_lx_open(upath, flags)") < o.index("lx_open_write(")
PY
python3 - examples/kernel/proc.cudi <<'PY' && ok "present-hooks (munmap / MAP_FIXED, exec / exit)" || bad present-hooks "proc.cudi"
import sys
s = open(sys.argv[1]).read()
d = s[s.index("def lx_smap_drop_va("):]
assert d.splitlines()[1].strip().startswith("lxfb_drop_va(pid, va, length)")
y = s[s.index("def lx_smap_sync_pid("):]
assert y.splitlines()[1].strip().startswith("lxfb_sync_pid(pid)")
PY
exit $fail
