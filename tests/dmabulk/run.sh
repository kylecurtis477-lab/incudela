#!/bin/bash
# tests/dmabulk/run.sh (perf-0256): checked bulk DMA access for network packet data.
# Builds tests/dmabulk/dmabulk.cud, which includes the kernel's examples/kernel/mmio.cudi and the
# checksum functions cut from examples/kernel/net.cudi, and runs it with the default freestanding
# backend, --fs-opt, --fs-ssa (the kernel default), -O0 and -g --fs-ssa. Each run must print
# "dmabulk ok" and exit 0. Each build is then rerun with panic-sum, panic-rd and panic-wr: accesses
# outside every registered window (an unregistered checksum range, an unregistered dma_rd, and a
# dma_wr past the end of a DMA window) must end in the window-check panic with exit status 3.
# The kernel unsafe report is checked separately by tests/unsafe/run.sh.
cd "$(dirname "$0")/../.."
fail=0
mkdir -p build/dmabulk
{
    awk '/^def net_rd_be/,/^def net_mac_wr/' examples/kernel/net.cudi | sed '$d'
    awk '/^def net_sum_wide/,/^def net_fold/' examples/kernel/net.cudi | sed '$d'
} > build/dmabulk/netsum.cudi
if ! grep -q '^def net_sum_wide' build/dmabulk/netsum.cudi || ! grep -q '^def net_sum(' build/dmabulk/netsum.cudi; then
    echo "FAIL dmabulk-extract (net_sum functions not found in examples/kernel/net.cudi)"; exit 1
fi
for f in "" "--fs-opt" "--fs-ssa" "-O0" "-g --fs-ssa"; do
    nm="default"; [ -n "$f" ] && nm=$(echo "$f" | tr ' ' '_')
    rm -f build/dmabulk/t
    if build/cudc tests/dmabulk/dmabulk.cud build/dmabulk/t.s $f $CUDC_FLAGS 2> build/dmabulk/err.txt &&
       build/fas -o build/dmabulk/t.o build/dmabulk/t.s && build/fld -o build/dmabulk/t build/dmabulk/t.o; then
        out=$(build/dmabulk/t 2>&1); rc=$?
        if [ "$rc" = 0 ] && [ "$out" = "dmabulk ok" ]; then
            echo "PASS dmabulk-$nm"
        else
            echo "FAIL dmabulk-$nm (exit $rc): $out"; fail=1
        fi
        for c in panic-sum panic-rd panic-wr; do
            out=$(build/dmabulk/t $c 2>&1); rc=$?
            if [ "$rc" = 3 ] && echo "$out" | grep -q 'PANIC: mmio/pio window check failed' &&
               ! echo "$out" | grep -q 'no panic'; then
                echo "PASS dmabulk-$nm-$c"
            else
                echo "FAIL dmabulk-$nm-$c (exit $rc): $out"; fail=1
            fi
        done
    else
        echo "FAIL dmabulk-$nm: $(cat build/dmabulk/err.txt)"; fail=1
    fi
done
exit $fail
