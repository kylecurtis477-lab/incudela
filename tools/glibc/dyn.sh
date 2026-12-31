#!/bin/sh
# next-0249..0251 (shared libraries, slices 3-5): stage the pinned glibc 2.41 dynamic linker and libc
# built from source (tools/glibc/build.sh, Kyle's 2026-12-24 decision) and build dynamically linked
# glibc 2.41 programs (lxglibc, lxglibapp + libfcodec.so, lxdynapps, lxpthread, and dynamically linked BusyBox
# 1.38.0 busybox-dyn) for Incudela's Linux compatibility sandbox. No network, no prebuilt third-party
# binary. Cached unsealed objects in $GLIBC_CACHE (default /workspace/glibc-stage/cache) carry a
# SHA-256 pin stamp so any pin or config change triggers a clean rebuild. Every executable and ld.so
# is tagged EI_OSABI = 3 and sealed --foreign with SEALKEY on every run.
# usage: tools/glibc/dyn.sh OUT_DIR SEALKEY
set -e
T=$(cd "$(dirname "$0")" && pwd)
S=${GLIBC_SRC:-/workspace/glibc}
C=${GLIBC_CACHE:-/workspace/glibc-stage/cache}
[ -f "$S/glibc-2.41.tar.xz" ] || { echo "glibc: $S/glibc-2.41.tar.xz absent, lxglibc not built"; exit 0; }
[ -n "${1:-}" ] && [ -n "${2:-}" ] || { echo "usage: tools/glibc/dyn.sh OUT_DIR SEALKEY"; exit 2; }
OUT=$(realpath -m "$1"); KEY=$(realpath "$2")
"$T/build.sh" --check-pin
PIN=$(sha256sum "$T/build.sh" "$S/glibc-2.41.tar.xz" | sha256sum | awk '{print $1}')
if [ "$(cat "$C/glibc.pin" 2>/dev/null || true)" = "$PIN" ]; then
    [ -f "$C/libm.so" ] || [ ! -f "${GLIBC_WORK:-$S/work}/obj-2.41/math/libm.so" ] || cp "${GLIBC_WORK:-$S/work}/obj-2.41/math/libm.so" "$C/libm.so"
    [ -f "$C/libc_nonshared.a" ] || [ ! -f "${GLIBC_WORK:-$S/work}/obj-2.41/libc_nonshared.a" ] || cp "${GLIBC_WORK:-$S/work}/obj-2.41/libc_nonshared.a" "$C/libc_nonshared.a"
fi
if [ ! -f "$C/ld.so" ] || [ ! -f "$C/libc.so" ] || [ ! -f "$C/libm.so" ] || [ ! -f "$C/libc_nonshared.a" ] || [ "$(cat "$C/glibc.pin" 2>/dev/null || true)" != "$PIN" ]; then
    mkdir -p "$C"
    rm -f "$C/ld.so" "$C/libc.so" "$C/libm.so" "$C/libc_nonshared.a" "$C/busybox-dyn.raw" "$C/busybox-dyn.pin" "$C/lua.raw" "$C/sqlite3.raw" "$C/grep.raw" "$C/bash.raw"
    "$T/build.sh" "$C/stage" "$KEY" >/dev/null
    cp "${GLIBC_WORK:-$S/work}/obj-2.41/elf/ld.so" "$C/ld.so"
    cp "${GLIBC_WORK:-$S/work}/obj-2.41/libc.so" "$C/libc.so"
    cp "${GLIBC_WORK:-$S/work}/obj-2.41/math/libm.so" "$C/libm.so"
    cp "${GLIBC_WORK:-$S/work}/obj-2.41/libc_nonshared.a" "$C/libc_nonshared.a"
    printf '%s\n' "$PIN" > "$C/glibc.pin"
    rm -rf "$C/stage"
fi
SEAL=$T/../../build/cudseal
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" "$C/ld.so" "$OUT/ld-linux-x86-64.so.2"
"$SEAL" --foreign "$OUT/ld-linux-x86-64.so.2" "$KEY" >/dev/null
cp "$C/libc.so" "$OUT/libc.so.6"
cp "$C/libm.so" "$OUT/libm.so.6"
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
# Phase 11 SMP threads: dynamically linked glibc 2.41 pthread test
gcc -fPIE -O2 -Wall -c "$T/lxpthread.c" -o "$OUT/lxpthread.o"
gcc -pie -nostdlib -Wl,--build-id=none -o "$OUT/lxpthread.raw" "$CRT/Scrt1.o" "$CRT/crti.o" "$OUT/lxpthread.o" \
    -Wl,--dynamic-linker,/efi/incudela/lib/ld-linux-x86-64.so.2 -Wl,-rpath,/efi/incudela/lib "$C/libc.so" "$CRT/crtn.o"
rm -f "$OUT/lxpthread.o"
readelf -lW "$OUT/lxpthread.raw" | grep -q "/efi/incudela/lib/ld-linux-x86-64.so.2" || { echo "lxpthread: missing PT_INTERP"; exit 3; }
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" "$OUT/lxpthread.raw" "$OUT/lxpthread.elf"
rm -f "$OUT/lxpthread.raw"
"$SEAL" --foreign "$OUT/lxpthread.elf" "$KEY" >/dev/null
# graphics-0258: dynamically linked glibc 2.41 Linux /dev/fb0 client (lxfb; also run as lxfbdeny, no grant)
gcc -fPIE -O2 -Wall -c "$T/lxfb.c" -o "$OUT/lxfb.o"
gcc -pie -nostdlib -Wl,--build-id=none -o "$OUT/lxfb.raw" "$CRT/Scrt1.o" "$CRT/crti.o" "$OUT/lxfb.o" \
    -Wl,--dynamic-linker,/efi/incudela/lib/ld-linux-x86-64.so.2 -Wl,-rpath,/efi/incudela/lib -L"$C" -lc "$CRT/crtn.o"
rm -f "$OUT/lxfb.o"
readelf -lW "$OUT/lxfb.raw" | grep -q "/efi/incudela/lib/ld-linux-x86-64.so.2" || { echo "lxfb: missing PT_INTERP"; exit 3; }
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" "$OUT/lxfb.raw" "$OUT/lxfb.elf"
rm -f "$OUT/lxfb.raw"
"$SEAL" --foreign "$OUT/lxfb.elf" "$KEY" >/dev/null
# linux-shm-0259: dynamically linked glibc 2.41 Linux shared-memory client (lxshm; also run as lxshmdeny, no grant)
gcc -fPIE -O2 -Wall -c "$T/lxshm.c" -o "$OUT/lxshm.o"
gcc -pie -nostdlib -Wl,--build-id=none -o "$OUT/lxshm.raw" "$CRT/Scrt1.o" "$CRT/crti.o" "$OUT/lxshm.o" \
    -Wl,--dynamic-linker,/efi/incudela/lib/ld-linux-x86-64.so.2 -Wl,-rpath,/efi/incudela/lib -L"$C" -lc "$CRT/crtn.o"
rm -f "$OUT/lxshm.o"
readelf -lW "$OUT/lxshm.raw" | grep -q "/efi/incudela/lib/ld-linux-x86-64.so.2" || { echo "lxshm: missing PT_INTERP"; exit 3; }
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" "$OUT/lxshm.raw" "$OUT/lxshm.elf"
rm -f "$OUT/lxshm.raw"
"$SEAL" --foreign "$OUT/lxshm.elf" "$KEY" >/dev/null
# next-0251 (shared libraries, slice 5): lxdynapps boot-test app + dynamically linked BusyBox 1.38.0
gcc -fPIE -O2 -Wall -c "$T/lxdynapps.c" -o "$OUT/lxdynapps.o"
gcc -pie -nostdlib -Wl,--build-id=none -o "$OUT/lxdynapps.raw" "$CRT/Scrt1.o" "$CRT/crti.o" "$OUT/lxdynapps.o" \
    -Wl,--dynamic-linker,/efi/incudela/lib/ld-linux-x86-64.so.2 -Wl,-rpath,/efi/incudela/lib -L"$C" -lc "$CRT/crtn.o"
rm -f "$OUT/lxdynapps.o"
readelf -lW "$OUT/lxdynapps.raw" | grep -q "/efi/incudela/lib/ld-linux-x86-64.so.2" || { echo "lxdynapps: missing PT_INTERP"; exit 3; }
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" "$OUT/lxdynapps.raw" "$OUT/lxdynapps.elf"
rm -f "$OUT/lxdynapps.raw"
"$SEAL" --foreign "$OUT/lxdynapps.elf" "$KEY" >/dev/null
BBS=${BB_SRC:-/workspace/bb}
BBT=$T/../busybox
if [ -f "$BBS/busybox-1.38.0.tar.bz2" ]; then
    echo "34f9ea6ff8636f2c9241153b9114eefa9e65674a45318ae1ef95bb5f31c53bb2  $BBS/busybox-1.38.0.tar.bz2" | sha256sum -c --quiet - || { echo "busybox-dyn: tarball SHA-256 mismatch"; exit 3; }
    BBPIN=$(sha256sum "$BBS/busybox-1.38.0.tar.bz2" "$BBT/busybox.config" "$C/libc.so" | sha256sum | awk '{print $1}')
    if [ ! -f "$C/busybox-dyn.raw" ] || [ "$(cat "$C/busybox-dyn.pin" 2>/dev/null || true)" != "$BBPIN" ]; then
        W=$(mktemp -d)
        trap 'rm -rf "$W"' EXIT
        mkdir -p "$W/bin"
        cp "$BBT/bzip2" "$W/bin/bzip2"; chmod +x "$W/bin/bzip2"
        python3 -c "import tarfile,sys; tarfile.open(sys.argv[1]).extractall(sys.argv[2], filter='tar')" "$BBS/busybox-1.38.0.tar.bz2" "$W"
        (
            cd "$W/busybox-1.38.0"
            PATH="$W/bin:$PATH"
            cp "$BBT/busybox.config" .config
            sed -i 's/^CONFIG_STATIC=y/# CONFIG_STATIC is not set/' .config
            make oldconfig </dev/null >/dev/null 2>&1
            make -j8 \
                CFLAGS_busybox="-fPIE" \
                LDFLAGS="-pie -Wl,--build-id=none -Wl,--dynamic-linker,/efi/incudela/lib/ld-linux-x86-64.so.2 -Wl,-rpath,/efi/incudela/lib -L$C" \
                LDLIBS="" >build.log 2>&1 || { tail -30 build.log; exit 5; }
            cp busybox "$C/busybox-dyn.raw"
        )
        printf '%s\n' "$BBPIN" > "$C/busybox-dyn.pin"
        rm -rf "$W"
        trap - EXIT
    fi
    readelf -lW "$C/busybox-dyn.raw" | grep -q "/efi/incudela/lib/ld-linux-x86-64.so.2" || { echo "busybox-dyn: missing PT_INTERP"; exit 3; }
    python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" "$C/busybox-dyn.raw" "$OUT/busybox-dyn.elf"
    "$SEAL" --foreign "$OUT/busybox-dyn.elf" "$KEY" >/dev/null
fi
"$T/apps.sh" "$OUT" "$KEY"
echo "glibc: staged ld-linux-x86-64.so.2 (sealed), libc.so.6, libm.so.6, libfcodec.so, lxglibc.elf, lxglibapp.elf, lxdynapps.elf, lxfb.elf, lxshm.elf and busybox-dyn.elf (sealed) from pinned glibc 2.41"
