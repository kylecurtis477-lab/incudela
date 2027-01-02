#!/usr/bin/env bash
# Build Kiln from a fresh clone. Usage: kiln/build-cloud.sh [--app | --rebuild-os]
set -euo pipefail
K="$(cd "$(dirname "$0")" && pwd)"
REPO="${KILN_REPO:-}"
HOME_K="${KILN_HOME:-}"
if [ -z "$REPO" ]; then REPO="$(cd "$K/.." && pwd)"; fi
if [ -z "$HOME_K" ]; then HOME_K="$K"; fi
cd "$REPO"

if [ ! -x build/cudc ] || [ ! -x build/fas ] || [ ! -x build/fld ]; then
  ./build.sh
fi
mkdir -p build/user build/efi

compile_tool() {
  build/cudc "tools/$1.cud" "build/$1.s"
  build/fas -o "build/$1.o" "build/$1.s"
  build/fld --base 0x100000000000 -o "build/$1" "build/$1.o"
}

MODE="${1-}"
if [ "$MODE" = "--app" ]; then
  [ -x build/cudseal ] || compile_tool cudseal
  if [ ! -s build/user/seal.key ]; then
    (umask 077; head -c 32 /dev/urandom > build/user/seal.key)
  fi
else
  if [ "$MODE" = "--rebuild-os" ] || [ ! -f build/efi/disk.img ] || [ ! -d build/kernel/iso ] || [ ! -s build/user/seal.key ]; then
    sh examples/efi/build.sh
  fi
fi

build/cudc examples/user/kiln.cud build/user/kiln.s --fs-ssa
build/fas -o build/user/kiln.o build/user/kiln.s
build/fld -o build/user/kiln.raw build/user/kiln.o
cp build/user/kiln.raw build/user/kiln.elf
build/cudseal examples/user/kiln.cud build/user/kiln.elf build/user/seal.key tests/unsafe/baseline.txt | tee build/user/kiln-seal.txt
ops=$(sed -n 's/.* unsafe ops.*/&/p' build/user/kiln-seal.txt | awk '{for(i=1;i<=NF;i++) if ($i=="unsafe") print $(i-1)}')
if [ -z "$ops" ] || [ "$ops" -gt 714 ]; then
  echo "Kiln unsafe-op check failed (limit 714): $ops" >&2
  exit 1
fi

mkdir -p "$HOME_K/src" "$HOME_K/run/os" "$HOME_K/shots"
cp examples/user/kiln.cud "$HOME_K/src/kiln.cud"
cp build/user/kiln.elf "$HOME_K/run/os/kiln.elf"

if [ "$MODE" = "--app" ]; then
  echo "built build/user/kiln.elf"
  exit 0
fi

mcopy -o -i build/efi/disk.img@@1M build/user/kiln.elf ::/EFI/Incudela/bin/kiln
bash "$K/mkiso.sh"
KILN_HOME="$HOME_K" KILN_REPO="$REPO" python3 "$K/run/prepare_testdisk.py"
echo "built Kiln, $HOME_K/run/iso/desktop.iso and test disks"
