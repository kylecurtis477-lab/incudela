#!/bin/bash
# Phase 12 item 2: optional --cpu-level target flag (x86-64 default vs x86-64-v3 AVX2)
cd "$(dirname "$0")/../.." || exit 1
T=$(mktemp -d); fail=0
ok() { echo "PASS $1"; }; no() { echo "FAIL $1"; fail=1; }

# 1. Default build emits no AVX2 instructions
./cuditor tests/cpulevel/avx2_test.cud -o $T/base >/dev/null 2>&1 || { no cpulevel-build-default; rm -rf $T; exit 1; }
objdump -d $T/base > $T/base.dis
! grep -qE 'ymm|vpxor|vmovdqu|vzeroupper' $T/base.dis && ok cpulevel-default-no-avx2 || no cpulevel-default-no-avx2

# 2. Explicit --cpu-level=x86-64 is byte-identical to default
./cuditor --cpu-level=x86-64 tests/cpulevel/avx2_test.cud -o $T/base2 >/dev/null 2>&1 && cmp -s $T/base $T/base2 && ok cpulevel-explicit-default-identical || no cpulevel-explicit-default-identical

# 3. --cpu-level=x86-64-v3 emits genuine AVX2 instructions and records reproducibility stamp
build/cudc tests/cpulevel/avx2_test.cud $T/v3.s --cpu-level=x86-64-v3 && grep -q '^# cpu-level: x86-64-v3$' $T/v3.s && ok cpulevel-v3-asm-header || no cpulevel-v3-asm-header
./cuditor --cpu-level=x86-64-v3 tests/cpulevel/avx2_test.cud -o $T/v3 >/dev/null 2>&1 || { no cpulevel-build-v3; rm -rf $T; exit 1; }
objdump -d $T/v3 > $T/v3.dis
grep -q 'vpxor' $T/v3.dis && grep -q 'vmovdqu' $T/v3.dis && grep -q 'vzeroupper' $T/v3.dis && grep -q '%ymm0' $T/v3.dis && ok cpulevel-v3-emits-avx2 || no cpulevel-v3-emits-avx2
grep -qa 'cuditor-cpu-level=x86-64-v3' $T/v3 && ok cpulevel-v3-repro-stamp || no cpulevel-v3-repro-stamp

# 4. Reproducibility: two x86-64-v3 builds are byte-identical
./cuditor --cpu-level=x86-64-v3 tests/cpulevel/avx2_test.cud -o $T/v3b >/dev/null 2>&1 && cmp -s $T/v3 $T/v3b && ok cpulevel-v3-reproducible || no cpulevel-v3-reproducible

# 5. Base output is always verified; v3 runtime matches default, -O0, and --fs-ssa when host has AVX2
$T/base > $T/base.out
[ "$(tr '
' ' ' < $T/base.out)" = "0 26 1600 515 155259 " ] && ok cpulevel-base-output || { no cpulevel-base-output; cat $T/base.out; }
if grep -qw avx2 /proc/cpuinfo; then
  $T/v3 > $T/v3.out
  cmp -s $T/base.out $T/v3.out && ok cpulevel-v3-matches-default || { no cpulevel-v3-matches-default; diff -u $T/base.out $T/v3.out; }
  CUDC_FLAGS="-O0 --cpu-level=x86-64-v3" ./cuditor tests/cpulevel/avx2_test.cud -o $T/v3o0 >/dev/null 2>&1 && $T/v3o0 > $T/v3o0.out && cmp -s $T/base.out $T/v3o0.out && ok cpulevel-v3-O0-matches || no cpulevel-v3-O0-matches
  CUDC_FLAGS="--fs-ssa --cpu-level=x86-64-v3" ./cuditor tests/cpulevel/avx2_test.cud -o $T/v3ssa >/dev/null 2>&1 && $T/v3ssa > $T/v3ssa.out && cmp -s $T/base.out $T/v3ssa.out && ok cpulevel-v3-ssa-matches || no cpulevel-v3-ssa-matches
else
  echo "NOTE cpulevel-v3-runtime: host CPU lacks AVX2; skipping execution of v3 binaries (encoding/disassembly/repro/base-output verified)"
fi

# 6. Unknown CPU level is rejected with a clear error
build/cudc tests/cpulevel/avx2_test.cud $T/bad.s --cpu-level=x86-64-v9 2>$T/bad.err && no cpulevel-rejects-unknown || { grep -q 'unknown' $T/bad.err && ok cpulevel-rejects-unknown || no cpulevel-rejects-unknown; }

# 7. AVX2 is NOT emitted in @interrupt, @interrupt_err, @efiapi, or # cuditor: no-avx modules
cat << 'EOF' > $T/isr_test.cud
# cuditor: no-runtime
@interrupt
def my_isr():
    buf: u64[8]
    buf[0] = 1

@efiapi
def my_efi() -> u64:
    buf: u64[8]
    return buf[0]

def normal_fn() -> u64:
    buf: u64[8]
    return buf[0]
EOF
build/cudc $T/isr_test.cud $T/isr_test.s --cpu-level=x86-64-v3 &&   ! awk '/^my_isr__body:/,/^my_efi__body:/' $T/isr_test.s | grep -qE 'ymm|vpxor|vmovdqu|vzeroupper' &&   ! awk '/^my_efi__body:/,/^normal_fn:/' $T/isr_test.s | grep -qE 'ymm|vpxor|vmovdqu|vzeroupper' &&   ! grep -qE 'ymm|vpxor|vmovdqu|vzeroupper|cpu-level' $T/isr_test.s &&   ok cpulevel-no-avx-in-isr-efi || no cpulevel-no-avx-in-isr-efi

cat << 'EOF' > $T/noavx_pragma.cud
# cuditor: no-runtime
# cuditor: no-avx
def f() -> u64:
    buf: u64[8]
    return buf[0]
EOF
build/cudc $T/noavx_pragma.cud $T/noavx_pragma.s --cpu-level=x86-64-v3 &&   ! grep -qE 'ymm|vpxor|vmovdqu|vzeroupper' $T/noavx_pragma.s &&   ok cpulevel-no-avx-pragma || no cpulevel-no-avx-pragma

# ordinary functions and memcpy in the same unit as an interrupt entry also stay baseline
cat << 'EOF' > $T/callee.cud
# cuditor: no-runtime
@unsafe
def helper(d: ptr[u8], s: ptr[u8]) -> u64:
    buf: u64[16]
    buf[0] = 1
    memcpy(d, s, 64)
    return buf[0]

@interrupt
def my_isr():
    b: u8[64]
    x = helper(addr(b[0]), addr(b[0]))
EOF
build/cudc $T/callee.cud $T/callee.s --cpu-level=x86-64-v3 && build/cudc $T/callee.cud $T/callee0.s && cmp -s $T/callee.s $T/callee0.s && ok cpulevel-no-avx-in-isr-callees || no cpulevel-no-avx-in-isr-callees

# kernel, EFI loader and kernel modules stay baseline under --cpu-level=x86-64-v3, byte-identical to the default
build/cudc examples/kernel/kernel.cud $T/kern.s --fs-ssa --cpu-level=x86-64-v3 && build/cudc examples/kernel/kernel.cud $T/kern0.s --fs-ssa && cmp -s $T/kern.s $T/kern0.s && ! grep -qE 'ymm|vpxor|vmovdqu|vzeroupper' $T/kern.s && ok cpulevel-kernel-baseline || no cpulevel-kernel-baseline
(cd examples/efi && ../../build/cudc loader.cud $T/loader.s --fs-opt --cpu-level=x86-64-v3 && ../../build/cudc loader.cud $T/loader0.s --fs-opt) && cmp -s $T/loader.s $T/loader0.s && ok cpulevel-efi-baseline || no cpulevel-efi-baseline
(cd examples/modules && ../../build/cudc hello.cud $T/mod.s --fs-ssa --cpu-level=x86-64-v3 && ../../build/cudc hello.cud $T/mod0.s --fs-ssa) && cmp -s $T/mod.s $T/mod0.s && ok cpulevel-module-baseline || no cpulevel-module-baseline

# a user program with @naked (but no interrupt/EFI entry) still gets AVX2 under x86-64-v3
build/cudc examples/user/hello.cud $T/uhello.s --cpu-level=x86-64-v3 && grep -q 'vmovdqu' $T/uhello.s && ok cpulevel-user-naked-keeps-avx2 || no cpulevel-user-naked-keeps-avx2

# 8. fas VEX encoder check (all AVXMOV + AVX3 forms, xmm/ymm0..15, SIB, disp, RIP-relative) + GNU as cross-check
cat << 'EOF' > $T/fas_avx2.s
.text
.globl _start
_start:
    vpxor %ymm0,%ymm0,%ymm0
    vpxor %ymm8,%ymm9,%ymm10
    vmovdqu (%rsi),%ymm1
    vmovdqu %ymm1,(%rdi)
    vmovdqa (%r12),%ymm15
    vmovupd 32(%r13),%ymm7
    vmovapd (%rax,%rcx,4),%xmm15
    vpaddq %ymm2,%ymm1,%ymm0
    vpaddq 32(%r12),%ymm8,%ymm15
    vpaddd 16(%r8,%r12,8),%ymm9,%ymm10
    vpsubq %xmm7,%xmm8,%xmm9
    vpsubd %ymm3,%ymm4,%ymm5
    vpand sym(%rip),%ymm1,%ymm2
    vpor %ymm15,%ymm14,%ymm13
    vaddpd %ymm3,%ymm4,%ymm5
    vsubpd %ymm6,%ymm7,%ymm8
    vmulpd %ymm9,%ymm10,%ymm11
    vdivpd %ymm12,%ymm13,%ymm14
    vzeroupper
    ret
.data
sym: .quad 0,0,0,0
EOF
build/fas -o $T/fas_avx2.o $T/fas_avx2.s && objdump -d --no-show-raw-insn $T/fas_avx2.o | sed 's/^ *[0-9a-f]*:	//; s/#.*//; s/  *$//' > $T/fas.dis && grep -q 'vpaddq 0x20(%r12),%ymm8,%ymm15' $T/fas.dis && grep -q 'vzeroupper' $T/fas.dis && ok cpulevel-fas-vex-encoding || no cpulevel-fas-vex-encoding
if command -v as >/dev/null 2>&1; then
  as -o $T/gas_avx2.o $T/fas_avx2.s && objdump -d --no-show-raw-insn $T/gas_avx2.o | sed 's/^ *[0-9a-f]*:	//; s/#.*//; s/  *$//' > $T/gas.dis
  diff -u <(tail -n +6 $T/gas.dis) <(tail -n +6 $T/fas.dis) && ok cpulevel-fas-matches-gas || no cpulevel-fas-matches-gas
fi

# 9. fas rejects invalid AVX2 operand combinations (GPRs, mismatched xmm/ymm)
bad_ok=1
for bad in "vmovdqu %rax,%ymm0" "vmovdqu %ymm0,%xmm1" "vmovdqu %xmm0,%ymm1" "vpxor %rax,%ymm1,%ymm2" "vpxor %xmm0,%ymm1,%ymm2"; do
  printf '.text
_start:
    %s
' "$bad" > $T/bad_avx.s
  if build/fas -o $T/bad_avx.o $T/bad_avx.s >/dev/null 2>&1; then bad_ok=0; echo "accepted invalid: $bad"; fi
done
[ $bad_ok = 1 ] && ok cpulevel-fas-rejects-invalid-avx || no cpulevel-fas-rejects-invalid-avx

rm -rf $T; exit $fail
