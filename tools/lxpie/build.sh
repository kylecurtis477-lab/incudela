#!/bin/sh
# next-0247/0248 (shared libraries, slices 1 & 2): build the static-PIE musl test program lxpie,
# the negative dynamic image lxdyn, and the slice 2 test images (lxinterp, lxdyntest, lxwx), tag
# them EI_OSABI = 3 and seal them --foreign. Uses the pinned musl built by tools/busybox/build.sh.
# No network, no prebuilt third-party binary.
# usage: tools/lxpie/build.sh LXPIE.elf SEALKEY [LXDYN.elf [LXINTERP.elf [LXDYNTEST.elf [LXWX.elf]]]]
set -e
T=$(cd "$(dirname "$0")" && pwd)
OUT=$(realpath -m "$1"); KEY=$(realpath "$2")
S=${BB_SRC:-/workspace/bb}
W=${BB_WORK:-$S/work}
M=$W/musl
[ -f $M/lib/rcrt1.o ] || { echo "lxpie: $M/lib/rcrt1.o missing (build BusyBox first)"; exit 2; }
O=$W/lxpie; mkdir -p $O
C=$T/../../build/cudseal
[ -x $C ] || { $T/../../build/cudc $T/../cudseal.cud $C.s && $T/../../build/fas -o $C.o $C.s && $T/../../build/fld --base 0x100000000000 -o $C $C.o; }
tag_seal() {
    python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" "$1" "$2"
    $C --foreign "$2" "$KEY"
}
$M/bin/musl-gcc -fPIE -O2 -Wall -c $T/lxpie.c -o $O/lxpie.o
ld -static -pie --no-dynamic-linker -z relro -o $O/lxpie.elf $M/lib/rcrt1.o $M/lib/crti.o \
    $(gcc -print-file-name=crtbeginS.o) $O/lxpie.o -L$M/lib -lc $(gcc -print-file-name=libgcc.a) \
    $(gcc -print-file-name=crtendS.o) $M/lib/crtn.o
readelf -hW $O/lxpie.elf | grep -q "DYN (Position-Independent" || { echo "lxpie: not ET_DYN"; exit 3; }
readelf -lW $O/lxpie.elf | grep -q INTERP && { echo "lxpie: has PT_INTERP"; exit 3; }
tag_seal $O/lxpie.elf "$OUT"
if [ -n "${3:-}" ]; then
    DOUT=$(realpath -m "$3")
    # linked against the same pinned musl, as a PIE with musl's PT_INTERP (/lib/ld-musl-x86_64.so.1)
    $M/bin/musl-gcc -fPIE -O2 -Wall -c $T/dyn.c -o $O/dyn.o
    ld -pie --dynamic-linker /lib/ld-musl-x86_64.so.1 -o $O/dyn.elf $M/lib/Scrt1.o $M/lib/crti.o $O/dyn.o \
        -L$M/lib -lc $M/lib/crtn.o
    readelf -lW $O/dyn.elf | grep -q INTERP || { echo "lxpie: dyn.elf has no PT_INTERP"; exit 3; }
    tag_seal $O/dyn.elf "$DOUT"
fi
if [ -n "${4:-}" ]; then
    IOUT=$(realpath -m "$4")
    # next-0248: minimal static-PIE ELF interpreter (no PT_INTERP, loaded at ELF_INTERP_BIAS)
    $M/bin/musl-gcc -fPIE -O2 -Wall -fno-stack-protector -ffreestanding -c $T/lxinterp.c -o $O/lxinterp.o
    ld -static -pie --no-dynamic-linker -z max-page-size=0x1000 -e _start -o $O/lxinterp.elf $O/lxinterp.o
    readelf -hW $O/lxinterp.elf | grep -q "DYN (Position-Independent" || { echo "lxinterp: not ET_DYN"; exit 3; }
    readelf -lW $O/lxinterp.elf | grep -q INTERP && { echo "lxinterp: has PT_INTERP"; exit 3; }
    tag_seal $O/lxinterp.elf "$IOUT"
fi
if [ -n "${5:-}" ]; then
    DTOUT=$(realpath -m "$5")
    # next-0248: dynamically linked PIE whose PT_INTERP is /efi/incudela/lib/lxinterp
    $M/bin/musl-gcc -fPIE -O2 -Wall -fno-stack-protector -ffreestanding -c $T/lxdyntest.c -o $O/lxdyntest.o
    ld -pie --dynamic-linker /efi/incudela/lib/lxinterp -z max-page-size=0x1000 -e _start -o $O/lxdyntest.elf $O/lxdyntest.o
    readelf -lW $O/lxdyntest.elf | grep -q "/efi/incudela/lib/lxinterp" || { echo "lxdyntest: missing PT_INTERP"; exit 3; }
    tag_seal $O/lxdyntest.elf "$DTOUT"
fi
if [ -n "${6:-}" ]; then
    WOUT=$(realpath -m "$6")
    # next-0248: strict W^X / PROT_EXEC / mprotect test program (static-PIE musl)
    $M/bin/musl-gcc -fPIE -O2 -Wall -c $T/lxwx.c -o $O/lxwx.o
    ld -static -pie --no-dynamic-linker -z relro -o $O/lxwx.elf $M/lib/rcrt1.o $M/lib/crti.o \
        $(gcc -print-file-name=crtbeginS.o) $O/lxwx.o -L$M/lib -lc $(gcc -print-file-name=libgcc.a) \
        $(gcc -print-file-name=crtendS.o) $M/lib/crtn.o
    readelf -hW $O/lxwx.elf | grep -q "DYN (Position-Independent" || { echo "lxwx: not ET_DYN"; exit 3; }
    tag_seal $O/lxwx.elf "$WOUT"
fi
