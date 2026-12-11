#!/bin/sh
# tools/lxpie/build.sh OUT SEALKEY [DYNOUT]: build tools/lxpie/lxpie.c as a static-PIE musl Linux image
# (shared libraries, slice 1), tag it EI_OSABI = 3 and seal it --foreign (level 3, caps 0). With DYNOUT,
# also build tools/lxpie/dyn.c as a dynamically linked glibc PIE with a PT_INTERP, tagged and sealed the
# same way: the negative case, which the kernel must refuse while no interpreter is loaded.
# musl comes from tools/busybox/build.cud's build of the pinned musl-1.2.5 source ($BB_WORK/musl, built
# with --disable-shared, so only the static-PIE startup rcrt1.o is needed). Linked with ld -static -pie
# and no dynamic linker, so the image has no PT_INTERP. No network, no prebuilt third-party binary.
set -e
T=$(cd "$(dirname "$0")" && pwd)
OUT=$(realpath -m "$1"); KEY=$(realpath "$2")
S=${BB_SRC:-/workspace/bb}
W=${BB_WORK:-$S/work}
M=$W/musl
[ -f $M/lib/rcrt1.o ] || { echo "lxpie: $M/lib/rcrt1.o missing (build BusyBox first)"; exit 2; }
O=$W/lxpie; mkdir -p $O
$M/bin/musl-gcc -fPIE -O2 -Wall -c $T/lxpie.c -o $O/lxpie.o
ld -static -pie --no-dynamic-linker -z relro -o $O/lxpie.elf $M/lib/rcrt1.o $M/lib/crti.o \
    $(gcc -print-file-name=crtbeginS.o) $O/lxpie.o -L$M/lib -lc $(gcc -print-file-name=libgcc.a) \
    $(gcc -print-file-name=crtendS.o) $M/lib/crtn.o
readelf -hW $O/lxpie.elf | grep -q "DYN (Position-Independent" || { echo "lxpie: not ET_DYN"; exit 3; }
readelf -lW $O/lxpie.elf | grep -q INTERP && { echo "lxpie: has PT_INTERP"; exit 3; }
python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" $O/lxpie.elf $OUT
C=$T/../../build/cudseal
[ -x $C ] || { $T/../../build/cudc $T/../cudseal.cud $C.s && $T/../../build/fas -o $C.o $C.s && $T/../../build/fld --base 0x100000000000 -o $C $C.o; }
$C --foreign "$OUT" "$KEY"
if [ -n "${3:-}" ]; then
    DOUT=$(realpath -m "$3")
    # linked against the same pinned musl, as a PIE with musl's PT_INTERP (/lib/ld-musl-x86_64.so.1)
    $M/bin/musl-gcc -fPIE -O2 -Wall -c $T/dyn.c -o $O/dyn.o
    ld -pie --dynamic-linker /lib/ld-musl-x86_64.so.1 -o $O/dyn.elf $M/lib/Scrt1.o $M/lib/crti.o $O/dyn.o \
        -L$M/lib -lc $M/lib/crtn.o
    readelf -lW $O/dyn.elf | grep -q INTERP || { echo "lxpie: dyn.elf has no PT_INTERP"; exit 3; }
    python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" $O/dyn.elf $DOUT
    $C --foreign "$DOUT" "$KEY"
fi
