#!/bin/sh
# tests/lxpthread: build tools/glibc/lxpthread.c and run its host-compatible checks against the
# pinned glibc 2.41 cache (read-only). Incudela-specific sandbox, W^X and descriptor checks run in
# the QEMU boot tests (tests/os/run.sh). No QEMU here.
set -e
cd "$(dirname "$0")/../.."
C=${GLIBC_CACHE:-/workspace/glibc-stage/cache}
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
CRT=/usr/lib/x86_64-linux-gnu
cc -fPIE -O2 -Wall -Wextra -Werror -c tools/glibc/lxpthread.c -o "$T/lxpthread.o"
ln -s "$C/libc.so" "$T/libc.so.6"
gcc -pie -nostdlib -Wl,--build-id=none -o "$T/lxpthread" "$CRT/Scrt1.o" "$CRT/crti.o" "$T/lxpthread.o" \
    -Wl,--dynamic-linker,"$C/ld.so" "$T/libc.so.6" "$CRT/crtn.o"
timeout 30 "$C/ld.so" --library-path "$T" "$T/lxpthread" host
echo "PASS lxpthread (host glibc reference)"
