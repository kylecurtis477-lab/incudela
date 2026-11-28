#!/bin/bash
# Phase 7.2 tools/fld: images linked by fld must load the same bytes at the same addresses as GNU ld's
# (user programs, the compiler, the tests corpus, and the kernel against examples/kernel/linker.ld +
# tools/krel.cud, the reference layout); the PE32+ loader is checked structurally by tests/fld/pecheck.cud
# (it boots in tests/os);
# link errors are diagnosed. GNU ld is only the reference here: no build step uses it past the seed.
cd "$(dirname "$0")/../.."
T=$(mktemp -d); trap 'rm -rf $T' EXIT
fail=0
FLD=build/fld
build/cudc tests/fld/memimg.cud $T/mi.s && build/fas -o $T/mi.o $T/mi.s && $FLD --base 0x100000000000 -o $T/memimg $T/mi.o || { echo "FAIL fld memimg build"; exit 1; }
same() { # name ref.elf fld.elf
  if $T/memimg "$2" "$3" | grep -q '^SAME'; then echo "PASS fld $1"; else echo "FAIL fld $1"; fail=1; fi
}
command -v ld >/dev/null || { echo "SKIP fld reference comparisons (no GNU ld)"; exit 0; }
# hosted: the compiler itself and every tests/*.cud program
build/fas -o $T/c.o build/stage3.s && ld -Ttext-segment=0x100000000000 -o $T/c.ld $T/c.o && $FLD --base 0x100000000000 -o $T/c.fld $T/c.o && same compiler $T/c.ld $T/c.fld
$T/c.fld selfhost/cudc.cud $T/c.s && cmp -s $T/c.s build/stage3.s && echo "PASS fld compiler-runs" || { echo "FAIL fld compiler-runs"; fail=1; }
bad=0; n=0
for t in tests/*.cud; do
  build/cudc "$t" $T/t.s $CUDC_FLAGS >/dev/null 2>&1 || continue
  build/fas -o $T/t.o $T/t.s && ld -Ttext-segment=0x100000000000 -o $T/t.ld $T/t.o && $FLD --base 0x100000000000 -o $T/t.fld $T/t.o || { echo "  link: $t"; bad=1; continue; }
  $T/memimg $T/t.ld $T/t.fld | grep -q '^SAME' || { echo "  differs: $t"; bad=1; }
  n=$((n+1))
done
[ $bad = 0 ] && echo "PASS fld tests-corpus ($n programs)" || { echo "FAIL fld tests-corpus"; fail=1; }
# freestanding user programs (ring 3)
for o in build/user/*.o; do
  [ -f "$o" ] || continue; p=$(basename ${o%.o})
  ld -static -nostdlib -e _start -z noexecstack -z separate-code -o $T/u.ld $o && $FLD -o $T/u.fld $o && same user/$p $T/u.ld $T/u.fld
done
# kernel: GNU ld with the reference linker script + krel (tools/krel.cud; tests/krel checks it against krel.py)
# two-pass table vs fld --format kernel
build/cudc tools/krel.cud $T/krel.fs.s && build/fas -o $T/krel.fs.o $T/krel.fs.s && build/fld --base 0x100000000000 -o $T/krel $T/krel.fs.o || { echo "FAIL fld krel-build"; fail=1; }
for k in kernel kernel-next; do
  o=build/kernel/$k.o; [ -f $o ] || continue
  ld -n -q -T examples/kernel/linker.ld -o $T/k1.elf $o && $T/krel $T/k1.elf $T/krel.s >/dev/null &&
    as -o $T/krel.o $T/krel.s && ld -n -T examples/kernel/linker.ld -o $T/k.ld $o $T/krel.o &&
    $FLD --format kernel -o $T/k.fld $o && same kernel/$k $T/k.ld $T/k.fld
done
[ -f build/efi/loader.o ] && { $FLD --format pe --subsystem 10 --image-base 0x10000000 -e efi_main -o $T/l.efi build/efi/loader.o && build/cudc tests/fld/pecheck.cud $T/pc.s && build/fas -o $T/pc.o $T/pc.s && $FLD --base 0x100000000000 -o $T/pecheck $T/pc.o && $T/pecheck $T/l.efi || { echo "FAIL fld/pe-structure"; fail=1; }; }
# DATA_SEGMENT_ALIGN: GNU ld uses form 1 (ALIGN(maxpage)+(.&(maxpage-1))) unless
# the form-1 [base, DATA_SEGMENT_END) span would spill into a second common
# page in a way that form 2 (page-aligned RW when maxpage==commonpage) saves
# one; then it switches. A high rodata remainder plus a .bss that crosses the
# page must match ld (form 2); a span that fits in one page must keep form 1.
if command -v as >/dev/null; then
  {
    printf '.globl _start\n.text\n_start: ret\n.section .rodata\n.rept 0xe26\n.byte 1\n.endr\n'
    printf '.section .bss\n.align 8\n.zero 0x6e0\n'
  } > $T/dsa-cross.s
  as -o $T/dsa-cross.o $T/dsa-cross.s && \
    ld -static -nostdlib -e _start -z noexecstack -z separate-code -o $T/dsa-cross.ld $T/dsa-cross.o && \
    $FLD -o $T/dsa-cross.fld $T/dsa-cross.o && same dsa-cross $T/dsa-cross.ld $T/dsa-cross.fld
  {
    printf '.globl _start\n.text\n_start: ret\n.section .rodata\n.rept 0x914\n.byte 1\n.endr\n'
    printf '.section .bss\n.align 8\n.zero 0x6e0\n'
  } > $T/dsa-fit.s
  as -o $T/dsa-fit.o $T/dsa-fit.s && \
    ld -static -nostdlib -e _start -z noexecstack -z separate-code -o $T/dsa-fit.ld $T/dsa-fit.o && \
    $FLD -o $T/dsa-fit.fld $T/dsa-fit.o && same dsa-fit $T/dsa-fit.ld $T/dsa-fit.fld
else
  echo "SKIP fld dsa-cross (no GNU as)"
fi

# diagnostics
printf '.globl _start\n_start: call nowhere\n' > $T/u.s; build/fas -o $T/u.o $T/u.s
$FLD -o $T/u $T/u.o 2>$T/e; [ $? = 1 ] && grep -q "undefined symbol nowhere" $T/e && echo "PASS fld undefined-symbol" || { echo "FAIL fld undefined-symbol"; fail=1; }
printf '.globl _start\n_start: ret\n' > $T/d.s; build/fas -o $T/d.o $T/d.s
$FLD -o $T/d $T/d.o $T/d.o 2>$T/e; [ $? = 1 ] && grep -q "duplicate symbol _start" $T/e && echo "PASS fld duplicate-symbol" || { echo "FAIL fld duplicate-symbol"; fail=1; }
# missing input: clean "fld: cannot read PATH" on stderr, exit 1, no output file (also after a good object)
$FLD -o $T/m $T/no_such.o >$T/mo 2>$T/e; rc=$?
[ $rc = 1 ] && [ "$(cat $T/e)" = "fld: cannot read $T/no_such.o" ] && [ ! -s $T/mo ] && [ ! -e $T/m ] && echo "PASS fld missing-input" || { echo "FAIL fld missing-input (rc=$rc)"; fail=1; }
$FLD -o $T/m $T/d.o $T/no_such.o 2>$T/e; rc=$?
[ $rc = 1 ] && [ "$(cat $T/e)" = "fld: cannot read $T/no_such.o" ] && [ ! -e $T/m ] && echo "PASS fld missing-second-input" || { echo "FAIL fld missing-second-input (rc=$rc)"; fail=1; }
exit $fail
