#!/bin/sh
# next-0248 (shared libraries, slice 2): build pinned glibc 2.41 from verified source to stage
# ld-linux-x86-64.so.2 and libc.so.6 for Incudela's Linux compatibility sandbox (Kyle's 2026-12-24
# decision: pinned glibc built from source, no prebuilt third-party binaries).
# Network is never used here: place glibc-2.41.tar.xz (and optional .sig) in $GLIBC_SRC
# (default /workspace/glibc) first (see docs/linux-compat.md).
# usage:
#   tools/glibc/build.sh --check-pin
#   tools/glibc/build.sh OUT_DIR SEALKEY
set -e
T=$(cd "$(dirname "$0")" && pwd)
S=${GLIBC_SRC:-/workspace/glibc}
W=${GLIBC_WORK:-$S/work}
VER=2.41
TAR=glibc-$VER.tar.xz
SHA=a5a26b22f545d6b7d7b3dd828e11e428f24f4fac43c934fb071b6a7d0828e901

pin() {
    f=$S/$1
    [ -f "$f" ] || { echo "glibc: $f missing (place $1 in $S)"; exit 2; }
    echo "$2  $f" | sha256sum -c --quiet - || { echo "glibc: $1 SHA-256 mismatch"; exit 3; }
    if [ -f "$f.sig" ] && [ -d "$S/gnupg" ]; then
        st=$(GNUPGHOME=$S/gnupg gpg --status-fd 1 --verify "$f.sig" "$f" 2>/dev/null || true)
        case "$st" in
        *GOODSIG*) ;;
        *EXPKEYSIG*) echo "glibc: $1: good signature by a key that has since expired" ;;
        *NO_PUBKEY*) echo "glibc: $1: signing key not on the box, SHA-256 pin only" ;;
        *) echo "glibc: $1 signature bad"; exit 4 ;;
        esac
    fi
}

pin "$TAR" "$SHA"
if [ "${1:-}" = "--check-pin" ]; then
    echo "glibc: $TAR SHA-256 OK ($SHA)"
    exit 0
fi

[ -n "${1:-}" ] && [ -n "${2:-}" ] || { echo "usage: tools/glibc/build.sh OUT_DIR SEALKEY | --check-pin"; exit 2; }
OUT=$(realpath -m "$1"); KEY=$(realpath "$2")

if ! command -v make >/dev/null && [ -x /workspace/bb/work/bin/make ]; then
    PATH="/workspace/bb/work/bin:$PATH"
fi
for tool in gcc ld make bison gawk python3; do
    command -v "$tool" >/dev/null || { echo "glibc: missing required build tool: $tool"; exit 5; }
done
[ -d /usr/include/linux ] || { echo "glibc: missing Linux kernel headers (/usr/include/linux)"; exit 5; }
# next-0249: Debian multiarch keeps <asm/*.h> in /usr/include/<triplet>, which glibc's -nostdinc
# compiles do not search; add it when /usr/include/asm is absent.
hdrcpp=
if [ ! -e /usr/include/asm ] && [ -d "/usr/include/$(gcc -dumpmachine)/asm" ]; then
    hdrcpp="CPPFLAGS=-isystem /usr/include/$(gcc -dumpmachine)"
fi

mkdir -p "$W" "$OUT"
if [ ! -d "$W/glibc-$VER" ]; then
    tar -C "$W" -xJf "$S/$TAR"
fi
B="$W/obj-$VER"
rm -rf "$B" && mkdir -p "$B"
(
    cd "$B"
    "$W/glibc-$VER/configure" \
        --prefix=/usr \
        --disable-werror \
        --disable-nscd \
        --disable-profile \
        --without-selinux \
        --enable-kernel=5.15 \
        --with-headers=/usr/include "$hdrcpp" >configure.log 2>&1 || { tail -30 configure.log; exit 6; }
    make -j"$(nproc)" >build.log 2>&1 || { tail -30 build.log; exit 7; }
)

C=$T/../../build/cudseal
[ -x $C ] || { $T/../../build/cudc $T/../cudseal.cud $C.s && $T/../../build/fas -o $C.o $C.s && $T/../../build/fld --base 0x100000000000 -o $C $C.o; }

python3 -c "import sys; d=bytearray(open(sys.argv[1],'rb').read()); d[7]=3; open(sys.argv[2],'wb').write(d)" \
    "$B/elf/ld.so" "$OUT/ld-linux-x86-64.so.2"
"$C" --foreign "$OUT/ld-linux-x86-64.so.2" "$KEY"
cp "$B/libc.so" "$OUT/libc.so.6"
echo "glibc: staged $OUT/ld-linux-x86-64.so.2 (sealed) and $OUT/libc.so.6 from $TAR"
