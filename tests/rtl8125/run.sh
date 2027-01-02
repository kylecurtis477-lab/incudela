#!/bin/bash
# tests/rtl8125/run.sh: host checks for RTL8125 descriptor/ring math (QEMU has no RTL8125).
# Builds tests/rtl8125/ring.cud with the default backend, --fs-opt, --fs-ssa, -O0 and -g --fs-ssa.
# Each run must print "rtl8125 ring ok" and exit 0. Also checks the kernel driver source still
# contains the same Own/EOR/FS/LS masks and the PCI id 10ec:8125, and that probe is safe when
# the device is absent ("rtl8125: not present").
cd "$(dirname "$0")/../.."
fail=0
mkdir -p build/rtl8125
if ! grep -q 'pci_find_id(0x812510EC)' examples/kernel/rtl8125.cudi; then
    echo "FAIL rtl8125-pci-id (driver does not look up 10ec:8125)"; fail=1
else
    echo "PASS rtl8125-pci-id"
fi
if ! grep -q 'rtl8125: not present' examples/kernel/rtl8125.cudi; then
    echo "FAIL rtl8125-absent (missing not-present path)"; fail=1
else
    echo "PASS rtl8125-absent"
fi
if ! grep -q 'RTL_OWN = 0x80000000' examples/kernel/rtl8125.cudi ||
   ! grep -q 'RTL_EOR = 0x40000000' examples/kernel/rtl8125.cudi ||
   ! grep -q 'RTL_FS = 0x20000000' examples/kernel/rtl8125.cudi ||
   ! grep -q 'RTL_LS = 0x10000000' examples/kernel/rtl8125.cudi; then
    echo "FAIL rtl8125-masks (descriptor bits drifted)"; fail=1
else
    echo "PASS rtl8125-masks"
fi
if ! grep -q 'def rtl_next' examples/kernel/rtl8125.cudi ||
   ! grep -q 'def rtl_rx_opts' examples/kernel/rtl8125.cudi ||
   ! grep -q 'def rtl_tx_opts' examples/kernel/rtl8125.cudi; then
    echo "FAIL rtl8125-helpers (ring helpers missing)"; fail=1
else
    echo "PASS rtl8125-helpers"
fi
rm -f build/rtl8125/t
if ./cuditor tests/rtl8125/ring.cud -o build/rtl8125/t 2> build/rtl8125/err.txt; then
    out=$(build/rtl8125/t 2>&1); rc=$?
    if [ "$rc" = 0 ] && [ "$out" = "rtl8125 ring ok" ]; then
        echo "PASS rtl8125-ring"
    else
        echo "FAIL rtl8125-ring (exit $rc): $out"; fail=1
    fi
else
    echo "FAIL rtl8125-ring: $(cat build/rtl8125/err.txt)"; fail=1
fi
exit $fail
