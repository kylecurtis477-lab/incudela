#!/bin/bash
# Phase 8.7: NVMe, AHCI, xHCI, e1000 and virtio-net drivers on q35. NVMe I/O completions come by MSI-X
# (vector 0x53) and AHCI
# command completions by MSI (vector 0x54): for each, 8 more reads must each raise a completion interrupt. Both test disks are
# generated here, read through the drivers (LBA 0 hash must match), and must be byte-identical afterwards.
# The xHCI controller has a usb-kbd: the kernel reads its configuration descriptor and configures it as a HID boot
# keyboard (SET_CONFIGURATION, SET_PROTOCOL(boot), SET_IDLE(0)); the expected interface and endpoint are QEMU's.
# HID step 2: Configure Endpoint adds its interrupt IN endpoint, and the host types "forge usb" + Enter through the
# QEMU monitor; the kernel must decode exactly that text from the boot reports. HID step 3: the keyboard then
# moves to MSI-X and its keys feed the tty, so "hello usb" typed at the shell prompt must run hello.
# After hello exits, the host types "kexec next" the same way (USB sendkey). QEMU sendkey goes to
# usb-kbd, not PS/2, so this boot must not use the usual shell_test kbd_irqs check; the guest is
# stopped as soon as the successor prints "xHCI: MSI-X Enable on handoff: off" (xhci_init, when
# bi.kx_gen != 0, before later kexec_resume checks). That line is required: it only appears after
# a real kexec, and only if hw_quiesce left MSI-X Enable off. No new ESP file; os/kexec-old-to-new
# is unchanged.
# Each NIC resolves the user-network gateway 10.0.2.2 by ARP, pings it (ICMP echo, checked reply), then
# serves UDP echo on port 7. Each netdev forwards a free host UDP port to guest port 7, and a host-side
# sender waits for the NIC's "listening" line, then sends a datagram every 0.25 s (at most 60 tries) until
# the same bytes come back. The netdevs are restrict=off: slirp's restricted mode drops every guest UDP
# datagram except DHCP/TFTP, the echo replies to a hostfwd port included (with restrict=on the guest logs
# the echo and the host never receives it). The kernel only sends to the gateway, which slirp maps to the
# host's loopback.
# Diagnostics are written directly to durable storage from the start. An EXIT trap keeps every failed run,
# including early exits and catchable termination signals. See tests/os/drivers_support.py for the log layout.
cd "$(dirname "$0")/../.." || exit 1
. tests/os/frozen.sh
DRV_SLEEP=""
T=$(mktemp -d /tmp/forge-drv.XXXXXX) || exit 1
mkdir -p build/os || exit 1
D=$(mktemp -d "build/os/drivers-run-$(date +%Y%m%d-%H%M%S)-$$-XXXXXX") || exit 1
Q=""; H=""; KB=""; U0=""; U1=""; DRV_SUCCESS=0; Q_RC=""; H_RC=""; KB_RC=""
drv_note() { python3 -u tests/os/drivers_support.py event "$D" "$@" 2>/dev/null || true; }
drv_stop() {
    local p=$1
    [ -n "$p" ] || return 0
    kill "$p" 2>/dev/null || true
}
drv_finish() {
    local rc=$? code
    trap - EXIT
    trap '' INT TERM HUP
    # Only processes started by this invocation are stopped.
    [ -z "$DRV_SLEEP" ] || kill "$DRV_SLEEP" 2>/dev/null || true
    drv_stop "$Q"
    if [ -n "$Q" ]; then wait "$Q" 2>/dev/null; code=$?; [ -n "$Q_RC" ] || Q_RC=$code; fi
    drv_stop "$H"; drv_stop "$KB"
    if [ -n "$H" ]; then wait "$H" 2>/dev/null; code=$?; [ -n "$H_RC" ] || H_RC=$code; fi
    if [ -n "$KB" ]; then wait "$KB" 2>/dev/null; code=$?; [ -n "$KB_RC" ] || KB_RC=$code; fi
    if [ -n "$U0" ] && [ -n "$U1" ]; then
        python3 -u tests/os/drivers_support.py udp "$D" end "$U0" "$U1" 2>>"$D/supervisor.out" || true
    fi
    if python3 -u tests/os/drivers_support.py finish "$D" "$DRV_SUCCESS" "$rc" \
        "qemu_status=$Q_RC udp_status=$H_RC keyboard_status=$KB_RC"; then
        rm -rf "$T"
    else
        echo "FAIL os/drivers: [could not retain driver logs; see $D and $T]"
        rc=1
    fi
    exit "$rc"
}
trap drv_finish EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
python3 -u tests/os/drivers_support.py init "$D" || exit 1
python3 - "$T" <<'P'
import sys,hashlib
t=sys.argv[1]
def fnv(b):
    h=0xcbf29ce484222325
    for x in b: h=((h^x)*0x100000001b3)&0xffffffffffffffff
    return '%016x'%h
for n in ('nvme','ahci'):
    d=bytearray()
    i=0
    while len(d)<1<<20:
        d+=hashlib.sha256(b'forge-%s-%d'%(n.encode(),i)).digest(); i+=1
    d[:32]=('FORGE %s TEST DISK'%n.upper()).encode().ljust(32,b'.')
    open('%s/%s.img'%(t,n),'wb').write(d)
    open('%s/%s.h'%(t,n),'w').write(fnv(d[:4096]))
P
cp build/efi/disk.img $T/vdisk.img
(cd $T && sha256sum nvme.img ahci.img > before.sha)
cp "$T/before.sha" "$D/before.sha" 2>/dev/null || true
read U0 U1 <<PORTS
$(python3 -c 'import socket
s=[socket.socket(socket.AF_INET,socket.SOCK_DGRAM) for _ in "ab"]
[x.bind(("127.0.0.1",0)) for x in s]
print(*[x.getsockname()[1] for x in s])')
PORTS
drv_note "selected UDP ports: e1000=$U0 virtio-net=$U1"
python3 -u tests/os/drivers_support.py run "$D" 240 -- qemu-system-x86_64 -machine q35 -cpu max -display none -no-reboot -m 256 -smp 4 \
  -serial file:$D/serial.log -device isa-debug-exit,iobase=0xf4,iosize=0x04 \
  -drive file=$T/vdisk.img,format=raw,if=none,id=vd,readonly=on -device virtio-blk-pci,drive=vd \
  -boot d -cdrom build/kernel/forge.iso \
  -drive file=$T/nvme.img,format=raw,if=none,id=nv -device nvme,drive=nv,serial=forge-nv0 \
  -drive file=$T/ahci.img,format=raw,if=none,id=ad -device ide-hd,drive=ad,bus=ide.4 \
  -device qemu-xhci,id=xh -device usb-kbd,bus=xh.0 -monitor unix:$T/mon,server,nowait \
  -netdev user,id=n0,restrict=off,hostfwd=udp:127.0.0.1:$U0-:7 -device e1000,netdev=n0 \
  -netdev user,id=n1,restrict=off,hostfwd=udp:127.0.0.1:$U1-:7 -device virtio-net-pci,netdev=n1,disable-modern=on >>"$D/supervisor.out" 2>&1 &
Q=$!
python3 -u - $D/serial.log $U0 $U1 > "$D/udp.out" 2>&1 <<'U' &
import socket, sys, time
sys.dont_write_bytecode = True
sys.path.insert(0, "tests/os")
from drivers_support import Helper, marker
log, ports = sys.argv[1], [int(sys.argv[2]), int(sys.argv[3])]
h = Helper(log, "udp")
for dev, port in zip(["e1000", "virtio-net"], ports):
    want = ("%s: UDP echo: listening on 10.0.2.15:7" % dev).encode()
    if not h.wait(log, marker(want), dev + " UDP listening", 0.1):
        h.say("host: %s never listened" % dev)
        continue
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(0.25)
    for k in range(60):
        msg = b"forge udp echo via %s, try %d" % (dev.encode(), k + 1)
        h.log("sending %s UDP try %d to 127.0.0.1:%d" % (dev, k + 1, port))
        s.sendto(msg, ("127.0.0.1", port))
        try:
            got = s.recv(2048)
        except socket.timeout:
            h.log("%s UDP try %d received no reply" % (dev, k + 1))
            continue
        h.say("host: %s echoed %d bytes %s on try %d" % (dev, len(got), "identical" if got == msg else "DIFFERENT", k + 1))
        break
    else:
        h.say("host: %s no echo after 60 tries" % dev)
    s.close()
U
H=$!
# HID step 2: once the kernel polls the keyboard's interrupt endpoint, type "forge usb" + Enter through the
# monitor (sendkey goes to the usb-kbd, QEMU's active keyboard handler since the device was added)
python3 -u - $D/serial.log $T/mon > "$D/kbd.out" 2>&1 <<'K' &
import socket, sys, time
sys.dont_write_bytecode = True
sys.path.insert(0, "tests/os")
from drivers_support import Helper, marker, after_hello
log, mon = sys.argv[1], sys.argv[2]
h = Helper(log, "kbd")
want = b"xHCI: HID boot keyboard: waiting for key reports"
if not h.wait(log, marker(want), "keyboard polling", 0.05):
    h.say("host: keyboard never polled")
    sys.exit(0)
m = socket.socket(socket.AF_UNIX)
m.connect(mon)
def type_keys(keys):
    for k in keys.split():
        m.sendall(b"sendkey " + k.encode() + b"\n")
        h.log("sent key " + k)
        time.sleep(0.25)
type_keys("f o r g e spc u s b ret")
h.say("host: typed forge usb + ret on the usb-kbd")
# HID step 3: keys now arrive by MSI-X and go to the tty; type a shell command once the prompt is up
if not h.wait(log, marker(b"sh$ "), "shell prompt", 0.1, required=True):
    h.log("shell prompt absent; continuing with the existing hello input check")
type_keys("h e l l o spc u s b ret")
h.say("host: typed hello usb + ret at the shell prompt")
# wait for hello to finish and the prompt to return, then type kexec next (kernel-next.elf)
if not h.wait(log, after_hello, "shell prompt after hello usb", 0.1):
    h.say("host: no prompt after hello usb")
    sys.exit(0)
time.sleep(0.4)
type_keys("k e x e c spc n e x t ret")
h.say("host: typed kexec next + ret at the shell prompt")
K
KB=$!
python3 -u tests/os/drivers_support.py udp "$D" start "$U0" "$U1" 2>>"$D/supervisor.out" || true

drv_wait() {
    local cap=$1 pattern=$2 label=$3 found=0
    drv_note "main: waiting for $label ($cap s)"
    frz_start "$cap"
    while :; do
        if grep -aq -- "$pattern" "$D/serial.log" 2>/dev/null; then found=1; break; fi
        local previous=$FRZ_FROZEN
        frz_tick >> "$D/main.out"; local active=$?
        if [ "$FRZ_FROZEN" != "$previous" ]; then
            drv_note "main: $label: box frozen $FRZ_FROZEN ms in total, not counted"
        fi
        if [ "$active" != 0 ]; then
            if grep -aq -- "$pattern" "$D/serial.log" 2>/dev/null; then found=1; fi
            break
        fi
        drv_main_sleep
    done
    if [ "$found" = 1 ]; then
        drv_note "main: found $label; frozen=$FRZ_FROZEN ms"
    else
        drv_note "main: timed out waiting for $label; final check did not find it; frozen=$FRZ_FROZEN ms"
    fi
}
# A trap is handled immediately while bash waits for a background sleep.
drv_main_sleep() {
    local sleeper
    sleep 1 &
    sleeper=$!
    DRV_SLEEP=$sleeper
    wait "$sleeper"
    DRV_SLEEP=""
}
drv_wait 120 "hello: args = 'usb'" "hello usb"
# successor xhci_init prints this early; stop the guest then, before later kexec_resume checks
drv_wait 90 "xHCI: MSI-X Enable on handoff: off" "kexec handoff"
kill $Q 2>/dev/null; wait $Q 2>/dev/null; Q_RC=$?; Q=""
wait $H 2>/dev/null; H_RC=$?; H=""
wait $KB 2>/dev/null; KB_RC=$?; KB=""
S=$D/serial.log; ok=1; miss=""
for p in "NVMe: read LBA 0 (4096 bytes), fnv1a64=$(cat $T/nvme.h)" "NVMe: I/O completions on MSI-X vector 0x53 -> cpu0, sleeping reads" "NVMe: interrupt-driven reads OK (8 of 8, " "AHCI: read LBA 0 (4096 bytes), fnv1a64=$(cat $T/ahci.h)" "AHCI: command completions on MSI vector 0x54 -> cpu0, sleeping reads" "AHCI: interrupt-driven reads OK (8 of 8, " \
  "xHCI: command ring OK" "xHCI: Address Device OK" "xHCI: device descriptor: USB 0200" \
  "xHCI: HID boot keyboard: interface 0, interrupt IN endpoint 0x81, max packet 8" \
  "xHCI: SET_CONFIGURATION 1 OK, SET_PROTOCOL(boot) OK, SET_IDLE(0) OK" \
  "xHCI: Configure Endpoint OK: endpoint 0x81 -> DCI 3, interrupt IN, interval 2^" ", state running; 8 report TRBs queued" \
  ' errors, typed "forge usb" + Enter' \
  "xHCI: HID boot keyboard on MSI-X vector 0x52 -> cpu0; key presses go to the tty" "hello: args = 'usb'" \
  "xHCI: MSI-X Enable on handoff: off" \
  "e1000: ARP reply: 10.0.2.2 is at" "virtio-net: ARP reply: 10.0.2.2 is at" \
  "e1000: ICMP echo reply from 10.0.2.2: seq 1, 56 data bytes, checksums ok" \
  "virtio-net: ICMP echo reply from 10.0.2.2: seq 1, 56 data bytes, checksums ok" "out-of-window accesses 0" \
  "e1000: UDP echo: listening on 10.0.2.15:7" "virtio-net: UDP echo: listening on 10.0.2.15:7"; do
  grep -aqF "$p" $S || { ok=0; miss="$miss [$p]"; }
done
for d in e1000 virtio-net; do
  grep -aqE "^$d: UDP echo: [0-9]+ bytes from 10\.0\.2\.2:[0-9]+ echoed back \(IP \+ UDP checksums ok" $S || { ok=0; miss="$miss [$d UDP echo in the log]"; }
  grep -aqE "^host: $d echoed [0-9]+ bytes identical" "$D/udp.out" || { ok=0; miss="$miss [host: $(grep -a "$d" "$D/udp.out")]"; }
done
grep -aqF "host: typed kexec next + ret at the shell prompt" "$D/kbd.out" || { ok=0; miss="$miss [host: kexec next not typed]"; }
grep -aq PANIC $S && { ok=0; miss="$miss [panic]"; }
DRV_DRIVER_OK=$ok
if [ $ok = 1 ]; then echo "PASS os/drivers (NVMe (MSI-X completions), AHCI (MSI completions), xHCI + HID boot keyboard (key reports read, MSI-X keys into the shell), kexec next, xHCI MSI-X Enable on handoff: off, e1000, virtio-net; ARP + ICMP echo + UDP echo)"; else echo "FAIL os/drivers:$miss"; fi
if (cd $T && sha256sum -c --quiet before.sha); then
    DRV_DISK_OK=1
    echo "PASS os/drivers-no-disk-write"
else
    DRV_DISK_OK=0
    echo "FAIL os/drivers-no-disk-write"
fi
drv_note "results: os/drivers=$DRV_DRIVER_OK os/drivers-no-disk-write=$DRV_DISK_OK missing:$miss"
if [ "$DRV_DRIVER_OK" = 1 ] && [ "$DRV_DISK_OK" = 1 ]; then DRV_SUCCESS=1; fi
