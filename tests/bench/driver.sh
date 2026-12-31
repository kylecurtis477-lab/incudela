#!/bin/bash
# tests/bench/driver.sh: tools/bench.cud actually drives the benchmarks (perf-0256).
# Until perf-0256, bench run compiled the hosted benches with ./forge, which was removed in 0.22.0, so every
# hosted bench failed to compile. By default this runs the cheap smoke mode, "bench run --smoke", which
# compiles every hosted bench and every freestanding variant (--fs-opt <name>, plain <name>0, and --fs-ssa
# <name>ssa, the default kernel/user backend), runs each once and compares its output with its Rust -O3
# reference, but times nothing and never records. It checks that every bench is listed, that each output
# agrees with its Rust reference (or has no reference when rustc is absent), and that no error line is printed.
# BENCH_FULL=1 runs the full "bench run --reps 1 --no-record" instead, which also times every bench and the
# self-compile; then the self-compile line must be printed too. Timing values are not checked (shared box).
# Usage: tests/bench/driver.sh BENCH (the built tool, e.g. build/bench).
cd "$(dirname "$0")/../.."
B=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
fail=0
ck() { if [ "$2" = "$3" ]; then echo "PASS bench-driver-$1"; else echo "FAIL bench-driver-$1 (got: $3)"; fail=1; fi; }
if [ -n "$BENCH_FULL" ]; then
    out=$($B run --reps 1 --no-record 2>&1); rc=$?
else
    out=$($B run --smoke 2>&1); rc=$?
fi
ck exit "0" "$rc"
for b in fib loop strbuild lists floats strops fsloop fsloop0 fsloopssa fsfib fsfib0 fsfibssa; do
    row=$(echo "$out" | grep "^| $b | ")
    agree=$(echo "$row" | awk -F'|' '{gsub(/^ +| +$/, "", $6); print $6}')
    if [ -z "$row" ]; then
        ck "$b" "listed" "missing"
    elif [ "$agree" = "MISMATCH" ] || [ -z "$agree" ]; then
        ck "$b" "agrees" "$agree"
    else
        ck "$b" "listed" "listed"
    fi
done
ck no-compile-error "0" "$(echo "$out" | grep -c '^error:')"
if [ -n "$BENCH_FULL" ]; then
    ck self-compile "1" "$(echo "$out" | grep -c '^self-compile (build/cudc selfhost/cudc.cud')"
else
    ck smoke "1" "$(echo "$out" | grep -c '^smoke: compile, run once and compare output')"
fi
exit $fail
