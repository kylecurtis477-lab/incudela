#!/bin/sh
# next-0249 (shared libraries, slice 3): stage the pinned glibc 2.41 dynamic linker and libc built from
# source (tools/glibc/build.sh, Kyle's 2026-12-24 decision) and build lxglibc, a dynamically linked
# glibc program, for Incudela's Linux compatibility sandbox. No network, no prebuilt third-party binary.
# The glibc objects are cached unsealed in $GLIBC_CACHE (default /workspace/glibc-stage/cache) so repeated
# kernel builds do not recompile glibc; ld.so is tagged EI_OSABI = 3 and sealed --foreign with SEALKEY
# on every run. Does nothing (exit 0) when the pinned tarball is absent, like the BusyBox branch.
# usage: tools/glibc/dyn.sh OUT_DIR SEALKEY
set -e
T=$(cd "$(dirname "$0")" && pwd)
S=${GLIBC_SRC:-/workspace/glibc}
C=${GLIBC_CACHE:-/workspace/glibc-stage/cache}
[ -f "$S/glibc-2.41.tar.xz" ] || { echo "glibc: $S/glibc-2.41.tar.xz absent, lxglibc not built"; exit 0; }
[ -n "${1:-}" ] && [ -n "${2:-}" ] || { echo "usage: tools/glibc/dyn.sh OUT_DIR SEALKEY"; exit 2; }
OUT=$(realpath -m "$1"); KEY=$(realpath "$2")
"$T/build.sh" --check-pin
if [ ! -f "$C/ld.so" ] || [ ! -f "$C/libc.so" ]; then
    mkdir -p "$C"
    "$T/build.sh" "$C/stage" "$KEY" >/dev/null
    cp "${GLIBC_WORK:-$S/work}/obj-2.41/elf/ld.so" "$C/ld.so"
    cp "${GLIBC_WORK:-$S/work}/obj-2.41/libc.so" "$C/libc.so"
    rm -rf "$C/stage"
fi
SEAL=$T/../../build/cudseal
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" "$C/ld.so" "$OUT/ld-linux-x86-64.so.2"
"$SEAL" --foreign "$OUT/ld-linux-x86-64.so.2" "$KEY" >/dev/null
cp "$C/libc.so" "$OUT/libc.so.6"
CRT=/usr/lib/x86_64-linux-gnu
gcc -fPIE -O2 -Wall -c "$T/lxglibc.c" -o "$OUT/lxglibc.o"
gcc -pie -nostdlib -Wl,--build-id=none -o "$OUT/lxglibc.raw" "$CRT/Scrt1.o" "$CRT/crti.o" "$OUT/lxglibc.o" \
    -Wl,--dynamic-linker,/efi/incudela/lib/ld-linux-x86-64.so.2 -Wl,-rpath,/efi/incudela/lib -L"$C" -lc "$CRT/crtn.o"
rm -f "$OUT/lxglibc.o"
readelf -lW "$OUT/lxglibc.raw" | grep -q "/efi/incudela/lib/ld-linux-x86-64.so.2" || { echo "lxglibc: missing PT_INTERP"; exit 3; }
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" "$OUT/lxglibc.raw" "$OUT/lxglibc.elf"
rm -f "$OUT/lxglibc.raw"
"$SEAL" --foreign "$OUT/lxglibc.elf" "$KEY" >/dev/null
# next-0250 (shared libraries, slice 4): multi-library glibc 2.41 app (libfcodec.so + libc.so.6)
gcc -fPIC -O2 -Wall -c "$T/libfcodec.c" -o "$OUT/libfcodec.o"
gcc -shared -nostdlib -Wl,-soname,libfcodec.so -Wl,--build-id=none -o "$OUT/libfcodec.so" \
    "$CRT/crti.o" "$OUT/libfcodec.o" -L"$C" -lc "$CRT/crtn.o"
rm -f "$OUT/libfcodec.o"
gcc -fPIE -O2 -Wall -c "$T/lxglibapp.c" -o "$OUT/lxglibapp.o"
gcc -pie -nostdlib -Wl,--build-id=none -o "$OUT/lxglibapp.raw" "$CRT/Scrt1.o" "$CRT/crti.o" "$OUT/lxglibapp.o" \
    -Wl,--dynamic-linker,/efi/incudela/lib/ld-linux-x86-64.so.2 -Wl,-rpath,/efi/incudela/lib \
    -L"$OUT" -lfcodec -L"$C" -lc "$CRT/crtn.o"
rm -f "$OUT/lxglibapp.o"
readelf -lW "$OUT/lxglibapp.raw" | grep -q "/efi/incudela/lib/ld-linux-x86-64.so.2" || { echo "lxglibapp: missing PT_INTERP"; exit 3; }
readelf -d "$OUT/lxglibapp.raw" | grep -q "libfcodec.so" || { echo "lxglibapp: missing DT_NEEDED libfcodec.so"; exit 3; }
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" "$OUT/lxglibapp.raw" "$OUT/lxglibapp.elf"
rm -f "$OUT/lxglibapp.raw"
"$SEAL" --foreign "$OUT/lxglibapp.elf" "$KEY" >/dev/null
echo "glibc: staged ld-linux-x86-64.so.2 (sealed), libc.so.6, libfcodec.so, lxglibc.elf and lxglibapp.elf (sealed) from pinned glibc 2.41"
