#!/bin/bash
# Opt-in graphical regression; run after tests/os/run.sh has built boot and vdisk.img.
# This is separate from the existing desktop regression and must be run on a
# host with QEMU/GRUB. It paints a visible pixel in layer 2, then quits.
set -eu
cd "$(dirname "$0")/../.."
L=build/os
B=$L/boot
[ -x "$B" ] && [ -f "$L/vdisk.img" ] && [ -d build/kernel/iso ] || {
  echo "SKIP os/pigment (needs tests/os/run.sh outputs)"
  exit 77
}
command -v grub-mkrescue >/dev/null && command -v qemu-system-x86_64 >/dev/null || {
  echo "SKIP os/pigment (needs QEMU and GRUB)"
  exit 77
}
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
cp -r build/kernel/iso "$T/iso"
sed -i 's|multiboot2 /boot/kernel.elf$|multiboot2 /boot/kernel.elf incudela.studio|' "$T/iso/boot/grub/grub.cfg"
env -u SOURCE_DATE_EPOCH grub-mkrescue -o "$T/pigment.iso" "$T/iso" >/dev/null 2>&1
rm -f "$L/pigment.ppm"
# At 1024x768 the native app starts at (600,420), its content at (601,436).
# Paint at canvas pixel (30,20), i.e. screen (639,482), then click Quit.
R=$(FORGE_BOOT_INPUT='desktop: input ready|mouse_move 127 98;mouse_button 1;mouse_button 0;mouse_move 84 -12;mouse_move 84 -12;mouse_move 84 -12;mouse_button 1;mouse_button 0' "$B" pigment "$L/pigment.log" 200 'desktop app: pigment started|pigment: native ABI checks passed|pigment: ready|desktop: input ready, mouse on|mouse: buttons 1 at 639,482|mouse: buttons 1 at 891,446|KERNEL OK' 'input ready^KERNEL OK' -- -cpu max -display none -no-reboot -net none -m 256 -smp 4 -serial stdio -device isa-debug-exit,iobase=0xf4,iosize=0x04 -drive "file=$L/vdisk.img,format=raw,if=none,id=vd,readonly=on" -device virtio-blk-pci,drive=vd -boot d -cdrom "$T/pigment.iso")
case "$R" in PASS*) ;; *) echo "$R"; exit 1;; esac
python3 - "$L/pigment.ppm" <<'PY'
import sys
data=open(sys.argv[1],'rb').read().split(maxsplit=4)
assert data[0] == b'P6'
w,h=int(data[1]),int(data[2])
assert (w,h)==(1024,768)
p=data[4]
i=(482*w+639)*3
got=p[i:i+3].hex()
assert got=='dca75d', f'brush pixel {got}; expected dca75d'
print('PASS os/pigment (native brush pixel, interactive quit)')
PY
