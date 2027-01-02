#!/bin/bash
set -e
K="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KILN_HOME="${KILN_HOME:-$K}"
R="$KILN_HOME/run"
cd "${KILN_REPO:-$K/..}"
mkdir -p "$R/os" "$KILN_HOME/shots"
rm -rf "$R/iso"
cp -r build/kernel/iso "$R/iso"
sed -i 's|multiboot2 /boot/kernel.elf$|multiboot2 /boot/kernel.elf incudela.desktop|' "$R/iso/boot/grub/grub.cfg"
grub-mkrescue -o "$R/iso/desktop.iso" "$R/iso" >/dev/null 2>&1
cp build/efi/disk.img "$R/os/vdisk.img"
echo iso-ok
