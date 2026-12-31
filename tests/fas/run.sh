#!/bin/bash
# tests/fas/run.sh: tools/fas.cud (built-in x86-64 assembler) must produce .o files
# byte-identical to GNU as for compiler output (every tests/*.cud, the compiler itself,
# fas itself) and for the kernel / EFI / module / user asm in build/ (when present), plus the network peers of
# tests/os/lxtcp.sh, which it compiles itself so they are compared in every run (fas-peers-0259).
cd "$(dirname "$0")/../.." || exit 1
FC=build/cudc; T=$(mktemp -d); fail=0
./cuditor tools/fas.cud -o build/fas >/dev/null || { echo "FAIL fas-build"; exit 1; }
chk() { # name file [as-flags]
  local n=$1 f=$2; shift 2
  # Snapshot the source so as and fas always see the same bytes. A concurrent rewrite
  # of $f (non-atomic write_file elsewhere, or a leftover build) between the two
  # assemblers was a false FAIL (inv192 O2: fas build/user/bg.s).
  cp "$f" "$T/in.s" || { echo "FAIL fas $n (cannot read $f)"; fail=1; return; }
  as "$@" -o $T/g.o "$T/in.s" 2>/dev/null || { echo "SKIP fas $n (as failed)"; return; }
  rm -f $T/f.o
  timeout 120 build/fas "$@" -o $T/f.o "$T/in.s" >$T/fas.out 2>$T/fas.err
  rc=$?
  if [ $rc -eq 0 ] && [ -f $T/f.o ] && cmp -s $T/g.o $T/f.o; then
    echo "PASS fas $n"
  else
    gb=$(wc -c < $T/g.o 2>/dev/null || echo missing)
    fb=$(wc -c < $T/f.o 2>/dev/null || echo missing)
    echo "FAIL fas $n (fas_rc=$rc gas_bytes=$gb fas_bytes=$fb)"
    if [ -s $T/fas.err ]; then sed -n '1,5p' $T/fas.err; fi
    fail=1
  fi
}
bad=0
for t in tests/*.cud tests/runtime/*.cud; do
  case "$t" in tests/mod_*) continue;; esac
  $FC "$t" $T/t.s $CUDC_FLAGS >/dev/null 2>&1 || continue
  as -o $T/g.o $T/t.s && build/fas -o $T/f.o $T/t.s >/dev/null 2>&1 && cmp -s $T/g.o $T/f.o || { echo "  differs: $t"; bad=1; }
done
[ $bad = 0 ] && echo "PASS fas tests-corpus" || { echo "FAIL fas tests-corpus"; fail=1; }
$FC selfhost/compiler.cud $T/c.s $CUDC_FLAGS >/dev/null 2>&1 && chk compiler $T/c.s
$FC tools/fas.cud $T/a.s $CUDC_FLAGS >/dev/null 2>&1 && chk self $T/a.s
# fas-peers-0259: the network peers (tests/os/*peer.cud) are compiled here exactly as tests/os/lxtcp.sh compiles
# them (build/cudc, no CUDC_FLAGS) and always checked, so a run whose OS tests have not yet written build/os/*peer.s
# still compares all of them (gate-0255 and gate-0258 o2 missed 11 comparisons). A build/os copy byte-identical to
# the fresh file is the same input and is not compared twice; a copy that differs is compared too, under its own name.
mkdir -p $T/peer
for src in tests/os/*peer.cud; do
  n=$(basename "$src" .cud)
  if $FC "$src" $T/peer/$n.s >/dev/null 2>&1; then
    chk "build/os/$n.s" $T/peer/$n.s -I build/user
  else
    echo "FAIL fas build/os/$n.s (cudc failed on $src)"; fail=1
  fi
done
for f in build/user/*.s build/efi/*.s build/modules/*.s build/os/*.s build/kernel*.s; do
  [ -f "$f" ] || continue
  case "$f" in
    build/os/*peer.s)
      n=$(basename "$f" .s)
      if [ -f $T/peer/$n.s ]; then
        cmp -s "$f" $T/peer/$n.s && continue
        chk "$f (build/os copy)" "$f" -I build/user; continue
      fi;;
  esac
  chk "$f" "$f" -I build/user
done
printf 'mov $-9223372036854775808, %%rax\n.bss\n.space 2147483648\n' > $T/e.s; chk edge $T/e.s
# missing input: clean "fas: cannot read PATH" on stderr, exit 1, no output file
build/fas -o $T/m.o $T/no_such.s >$T/mo 2>$T/me; rc=$?
[ $rc = 1 ] && [ "$(cat $T/me)" = "fas: cannot read $T/no_such.s" ] && [ ! -s $T/mo ] && [ ! -e $T/m.o ] && echo "PASS fas missing-input" || { echo "FAIL fas missing-input (rc=$rc)"; fail=1; }
rm -rf $T; exit $fail
