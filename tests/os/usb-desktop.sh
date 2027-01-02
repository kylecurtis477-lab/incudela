#!/bin/bash
# tests/os/usb-desktop.sh: real-hardware USB desktop image (build/usb-desktop from tools/usb-desktop.cud):
#   os/usb-desktop-reproducible   two builds are byte-identical and grub.cfg carries incudela.realhw + desk-esp.img
#   os/usb-desktop-no-device      refuses /dev paths and directories (exit 2)
#   os/usb-desktop-uefi           boots under OVMF from USB-only (qemu-xhci + usb-storage) with a USB hub holding
#                                 usb-kbd and usb-mouse, plus writable NVMe and AHCI disks attached; exercises
#                                 USB HID keyboard/mouse input, launcher -> editor -> save to RAM /data, and Shut down
#   os/usb-desktop-no-disk-writes USB stick, NVMe disk, and AHCI disk SHA-256 hashes are all unchanged afterwards
cd "$(dirname "$0")/../.."
USB_DESK=build/usb-desktop
if [ ! -x "$USB_DESK" ]; then
  build/cudc tools/usb-desktop.cud build/usb-desktop.s && build/fas -o build/usb-desktop.o build/usb-desktop.s && build/fld --base 0x100000000000 -o "$USB_DESK" build/usb-desktop.o || { echo "FAIL os/usb-desktop-build"; exit 1; }
fi
L=build/os
B=$L/boot
OVMF_CODE=${OVMF_CODE:-/usr/share/OVMF/OVMF_CODE_4M.fd}
OVMF_VARS=${OVMF_VARS:-/usr/share/OVMF/OVMF_VARS_4M.fd}
T=$(mktemp -d /tmp/forge-usbdesk.XXXXXX)
trap 'chmod -R u+w $T 2>/dev/null; rm -rf $T' EXIT
[ -x $B ] || { echo "FAIL os/usb-desktop-uefi (needs build/os/boot)"; exit 1; }

if $USB_DESK $T/a.img >/dev/null 2>$T/a.err && $USB_DESK $T/b.img >/dev/null 2>$T/b.err; then
  ha=$(sha256sum < $T/a.img | awk '{print $1}'); hb=$(sha256sum < $T/b.img | awk '{print $1}')
  xorriso -osirrox on -indev $T/a.img -extract /boot/grub/grub.cfg $T/grub.cfg >/dev/null 2>&1
  if [ "$ha" = "$hb" ] && grep -q 'multiboot2 /boot/kernel.elf incudela.realhw incudela.live' $T/grub.cfg && grep -q 'module2 /boot/desk-esp.img' $T/grub.cfg; then
    echo "PASS os/usb-desktop-reproducible ($(stat -c %s $T/a.img) bytes, sha256 $ha)"
  else
    echo "FAIL os/usb-desktop-reproducible ($ha vs $hb)"
  fi
else
  echo "FAIL os/usb-desktop-reproducible (build failed: $(head -c 200 $T/a.err $T/b.err))"
fi

o1=$($USB_DESK /dev/null 2>&1); r1=$?
mkdir $T/dir; o2=$($USB_DESK $T/dir 2>&1); r2=$?
if [ $r1 = 2 ] && [ $r2 = 2 ] && [ "$o1" = "usb-desktop: refusing /dev/null: this tool never writes to a device" ] && [ "$o2" = "usb-desktop: refusing $T/dir: not a regular file" ] && [ -z "$(ls -A $T/dir)" ]; then
  echo "PASS os/usb-desktop-no-device (/dev path and directory refused, exit 2)"
else
  echo "FAIL os/usb-desktop-no-device (rc $r1/$r2: $o1 / $o2)"
fi

[ -f $T/a.img ] || { echo "FAIL os/usb-desktop-uefi (no image)"; exit 1; }
# Create non-zero writable NVMe and AHCI disk images to prove zero writes
dd if=/dev/zero of=$T/nvme.img bs=1M count=8 status=none
dd if=/dev/zero of=$T/ahci.img bs=1M count=8 status=none
printf 'INCUDELA_NVME_CANARY_DO_NOT_TOUCH' | dd of=$T/nvme.img bs=1 seek=0 conv=notrunc status=none
printf 'INCUDELA_AHCI_CANARY_DO_NOT_TOUCH' | dd of=$T/ahci.img bs=1 seek=0 conv=notrunc status=none

H_USB0=$(sha256sum < $T/a.img | awk '{print $1}')
H_NV0=$(sha256sum < $T/nvme.img | awk '{print $1}')
H_AH0=$(sha256sum < $T/ahci.img | awk '{print $1}')

# Screen under OVMF default GOP is 1280x800 (8x16 font):
#   taskbar height = 32 (y 768..799), Start button x 4..83, launcher row height = 24
#   initial windows: 3 (Terminal, About, Help) + 4 apps (deskpad, term, files, editor) + 1 Shut down = 8 entries
#   wait: let's check initial window count! (Terminal, About, Help -> 3 windows + 4 apps + Shut down = 8 entries)
#   Cursor starts at center (640, 400).
#   Move to Start button (32, 784): dx = -608, dy = +384 (in 100px steps)
#   Click Start -> launcher opens (bottom at y=768, top at y=768 - 8*24 = 576)
#   Entry 6 ("Start editor", 0-based) is at y = 576 + 6*24 + 12 = 732 (dy = -52 from 784)
#   Entry 7 ("Shut down", 0-based) is at y = 576 + 7*24 + 12 = 756 (dy = -28 from 784)
#   Once editor opens (10 entries: 4 windows? no, 9 entries: 4 windows + 4 apps + Shut down):
#   Entry 8 ("Shut down") is still the last row: y = 768 - 12 = 756!
SH=""
SH="${SH}sendkey a;waitfor:key: scan code 1e;"
# Move cursor from (640,400) to Start button (40,784): dx=-600, dy=+384
SH="${SH}mouse_move -100 96;mouse_move -100 96;mouse_move -100 96;mouse_move -100 96;mouse_move -100 0;mouse_move -100 0;"
# Open launcher
SH="${SH}mouse_button 1;mouse_button 0;waitfor:shell: launcher open;"
# Click "Start editor" (second-to-last entry, 36 px above taskbar top -> y=732, dy=-52 from 784)
SH="${SH}mouse_move 0 -52;mouse_button 1;mouse_button 0;waitfor:editor: ready notes.txt;"
# Type "hi" and Ctrl+S to save in RAM-backed /data
SH="${SH}sendkey h;sendkey i;sendkey ctrl-s;waitfor:editor: saved notes.txt (2 bytes);"
# Optional screenshot while editor and desktop are visible
if [ -n "${USB_DESKTOP_PPM:-}" ]; then
  SH="${SH}screendump ${USB_DESKTOP_PPM};"
fi
# Raise Terminal from taskbar (dx=+110, dy=+52 -> x=150, y=784) so final log rows are unobstructed, then open launcher at x=40, y=784
SH="${SH}mouse_move 110 52;mouse_button 1;mouse_button 0;mouse_move -110 0;mouse_button 1;mouse_button 0;waitfor#2:shell: launcher open;"
# Click "Shut down" (last entry, 12 px above taskbar top -> y=756, dy=-28 from 784)
SH="${SH}mouse_move 0 -28;mouse_button 1;mouse_button 0;waitfor:shell: shut down;"

Q="-cpu max -display none -no-reboot -net none -m 512 -smp 4 -serial stdio -device isa-debug-exit,iobase=0xf4,iosize=0x04"
USB="-device qemu-xhci,id=xhci -drive if=none,id=usbstick,format=raw,readonly=on,file=$T/a.img -device usb-storage,bus=xhci.0,drive=usbstick,bootindex=1 -device usb-hub,id=hub,bus=xhci.0,port=3 -device usb-kbd,bus=xhci.0,port=3.1 -device usb-mouse,bus=xhci.0,port=3.2"
DISKS="-drive if=none,id=nv,format=raw,file=$T/nvme.img -device nvme,serial=TESTNVME,drive=nv -drive if=none,id=ah,format=raw,file=$T/ahci.img -device ich9-ahci,id=ahci -device ide-hd,bus=ahci.0,drive=ah"
cp $OVMF_VARS $T/vars.fd
UEFI="-machine q35 -drive if=pflash,format=raw,readonly=on,file=$OVMF_CODE -drive if=pflash,format=raw,file=$T/vars.fd"

EXPECT="multiboot2 (UEFI)|ramdisk: |FAT32: ESP at LBA 34|Incudela FS: RAM-backed /data ready|xHCI: USB hub on port |xHCI: HID boot keyboard: interface |xHCI: HID boot mouse: interface |realhw (incudela.realhw): |desktop: launcher programs: deskpad term files editor|desktop: input ready, mouse on|desktop: usb hid: kbd(slot | mouse(slot |key: scan code 1e|shell: start editor|editor: saved notes.txt (2 bytes)|shell: shut down|realhw: session ended cleanly; disks untouched; safe to power off|KERNEL OK"
FORGE_BOOT_NO_RETRY=1 FORGE_BOOT_INPUT="desktop: input ready|${SH%;}" $B usb-desktop-uefi $L/usb-desktop-uefi.log 300 "$EXPECT" "realhw:^KERNEL OK" -- $Q $UEFI $USB $DISKS

H_USB1=$(sha256sum < $T/a.img | awk '{print $1}')
H_NV1=$(sha256sum < $T/nvme.img | awk '{print $1}')
H_AH1=$(sha256sum < $T/ahci.img | awk '{print $1}')
if [ "$H_USB0" = "$H_USB1" ] && [ "$H_NV0" = "$H_NV1" ] && [ "$H_AH0" = "$H_AH1" ]; then
  echo "PASS os/usb-desktop-no-disk-writes (USB, NVMe and AHCI sha256 unchanged)"
else
  echo "FAIL os/usb-desktop-no-disk-writes (usb:$H_USB0/$H_USB1 nvme:$H_NV0/$H_NV1 ahci:$H_AH0/$H_AH1)"
fi
exit 0
