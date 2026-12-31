#!/bin/bash
# tests/lxshm/run.sh (linux-shm-0259): host-only checks for Linux shared memory (examples/kernel/lxshm.cudi) and its
# glibc client (tools/glibc/lxshm.c). The boot checks are in tests/os/run.sh (run lxshm / run lxshmdeny and the
# kernel's "lxshm: memfd NAME freed" lines). No QEMU here.
#   abi            syscall numbers (memfd_create 319, ftruncate 77), MFD_* flags, F_ADD_SEALS / F_GET_SEALS and the F_SEAL_*
#                  bits in the kernel match the host's <sys/syscall.h>, <linux/memfd.h> and <linux/fcntl.h>
#   client-host    lxshm.c builds with -Wall -Wextra -Werror against the pinned glibc 2.41 and its host mode passes on
#                  this Linux host (the same sequence of memfd, mmap, fork, SCM_RIGHTS, exec and seal checks)
#   wx             mmap of a memfd refuses PROT_EXEC before anything else, MFD_EXEC is EACCES, shared pages never get
#                  PTE_ROFILE (so mprotect never makes them executable), PTE_SHMRO maps stay read-only, no unsafe code
#   grant          memfd_create needs a held F_SHMG (/dev/shm) handle with READ|WRITE and gr_use, else a sandbox denial;
#                  sys_open("/dev/shm") makes that grant for a launcher; sh run_app turns "dev PATH" lines into handles
#   rights         mmap needs READ, a shared writable map WRITE; ftruncate, write and F_ADD_SEALS need WRITE
#   lifetime       fork shares shared pages (clone_tbl -> lxshm_pte_dup), munmap / MAP_FIXED / exec / exit drop them
#                  (user_unmap -> lxshm_unmap_pte, as_free_level -> lxshm_frame_release), file_put drops the File, and
#                  map_page / lx_set_prot keep the PTE bits; the frames are freed only when files and maps are both 0
#   pte-bits       PTE_SHM_MASK (bits 52-56) and PTE_SHMRO (bit 57) do not overlap the address, NX or other software bits
cd "$(dirname "$0")/../.."
fail=0
ok() { echo "PASS lxshm-$1"; }
bad() { echo "FAIL lxshm-$1: $2"; fail=1; }
K=examples/kernel/lxshm.cudi
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
cat > $T/abi.c <<'C'
#define _GNU_SOURCE
#include <fcntl.h>
#include <linux/memfd.h>
#include <stdio.h>
#include <sys/syscall.h>
#ifndef MFD_EXEC
#define MFD_EXEC 0x10U
#define MFD_NOEXEC_SEAL 0x8U
#endif
#ifndef F_SEAL_FUTURE_WRITE
#define F_SEAL_FUTURE_WRITE 0x10
#endif
#ifndef F_SEAL_EXEC
#define F_SEAL_EXEC 0x20
#endif
int main(void) {
    printf("memfd_create %d\nftruncate %d\n", SYS_memfd_create, SYS_ftruncate);
    printf("MFD_CLOEXEC = %u\nMFD_ALLOW_SEALING = %u\nMFD_HUGETLB = %u\nMFD_NOEXEC_SEAL = %u\nMFD_EXEC = 0x%x\n",
           MFD_CLOEXEC, MFD_ALLOW_SEALING, MFD_HUGETLB, MFD_NOEXEC_SEAL, MFD_EXEC);
    printf("F_SEAL_SEAL = %d\nF_SEAL_SHRINK = %d\nF_SEAL_GROW = %d\nF_SEAL_WRITE = %d\nF_SEAL_FUTURE_WRITE = 0x%x\nF_SEAL_EXEC = 0x%x\n",
           F_SEAL_SEAL, F_SEAL_SHRINK, F_SEAL_GROW, F_SEAL_WRITE, F_SEAL_FUTURE_WRITE, F_SEAL_EXEC);
    printf("F_ADD_SEALS = %d\nF_GET_SEALS = %d\n", F_ADD_SEALS, F_GET_SEALS);
    return 0;
}
C
if cc -O2 -Wall -Werror -o $T/abi $T/abi.c && $T/abi > $T/abi.txt; then
  if python3 - $K examples/kernel/linux.cudi $T/abi.txt <<'PY'
import sys
k = open(sys.argv[1]).read()
lx = open(sys.argv[2]).read()
miss = []
for l in open(sys.argv[3]).read().splitlines():
    if l.startswith("memfd_create "):
        if "if nr == %s:\n        return lx_memfd_create(a, b)" % l.split()[1] not in lx:
            miss.append(l)
    elif l.startswith("ftruncate "):
        if "elif nr == %s:\n            r = lx_ftruncate(a, b)" % l.split()[1] not in lx:
            miss.append(l)
    elif l + "\n" not in k:
        miss.append(l)
if miss:
    sys.exit("differs: " + "; ".join(miss))
PY
  then ok "abi (syscalls 319 / 77, MFD_* flags, F_ADD_SEALS / F_GET_SEALS, F_SEAL_* bits)"; else bad abi "kernel constants"; fi
else
  bad abi "host header probe did not build"
fi
C=${GLIBC_CACHE:-/workspace/glibc-stage/cache}
CRT=/usr/lib/x86_64-linux-gnu
if [ -f "$C/libc.so" ] && [ -f "$C/ld.so" ]; then
  if cc -fPIE -O2 -Wall -Wextra -Werror -c tools/glibc/lxshm.c -o $T/lxshm.o && ln -s "$C/libc.so" $T/libc.so.6 \
     && gcc -pie -nostdlib -Wl,--build-id=none -o $T/lxshm "$CRT/Scrt1.o" "$CRT/crti.o" $T/lxshm.o \
          -Wl,--dynamic-linker,"$C/ld.so" $T/libc.so.6 "$CRT/crtn.o" \
     && out=$(timeout 60 "$C/ld.so" --library-path $T $T/lxshm host $T/lxshm $T | tail -1) && [ "$out" = "lxshm: PASS (61 checks, host)" ]; then
    ok "client-host ($out)"
  else
    bad client-host "${out:-build failed}"
  fi
else
  bad client-host "pinned glibc cache $C missing"
fi
python3 - $K examples/kernel/linux.cudi <<'PY' && ok "wx (PROT_EXEC refused first, MFD_EXEC EACCES, no PTE_ROFILE on shared pages, PTE_SHMRO kept read-only)" || bad wx "lxshm_mmap / lx_mprotect"
import sys
s = open(sys.argv[1]).read()
lx = open(sys.argv[2]).read()
f = s[s.index("def lxshm_mmap("):]
body = [l.strip() for l in f.splitlines()[1:] if l.strip() and not l.strip().startswith("#")]
assert body[0] == "p = cur_proc()" and body[1] == "if (prot & 4) != 0:" and body[2] == "return EACCES", body[:3]
m = s[s.index("def lx_memfd_create("):s.index("def lxshm_resize(")]
assert "if (flags & MFD_EXEC) != 0:\n        return EACCES" in m
assert "PTE_ROFILE" not in s.split("No unsafe code is added here.")[1] and "@unsafe" not in s
mp = lx[lx.index("def lx_mprotect("):lx.index("def lx_map_fixed(")]
assert "if (prot & 6) == 6:\n        return EACCES" in mp
assert "if (prot & 4) != 0 and (v & PTE_ROFILE) == 0:\n            return EACCES" in mp
assert "if (prot & 2) != 0 and (v & PTE_SHMRO) != 0:\n            return EACCES" in mp
PY
python3 - $K examples/user/sh.cud examples/kernel/proc.cudi <<'PY' && ok "grant (held F_SHMG handle with READ|WRITE, gr_use, sandbox denial; sys_open /dev/shm; sh dev lines)" || bad grant "memfd_create"
import sys
s = open(sys.argv[1]).read()
m = s[s.index("def lx_memfd_create("):s.index("def lxshm_resize(")]
assert "want: u64 = CAP_READ | CAP_WRITE" in m
assert "d.type == F_SHMG and (p.fdr[i] & want) == want" in m and 'gr_use(d.gid, "memfd_create")' in m
assert 'cap_deny(p, "memfd_create", "/dev/shm")' in m
assert m.index("cap_deny(") < m.index("lxshm_new(")  # no object before the grant check
sh = open(sys.argv[2]).read()
assert "mf[i] == 100 and mf[i + 1] == 101 and mf[i + 2] == 118 and mf[i + 3] == 32" in sh
p = open(sys.argv[3]).read()
o = p[p.index("def sys_open("):]
o = o[:o.index("\ndef ")]
assert o.index("if root_cap(p) == 0:") < o.index("lxshm_grant_install(p, p.fdr[CAP_ROOT_FD])")
PY
python3 - $K examples/kernel/linux.cudi examples/kernel/proc.cudi <<'PY' && ok "rights (mmap READ, shared write WRITE, ftruncate / write / F_ADD_SEALS WRITE)" || bad rights "checks"
import sys
s = open(sys.argv[1]).read()
f = s[s.index("def lxshm_mmap("):]
assert "if (p.fdr[fd] & CAP_READ) == 0:\n        return EACCES" in f
assert "if (p.fdr[fd] & CAP_WRITE) == 0:\n        ro = 1" in f and "if sh == 1 and (prot & 2) != 0 and ro != 0:\n        return EACCES" in f
t = s[s.index("def lx_ftruncate("):s.index("def lxshm_size_of(")]
assert "if (p.fdr[fd] & CAP_WRITE) == 0:\n        return EPERM" in t
c = s[s.index("def lxshm_fcntl("):s.index("def lxshm_va(")]
assert "if (cur_proc().fdr[fd] & CAP_WRITE) == 0:\n        return EPERM" in c
p = open(sys.argv[3]).read()
w = p[p.index("def sys_write("):p.index("def sys_getdents(")]
assert w.index("CAP_WRITE) == 0") < w.index("lxshm_fd_rw(fl, ubuf, n, 1)")
r = p[p.index("def sys_read("):p.index("def sys_write(")]
assert r.index("CAP_READ) == 0") < r.index("lxshm_fd_rw(fl, ubuf, n, 0)")
PY
python3 - $K examples/kernel/proc.cudi examples/kernel/user.cudi examples/kernel/mm.cudi examples/kernel/linux.cudi <<'PY' && ok "lifetime (fork shares, munmap / MAP_FIXED / exec / exit drop, file_put, PTE bits kept, freed at files 0 and maps 0)" || bad lifetime "hooks"
import sys
s, p, u, mm, lx = [open(a).read() for a in sys.argv[1:6]]
c = p[p.index("def clone_tbl("):p.index("def as_clone(")]
assert "nv = lxshm_pte_dup(v)" in c and "if nv == 0:" in c and "vstore64(p2v(nt) + i * 8, nv)" in c
un = p[p.index("def user_unmap("):p.index("def page_up(")]
assert un.index("if lxshm_unmap_pte(pml4, va, v) != 0:") < un.index("lx_tlb_unmap(")
fp = p[p.index("def file_put("):p.index("def file_sock_peek(")]
assert "if f.type == F_MEMFD:\n            lxshm_file_close(f.clu)" in fp
af = u[u.index("def as_free_level("):u.index("def as_free(")]
assert "lxshm_frame_release(v)" in af and "frame_free(v & ADDR_MASK)" not in af
mp = mm[mm.index("def map_page("):mm.index("def map_2m(")]
assert "entry = PTE_NONE | PTE_NX | (flags & (PTE_ROFILE | PTE_SHM_MASK | PTE_SHMRO))" in mp
sp = lx[lx.index("def lx_set_prot("):lx.index("def lx_mprotect(")]
assert "map_page(pml4, va + i, pa, nf | (v & (PTE_SHM_MASK | PTE_SHMRO)))" in sp
d = s[s.index("def lxshm_dead_l("):s.index("def lxshm_file_close(")]
assert "lxshm_st[i] == 1 and lxshm_nfile[i] == 0 and lxshm_nmap[i] == 0" in d
for fn in ["def lxshm_file_close(", "def lxshm_map_put("]:
    b = s[s.index(fn):]
    b = b[:b.index("\ndef ")]
    assert b.index("lxshm_dead_l(i)") < b.index("lxshm_destroy(i)")
assert s.count("lxshm_destroy(i)") == 2
PY
python3 - examples/kernel/mm.cudi <<'PY' && ok "pte-bits (bits 52-56 object index, bit 57 read-only; no overlap)" || bad pte-bits "mm.cudi"
import re, sys
s = open(sys.argv[1]).read()
v = {n: int(x, 16) for n, x in re.findall(r"^(PTE_[A-Z_]+|ADDR_MASK) = (0x[0-9A-Fa-f]+)", s, re.M)}
v.update({n: int(x) for n, x in re.findall(r"^(PTE_[A-Z_]+) = ([0-9]+)\b", s, re.M)})
assert v["PTE_SHM_MASK"] == 0x1F << 52 and v["PTE_SHMRO"] == 1 << 57
for n, o in v.items():
    if n not in ("PTE_SHM_MASK", "PTE_SHMRO"):
        assert o & (v["PTE_SHM_MASK"] | v["PTE_SHMRO"]) == 0, n
PY
exit $fail
