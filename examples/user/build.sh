#!/bin/sh
# Build the Incudela user programs as static ELF64 executables (ring 3, loaded by the kernel's ELF loader),
# with --fs-ssa (fs-mode register allocation, Phase 12.1 step 3c; SSA, step 4g) and then $CUDC_FLAGS.
set -e
cd "$(dirname "$0")"
B=../../build/user; mkdir -p $B
# Sealing key: an Ed25519 seed generated once per build tree, never committed and never embedded;
# the kernel embeds only the public key (seal.pub)
# the sealer: tools/cudseal.cud (tools/cudseal.py is kept as the reference; tests/cudseal)
S=../../build/cudseal
../../build/cudc ../../tools/cudseal.cud $S.s && ../../build/fas -o $S.o $S.s && ../../build/fld --base 0x100000000000 -o $S $S.o
K=$B/seal.key
[ -s $K ] || head -c 32 /dev/urandom > $K
# a second, unrelated key: cat carries two signatures (seal v3 has room for several)
[ -s $B/seal2.key ] || head -c 32 /dev/urandom > $B/seal2.key
$S --pub $K > $B/seal.pub
for p in hello fault sh cat forktest blkd crash sum bg captest chantest sbtest grtest wxtest capdeny badptr sysfuzz syssoak sysfault kbdd kbdd2 nvmed nvmed2 gfxapp gfxdeny lxfbrun lxevrun deskpad term fstest editor files; do
  ../../build/cudc $p.cud $B/$p.s --fs-ssa $CUDC_FLAGS
  ../../build/fas -o $B/$p.o $B/$p.s
  ../../build/fld -o $B/$p.elf $B/$p.o
  cp $B/$p.elf $B/$p.raw
  x=""; [ $p = cat ] && x="--extra-key $B/seal2.key"
  $S $x $p.cud $B/$p.elf $K ../../tests/unsafe/baseline.txt >/dev/null
done
# seal v3 checks: hello sealed in the old v2 format (still accepted), and two correctly signed v3
# negatives: an unknown signature algorithm ID, a filled (reserved) proof slot
cp $B/hello.raw $B/hellov2.elf; $S --v2 hello.cud $B/hellov2.elf $K ../../tests/unsafe/baseline.txt >/dev/null
cp $B/hello.raw $B/algbad.elf; $S --alg-id 2 hello.cud $B/algbad.elf $K ../../tests/unsafe/baseline.txt >/dev/null
cp $B/hello.raw $B/proofset.elf; $S --proof-byte hello.cud $B/proofset.elf $K ../../tests/unsafe/baseline.txt >/dev/null
# 6.3 negative images: an unsealed copy and a sealed copy with one code byte flipped
cp $B/hello.raw $B/unsealed.elf
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[0x1010]^=1; open(sys.argv[2],'wb').write(d)" $B/hello.elf $B/tampered.elf
# ... and a sealed copy whose manifest claims every capability (signature no longer matches)
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[-384+32]=0x7f; open(sys.argv[2],'wb').write(d)" $B/hello.elf $B/forged.elf
# 6.4: hello re-tagged as a Linux ABI binary (EI_OSABI = 3) and properly sealed: still refused
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" $B/hello.raw $B/linuxabi.elf
$S hello.cud $B/linuxabi.elf $K ../../tests/unsafe/baseline.txt >/dev/null
# 11.1: lxtest, a raw-syscall Linux x86-64 program: tagged EI_OSABI = 3 *before* sealing, so its seal
# covers the tag; the kernel runs it only through a sandboxed launch (sh `run lxtest`, docs/linux-compat.md)
../../build/cudc lxtest.cud $B/lxtest.s --fs-ssa $CUDC_FLAGS
../../build/fas -o $B/lxtest.o $B/lxtest.s
../../build/fld -o $B/lxtest.raw $B/lxtest.o
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" $B/lxtest.raw $B/lxtest.elf
$S lxtest.cud $B/lxtest.elf $K ../../tests/unsafe/baseline.txt >/dev/null
# 11.1b: lxthreads (clone threads, futex, TLS), built and tagged the same way
../../build/cudc lxthreads.cud $B/lxthreads.s --fs-ssa $CUDC_FLAGS
../../build/fas -o $B/lxthreads.o $B/lxthreads.s
../../build/fld -o $B/lxthreads.raw $B/lxthreads.o
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" $B/lxthreads.raw $B/lxthreads.elf
$S lxthreads.cud $B/lxthreads.elf $K ../../tests/unsafe/baseline.txt >/dev/null
# 11.1c: lxfs (openat, fstat, getdents64), built and tagged the same way
../../build/cudc lxfs.cud $B/lxfs.s --fs-ssa $CUDC_FLAGS
../../build/fas -o $B/lxfs.o $B/lxfs.s
../../build/fld -o $B/lxfs.raw $B/lxfs.o
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" $B/lxfs.raw $B/lxfs.elf
$S lxfs.cud $B/lxfs.elf $K ../../tests/unsafe/baseline.txt >/dev/null
# 11.1d: lxexec (execve, execveat), built and tagged the same way
../../build/cudc lxexec.cud $B/lxexec.s --fs-ssa $CUDC_FLAGS
../../build/fas -o $B/lxexec.o $B/lxexec.s
../../build/fld -o $B/lxexec.raw $B/lxexec.o
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" $B/lxexec.raw $B/lxexec.elf
$S lxexec.cud $B/lxexec.elf $K ../../tests/unsafe/baseline.txt >/dev/null
# 11.1d: lxsig part 2 (signals), built and tagged the same way
../../build/cudc lxsig.cud $B/lxsig.s --fs-ssa $CUDC_FLAGS
../../build/fas -o $B/lxsig.o $B/lxsig.s
../../build/fld -o $B/lxsig.raw $B/lxsig.o
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" $B/lxsig.raw $B/lxsig.elf
$S lxsig.cud $B/lxsig.elf $K ../../tests/unsafe/baseline.txt >/dev/null
# item 9: lxipc (pipe, later fork and file-backed mmap), built and tagged the same way
../../build/cudc lxipc.cud $B/lxipc.s --fs-ssa $CUDC_FLAGS
../../build/fas -o $B/lxipc.o $B/lxipc.s
../../build/fld -o $B/lxipc.raw $B/lxipc.o
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" $B/lxipc.raw $B/lxipc.elf
$S lxipc.cud $B/lxipc.elf $K ../../tests/unsafe/baseline.txt >/dev/null
# item 9: lxwrite (writable files on /data), built and tagged the same way
../../build/cudc lxwrite.cud $B/lxwrite.s --fs-ssa $CUDC_FLAGS
../../build/fas -o $B/lxwrite.o $B/lxwrite.s
../../build/fld -o $B/lxwrite.raw $B/lxwrite.o
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" $B/lxwrite.raw $B/lxwrite.elf
$S lxwrite.cud $B/lxwrite.elf $K ../../tests/unsafe/baseline.txt >/dev/null
# item 9 batch 4: lxproc (newfstatat, readlink, read-only /proc), built and tagged the same way
../../build/cudc lxproc.cud $B/lxproc.s --fs-ssa $CUDC_FLAGS
../../build/fas -o $B/lxproc.o $B/lxproc.s
../../build/fld -o $B/lxproc.raw $B/lxproc.o
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" $B/lxproc.raw $B/lxproc.elf
$S lxproc.cud $B/lxproc.elf $K ../../tests/unsafe/baseline.txt >/dev/null
# L1: lxevdev (evdev ioctls, poll/select/epoll, focused keyboard/mouse), tagged and sealed like lxtest
../../build/cudc lxevdev.cud $B/lxevdev.s --fs-ssa $CUDC_FLAGS
../../build/fas -o $B/lxevdev.o $B/lxevdev.s
../../build/fld -o $B/lxevdev.raw $B/lxevdev.o
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" $B/lxevdev.raw $B/lxevdev.elf
$S lxevdev.cud $B/lxevdev.elf $K ../../tests/unsafe/baseline.txt >/dev/null
# OSABI 0 Linux detection: a tiny static musl-shaped ELF (EI_OSABI = 0, PT_GNU_RELRO, exit 0),
# sealed --foreign. The kernel must treat it as Linux (reason 6 from a plain exec; `run osabi0`
# exits 0 in the sandbox). Incudela fld images are also OSABI 0 but have no GNU_RELRO.
python3 -c "
import struct,sys
eh=bytearray(64)
eh[0:4]=b'\x7fELF'; eh[4]=2; eh[5]=1; eh[6]=1; eh[7]=0
struct.pack_into('<HHIQQQ', eh, 16, 2, 62, 1, 0x401000, 64, 0)
struct.pack_into('<IHHHHHH', eh, 48, 0, 64, 56, 3, 0, 0, 0)
def ph(t,f,o,v,z,m,a):
    return struct.pack('<IIQQQQQQ', t,f,o,v,v,z,m,a)
d=bytes(eh)+ph(1,4,0,0x400000,0xE8,0xE8,0x1000)+ph(1,5,0x1000,0x401000,10,10,0x1000)+ph(0x6474e552,4,0,0x400000,0xE8,0xE8,1)
open(sys.argv[1],'wb').write(d+bytes(0x1000-0xE8)+bytes([0x48,0x31,0xff,0xb8,0x3c,0,0,0,0x0f,0x05]))
" $B/osabi0.elf
$S --foreign $B/osabi0.elf $K >/dev/null
# 11.1e: BusyBox from verified source (tools/busybox), only when the source tarballs are on the box
if [ -f ${BB_SRC:-/workspace/bb}/busybox-1.38.0.tar.bz2 ]; then
    sh ../../tools/busybox/build.sh $B/busybox.elf $K
    # next-0247/0248 (shared libraries, slices 1 & 2): lxpie, lxdyn, lxinterp, lxdyntest, lxwx
    sh ../../tools/lxpie/build.sh $B/lxpie.elf $K $B/lxdyn.elf $B/lxinterp.elf $B/lxdyntest.elf $B/lxwx.elf
    # next-0249 (shared libraries, slice 3): pinned glibc 2.41 ld.so + libc and the dynamically linked
    # lxglibc, only when the pinned glibc tarball is on the box (tools/glibc/dyn.sh)
    sh ../../tools/glibc/dyn.sh $B $K
fi
