#!/bin/sh
# tests/user-build: examples/user/build.cud (built to build/user-build; what examples/kernel/build.sh runs)
# must do exactly what examples/user/build.sh (kept as the reference) does: same stdout, stderr and exit code,
# and the same artifact set with identical bytes and modes (sealed programs, seal.pub, the seal / ABI negatives,
# the Linux-ABI test programs). The signing keys are random per build tree, so the Forge run's OUTDIR is seeded
# with build/user's keys (the script only makes a key when it is missing or empty); a fresh-keys case checks the
# generated keys are 32 bytes with the same file set and modes. BusyBox is skipped (BB_SRC=/nonexist) except in
# the bb-branch case, where a fake tarball must fail the SHA-256 pin identically (rc 3) in both.
# Needs build/ (cudc, fas, fld, cudseal): run after build.sh.
cd "$(dirname "$0")/../.." || exit 1
T=$(mktemp -d); trap 'rm -rf $T' EXIT
fail=0
cp -a build/user $T/orig
./cuditor examples/user/build.cud -o build/user-build >/dev/null || { echo "FAIL user-build build"; exit 1; }
./cuditor tools/busybox/build.cud -o build/busybox-build >/dev/null || { echo "FAIL user-build busybox-build"; exit 1; }
man() { (cd $1 && stat -c '%a %n' * && sha256sum *); }
# chk name flags bbsrc nfiles (118 since screen step 5 added gfxapp and gfxdeny, 122 since item 7 added sysfuzz, 126 since item 7 batch 2 added syssoak, 130 since item 7 batch 3 added sysfault, 134 since item 9 added lxipc: .s .o .elf .raw each, 138 since item 9 batch 3 added lxwrite, 142 since item 9 batch 4 added lxproc, 143 since OSABI 0 detection added osabi0.elf, 147 since graphics-0258 added lxfbrun, 151 with pigment)
chk() {
  BB_SRC="$3" CUDC_FLAGS="$2" sh examples/user/build.sh >$T/s.out 2>$T/s.err; rs=$?
  rm -rf $T/sh $T/fg; cp -a build/user $T/sh; mkdir $T/fg; cp -p build/user/seal.key build/user/seal2.key $T/fg/
  (cd / && BB_SRC="$3" CUDC_FLAGS="$2" "$OLDPWD/build/user-build" $T/fg >$T/f.out 2>$T/f.err); rf=$?
  sed "s#$T/fg#OUT#g" $T/f.out >$T/f.o2; sed "s#$PWD/build/user#OUT#g" $T/s.out >$T/s.o2
  man $T/sh >$T/m1; man $T/fg >$T/m2
  if [ $rs = $rf ] && cmp -s $T/s.o2 $T/f.o2 && cmp -s $T/s.err $T/f.err && cmp -s $T/m1 $T/m2 \
     && [ "$(ls $T/fg | wc -l)" = $4 ]; then echo "PASS user-build/$1"; else echo "FAIL user-build/$1 (rc $rs/$rf)"; diff $T/m1 $T/m2 | head -5; fail=1; fi
}
# BusyBox and the lxpie/lxdyn images built from its musl exist only when the tarball does (BB_SRC is /nonexist here), so
# a build/user left by a full build must not leak them into the shell reference (next-0247 slice 1)
rm -rf build/user/busybox.elf build/user/lxpie.elf build/user/lxdyn.elf build/user/lxinterp.elf build/user/lxdyntest.elf build/user/lxwx.elf build/user/lxglibc.elf build/user/lxglibapp.elf build/user/lxdynapps.elf build/user/lxpthread.elf build/user/lxfb.elf build/user/busybox-dyn.elf build/user/ld-linux-x86-64.so.2 build/user/libc.so.6 build/user/libfcodec.so
chk default "" /nonexist 151
chk O0 "-O0" /nonexist 151
mkdir $T/bb; echo fake > $T/bb/busybox-1.38.0.tar.bz2
chk bb-branch "" $T/bb 151
# fresh keys: generated, 32 bytes, and the same names and modes as the shell build
rm -rf $T/fk; (cd / && BB_SRC=/nonexist "$OLDPWD/build/user-build" $T/fk >/dev/null 2>&1); rf=$?
if [ $rf = 0 ] && [ "$(stat -c %s $T/fk/seal.key $T/fk/seal2.key)" = "32
32" ] && [ "$(cd $T/fk && stat -c '%a %n' *)" = "$(cd $T/sh && stat -c '%a %n' *)" ] && ! cmp -s $T/fk/seal.key build/user/seal.key
then echo "PASS user-build/fresh-keys"; else echo "FAIL user-build/fresh-keys"; fail=1; fi
rm -rf build/user && cp -a $T/orig build/user
exit $fail
