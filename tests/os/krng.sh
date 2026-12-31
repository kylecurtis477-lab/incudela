#!/bin/bash
# tests/os/krng.sh: kernel RNG boot tests (examples/kernel/krng.cudi). Boots run serially.
#   kernel-rng-no-entropy     a CPU without RDRAND and RDSEED must panic before KASLR; no fallback.
#                             The release kernel must also refuse the deterministic test option.
#   kernel-rng-deterministic  the explicit test/debug command line enables deterministic mode, even
#                             without hardware entropy; two boots must choose the same initial layouts.
cd "$(dirname "$0")/../.."
L=$2
shift 2
Q="$*"
# Each boot supplies its own CPU model below.
Q=""
skip=0
for arg in "$@"; do
  if [ "$skip" = 1 ]; then skip=0; continue; fi
  if [ "$arg" = -cpu ]; then skip=1; continue; fi
  Q="$Q $arg"
done
T=$(mktemp -d /tmp/forge-krng.XXXXXX)
QP=""
trap '[ -z "$QP" ] || { kill "$QP" 2>/dev/null; wait "$QP" 2>/dev/null; }; rm -rf "$T"' EXIT
fail_all() { echo "FAIL os/kernel-rng-no-entropy ($1)"; echo "FAIL os/kernel-rng-deterministic ($1)"; exit 0; }
[ -d build/kernel/iso ] && [ -f build/kernel-release/kernel.elf ] || fail_all "needs the test and release kernels"

mk() {
  # mk NAME KERNEL: deterministic-mode ISO
  mkdir -p "$T/$1/boot/grub" || return 1
  cp "$2" "$T/$1/boot/kernel.elf" && cp examples/kernel/grub.cfg "$T/$1/boot/grub/grub.cfg" || return 1
  sed -i 's|multiboot2 /boot/kernel.elf$|multiboot2 /boot/kernel.elf incudela.rng=test-deterministic|' "$T/$1/boot/grub/grub.cfg"
  grep -q 'incudela.rng=test-deterministic' "$T/$1/boot/grub/grub.cfg" || return 1
  env -u SOURCE_DATE_EPOCH grub-mkrescue -o "$T/$1.iso" "$T/$1" >/dev/null 2>&1
}
mk debug build/kernel/kernel.elf && mk release build/kernel-release/kernel.elf || fail_all "ISO build failed"

# run NAME ISO MARKER [CPU]: stop at MARKER, exit, or the time limit.
# The remaining supplied arguments are the default runner's QEMU options and virtual disk.
run() {
  local name=$1 iso=$2 marker=$3 cpu=$4
  local log=$L/krng-$name.log
  rm -f "$log"
  # shellcheck disable=SC2086
  qemu-system-x86_64 $Q -cpu "$cpu" -boot d -cdrom "$iso" >"$log" 2>&1 &
  QP=$!
  local waited=0
  while kill -0 "$QP" 2>/dev/null && [ "$waited" -lt 600 ]; do
    if grep -aqE "$marker" "$log" 2>/dev/null; then break; fi
    sleep 0.2
    waited=$((waited + 1))
  done
  if kill -0 "$QP" 2>/dev/null; then kill "$QP" 2>/dev/null; fi
  wait "$QP" 2>/dev/null
  QP=""
}

none='max,-rdrand,-rdseed'
run none build/kernel/forge.iso '^PANIC: krng:' "$none"
run release "$T/release.iso" '^PANIC: krng:' max
if grep -aq '^PANIC: krng: no secure entropy (RDSEED/RDRAND unavailable or failed)' $L/krng-none.log &&
   ! grep -aqE '^krng:.*(ready|deterministic)|KERNEL OK|^GDT\+TSS' $L/krng-none.log &&
   grep -aq '^PANIC: krng: deterministic test mode is refused by the release kernel' $L/krng-release.log &&
   ! grep -aqE '^krng:.*(ready|WARNING)|KERNEL OK' $L/krng-release.log; then
  echo "PASS os/kernel-rng-no-entropy (no fallback; release refuses deterministic mode)"
else
  echo "FAIL os/kernel-rng-no-entropy (see $L/krng-none.log and $L/krng-release.log)"
fi

run det1 "$T/debug.iso" '^krng self-test OK|^PANIC:' "$none"
run det2 "$T/debug.iso" '^krng self-test OK|^PANIC:' max
d1=$(grep -a '^KASLR: big heap at ' $L/krng-det1.log | head -1)
d2=$(grep -a '^KASLR: big heap at ' $L/krng-det2.log | head -1)
if grep -aq '^krng: WARNING deterministic test mode' $L/krng-det1.log &&
   grep -aq '^krng: WARNING deterministic test mode' $L/krng-det2.log &&
   grep -aq '^krng self-test OK' $L/krng-det1.log &&
   grep -aq '^krng self-test OK' $L/krng-det2.log &&
   ! grep -aq '^PANIC:' $L/krng-det1.log $L/krng-det2.log &&
   [ -n "$d1" ] && [ "$d1" = "$d2" ]; then
  echo "PASS os/kernel-rng-deterministic (explicit debug mode reproducible)"
else
  echo "FAIL os/kernel-rng-deterministic (see $L/krng-det1.log and $L/krng-det2.log)"
fi
