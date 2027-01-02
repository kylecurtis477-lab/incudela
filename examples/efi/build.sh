#!/bin/sh
# Build the Incudela UEFI loader (+ kernel) and a GPT test disk whose ESP holds it next to other loaders' directories.
set -e
cd "$(dirname "$0")"
B=../../build/efi; mkdir -p $B
../../build/cudc loader.cud $B/loader.s --fs-ssa $CUDC_FLAGS
../../build/fas -o $B/loader.o $B/loader.s
../../build/fld --format pe --subsystem 10 --image-base 0x10000000 -e efi_main -o $B/incudelax64.efi $B/loader.o
../kernel/build.sh >/dev/null
rm -f $B/esp.fat
# volume serial: tools/repro-mformat uses SOURCE_DATE_EPOCH when set (else random, like mformat)
../../tools/repro-mformat -C -F -c 1 -i $B/esp.fat -T 131072 -v FORGE_ESP ::
mmd -i $B/esp.fat ::/EFI ::/EFI/BOOT ::/EFI/Incudela ::/EFI/Microsoft ::/EFI/debian
# our loader lives in its own vendor directory; BOOT/BOOTX64.EFI is only the removable-media fallback for this test disk
mcopy -i $B/esp.fat $B/incudelax64.efi ::/EFI/Incudela/incudelax64.efi
mcopy -i $B/esp.fat ../../build/kernel/kernel.elf ::/EFI/Incudela/kernel.elf
mcopy -i $B/esp.fat ../../build/kernel/kernel-next.elf ::/EFI/Incudela/kernel-next.elf
mcopy -i $B/esp.fat ../../build/user/hello.elf ::/EFI/Incudela/init.elf
mmd -i $B/esp.fat ::/EFI/Incudela/bin ::/EFI/Incudela/docs ::/EFI/Incudela/mod ::/EFI/Incudela/lib
for m in hello badabi unresolved newer tty1 tty2 getpid2 unsealed tty1u tampered userimg; do mcopy -i $B/esp.fat ../../build/modules/$m.ko ::/EFI/Incudela/mod/$m.ko; done
for p in sh hello cat forktest fault blkd crash sum bg captest chantest sbtest grtest wxtest capdeny badptr sysfuzz syssoak sysfault kbdd kbdd2 nvmed nvmed2 gfxapp gfxdeny lxfbrun lxevrun deskpad term fstest editor files unsealed tampered forged hellov2 algbad proofset linuxabi osabi0 lxtest lxthreads lxfs lxexec lxsig lxipc lxwrite lxproc lxevdev; do mcopy -i $B/esp.fat ../../build/user/$p.elf ::/EFI/Incudela/bin/$p; done
mcopy -i $B/esp.fat ../../build/user/lxevdev.elf ::/EFI/Incudela/bin/lxevdevdeny
[ -f ../../build/user/busybox.elf ] && mcopy -i $B/esp.fat ../../build/user/busybox.elf ::/EFI/Incudela/bin/busybox
# next-0247/0248: slice 1 & 2 Linux shared-library / strict W^X test images (built with BusyBox)
for p in lxpie lxdyn lxdyntest lxwx; do [ -f ../../build/user/$p.elf ] && mcopy -i $B/esp.fat ../../build/user/$p.elf ::/EFI/Incudela/bin/$p; done
[ -f ../../build/user/lxinterp.elf ] && mcopy -i $B/esp.fat ../../build/user/lxinterp.elf ::/EFI/Incudela/lib/lxinterp
# next-0249/0250: pinned glibc 2.41 dynamic linker, libc, libfcodec.so, lxglibc and lxglibapp
[ -f ../../build/user/lxglibc.elf ] && mcopy -i $B/esp.fat ../../build/user/lxglibc.elf ::/EFI/Incudela/bin/lxglibc
[ -f ../../build/user/lxglibapp.elf ] && mcopy -i $B/esp.fat ../../build/user/lxglibapp.elf ::/EFI/Incudela/bin/lxglibapp
[ -f ../../build/user/lxdynapps.elf ] && mcopy -i $B/esp.fat ../../build/user/lxdynapps.elf ::/EFI/Incudela/bin/lxdynapps
[ -f ../../build/user/lxpthread.elf ] && mcopy -i $B/esp.fat ../../build/user/lxpthread.elf ::/EFI/Incudela/bin/lxpthread
# graphics-0258: the glibc /dev/fb0 client and the same image under a manifest without the display grant
[ -f ../../build/user/lxfb.elf ] && mcopy -i $B/esp.fat ../../build/user/lxfb.elf ::/EFI/Incudela/bin/lxfb
[ -f ../../build/user/lxfb.elf ] && mcopy -i $B/esp.fat ../../build/user/lxfb.elf ::/EFI/Incudela/bin/lxfbdeny
# linux-shm-0259: the glibc shared-memory client and the same image under a manifest without the /dev/shm grant
[ -f ../../build/user/lxshm.elf ] && mcopy -i $B/esp.fat ../../build/user/lxshm.elf ::/EFI/Incudela/bin/lxshm
[ -f ../../build/user/lxshm.elf ] && mcopy -i $B/esp.fat ../../build/user/lxshm.elf ::/EFI/Incudela/bin/lxshmdeny
[ -f ../../build/user/busybox-dyn.elf ] && mcopy -i $B/esp.fat ../../build/user/busybox-dyn.elf ::/EFI/Incudela/bin/busybox-dyn
[ -f ../../build/user/ld-linux-x86-64.so.2 ] && mcopy -i $B/esp.fat ../../build/user/ld-linux-x86-64.so.2 ::/EFI/Incudela/lib/ld-linux-x86-64.so.2
[ -f ../../build/user/libc.so.6 ] && mcopy -i $B/esp.fat ../../build/user/libc.so.6 ::/EFI/Incudela/lib/libc.so.6
[ -f ../../build/user/libm.so.6 ] && mcopy -i $B/esp.fat ../../build/user/libm.so.6 ::/EFI/Incudela/lib/libm.so.6
# linux-apps-0260: real dynamically linked Linux applications (Lua 5.4.7, SQLite 3.47.2, GNU grep 3.11, GNU Bash 5.2.37)
for p in lua sqlite3 grep bash; do [ -f ../../build/user/$p.elf ] && mcopy -i $B/esp.fat ../../build/user/$p.elf ::/EFI/Incudela/bin/$p; done
[ -f ../../build/user/libfcodec.so ] && mcopy -i $B/esp.fat ../../build/user/libfcodec.so ::/EFI/Incudela/lib/libfcodec.so
printf '\270\052\000\000\000\303' > $B/lxcode.bin
mcopy -i $B/esp.fat $B/lxcode.bin ::/EFI/Incudela/lib/lxcode.bin
rm -f $B/lxcode.bin
printf 'Forge long file name test: this file lives at \\EFI\\Incudela\\docs\\Long File Name Notes.txt\nIt spans more than one 13-character LFN entry and is read with open/read/stat/close.\n' > $B/notes.txt
mcopy -i $B/esp.fat $B/notes.txt "::/EFI/Incudela/docs/Long File Name Notes.txt"
python3 -c "import sys; sys.stdout.buffer.write(bytes((i * 7 + (i >> 9)) & 255 for i in range(98304)))" > $B/big.bin
mcopy -i $B/esp.fat $B/big.bin ::/EFI/Incudela/docs/big.bin
mcopy -i $B/esp.fat scripts/hello.sh ::/EFI/Incudela/docs/hello.sh
mcopy -i $B/esp.fat scripts/pipeline.sh ::/EFI/Incudela/docs/pipeline.sh
mcopy -i $B/esp.fat scripts/app_lua.lua ::/EFI/Incudela/docs/app_lua.lua
mcopy -i $B/esp.fat scripts/app_sqlite.sql ::/EFI/Incudela/docs/app_sqlite.sql
mcopy -i $B/esp.fat scripts/app_bash.sh ::/EFI/Incudela/docs/app_bash.sh
# a sealed copy under the docs grant, so ash can exec an external command without opening /efi/incudela/bin
[ -f ../../build/user/busybox.elf ] && mcopy -i $B/esp.fat ../../build/user/busybox.elf ::/EFI/Incudela/docs/busybox
[ -f ../../build/user/busybox-dyn.elf ] && mcopy -i $B/esp.fat ../../build/user/busybox-dyn.elf ::/EFI/Incudela/docs/busybox-dyn
mmd -i $B/esp.fat ::/EFI/Incudela/apps
for a in ../apps/*.mf; do mcopy -i $B/esp.fat $a ::/EFI/Incudela/apps/$(basename $a); done
mcopy -i $B/esp.fat ../apps/desktop.lst ::/EFI/Incudela/apps/desktop.lst  # desktop-0262: the launcher's programs
mcopy -i $B/esp.fat $B/incudelax64.efi ::/EFI/BOOT/BOOTX64.EFI
# GPT disk: mkgpt.cud (byte-identical to mkgpt.py with INCUDELA_GUID_SEED, tests/mkgpt)
../../build/cudc mkgpt.cud $B/mkgpt.s && ../../build/fas -o $B/mkgpt.o $B/mkgpt.s && ../../build/fld --base 0x100000000000 -o $B/mkgpt $B/mkgpt.o
$B/mkgpt $B/disk.img $B/esp.fat 128
echo "built $B/incudelax64.efi and $B/disk.img"
