#!/bin/bash
# Phase 7.3: DWARF line tables. The kernel built with `cudc -g` (fas + fld --format kernel keep
# .debug_abbrev/.debug_info/.debug_ranges/.debug_line) boots under QEMU with its gdbstub; gdb loads
# the symbols at the image-KASLR slide the kernel logs, breaks at `schedule`, and must report the
# Forge source file and line, and show that source line.
# Needs the user programs and modules built (examples/kernel/build.sh) and gdb (GDB=... to override).
cd "$(dirname "$0")/../.."
# gdb must be built with XML support (QEMU describes the x86-64 registers in XML target descriptions)
GDB=${GDB:-$(command -v gdb || echo $HOME/gdbd/bin/gdb)}
if [ ! -x "$GDB" ]; then echo "SKIP dwarf/gdb-schedule (no gdb)"; exit 0; fi
D=build/dwarf; mkdir -p $D/iso/boot/grub
fail() { echo "FAIL dwarf/$1"; pkill -f "qemu-system.*$D/forge-g.iso" 2>/dev/null; exit 0; }
# the -g kernel gets the flags examples/kernel/build.cud gives build/kernel (--fs-ssa then $CUDC_FLAGS, or
# $CUDC_FLAGS alone when it has -O0), so image-unchanged-by-g compares like with like at O2 and O0
KF=--fs-ssa; case " $CUDC_FLAGS " in *" -O0 "*) KF= ;; esac
(cd examples/kernel && ../../build/cudc kernel.cud ../../$D/kernel.s $KF $CUDC_FLAGS -g) || fail "build (cudc -g)"
build/fas -I build/user -o $D/kernel.o $D/kernel.s || fail "build (fas)"
build/fld --format kernel -o $D/kernel.elf $D/kernel.o || fail "build (fld)"
# -g changes only the debug sections: the loaded image equals the normal build's. memimg always exits 0 and
# prints SAME or DIFF, so the test reads that line (inv234: checking only the exit status passed on DIFF since
# the test was written; the -g kernel's text was 0x110 bytes longer under --fs-ssa)
{ build/cudc tests/fld/memimg.cud $D/memimg.s && build/fas -o $D/memimg.o $D/memimg.s && build/fld --base 0x100000000000 -o $D/memimg $D/memimg.o; } || fail "build (memimg)"
MI=$($D/memimg $D/kernel.elf build/kernel/kernel.elf 2>&1)
echo "$MI" | grep -q '^SAME ' && echo "PASS dwarf/image-unchanged-by-g" || echo "FAIL dwarf/image-unchanged-by-g ($(echo "$MI" | tr '\n' ' ' | cut -c1-300))"
# Require the line of thread_adopt's ownership assignment (sched.cudi:160 after slice 5 added three Thread fields).
# Derive it from that exact statement, like the gdb check below; a missing or ambiguous statement fails.
ADOPT_LINE=$(awk '/^def thread_adopt\(/ {inside=1; next} inside && /^(def |@unsafe)/ {inside=0} inside && $0 == "    t.rq_owned = 1" {n++; line=NR} END {if (n == 1) print line}' examples/kernel/sched.cudi)
[ -n "$ADOPT_LINE" ] && readelf --debug-dump=decodedline $D/kernel.elf 2>&1 | grep -q "^sched.cudi  *$ADOPT_LINE " && echo "PASS dwarf/line-table (readelf decodes sched.cudi:$ADOPT_LINE)" || echo "FAIL dwarf/line-table"
cp $D/kernel.elf $D/iso/boot/kernel.elf && cp examples/kernel/grub.cfg $D/iso/boot/grub/grub.cfg
grub-mkrescue -o $D/forge-g.iso $D/iso >/dev/null 2>&1 || fail "iso"
PORT=$((20000 + RANDOM % 20000))
cp build/efi/disk.img $D/vdisk.img
rm -f $D/serial.log
qemu-system-x86_64 -cpu max -display none -no-reboot -net none -m 256 -smp 4 -serial file:$D/serial.log \
  -device isa-debug-exit,iobase=0xf4,iosize=0x04 -gdb tcp:127.0.0.1:$PORT \
  -drive file=$D/vdisk.img,format=raw,if=none,id=vd,readonly=on -device virtio-blk-pci,drive=vd \
  -boot d -cdrom $D/forge-g.iso > /dev/null 2>&1 &
QP=$!
SL=""
for i in $(seq 1 600); do
  SL=$(grep -ao 'KASLR: kernel image at 0x[0-9a-f]* (slide 0x[0-9a-f]*' $D/serial.log 2>/dev/null | sed 's/.*slide //')
  [ -n "$SL" ] && break; sleep 0.1
done
[ -n "$SL" ] || { kill $QP; fail "gdb-schedule (no KASLR line on serial)"; }
timeout 60 "$GDB" -nx -batch -ex "set pagination off" -ex "directory examples/kernel" \
  -ex "symbol-file -o $SL $D/kernel.elf" -ex "target remote 127.0.0.1:$PORT" \
  -ex "hbreak schedule" -ex "continue" -ex "info line *\$pc" -ex "frame" -ex "delete" -ex "kill" > $D/gdb.log 2>&1
kill $QP 2>/dev/null; wait $QP 2>/dev/null
SRC=$(grep -n "^def schedule(" examples/kernel/sched.cudi | cut -d: -f1)
FIRST=$(awk -v s=$SRC 'NR>s && $0 !~ /^ *#/ && $0 ~ /[^ ]/ {print NR; exit}' examples/kernel/sched.cudi)
TXT=$(sed -n "${FIRST}p" examples/kernel/sched.cudi | sed 's/^ *//')
if grep -q "Breakpoint 1, schedule (" $D/gdb.log && grep -q "sched.cudi:$FIRST" $D/gdb.log && grep -qF "$TXT" $D/gdb.log; then
  echo "PASS dwarf/gdb-schedule (slide $SL: stopped at sched.cudi:$FIRST, source line shown)"
else
  echo "FAIL dwarf/gdb-schedule (see $D/gdb.log)"
fi
