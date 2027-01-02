#!/bin/bash
# tests/os/desktop.sh: screen steps 1-6 (examples/kernel/gfx.cudi, input.cudi, wm.cudi, appwin.cudi, panel.cudi), one result, os/desktop.
# GRUB (BIOS) boot with `incudela.desktop` on the multiboot2 command line: the kernel runs its self-tests (shell and
# kexec sessions are skipped in desktop mode), checks the gfx back buffer, draws the desktop (background, 8 colour
# bars, two text rows and a terminal that opens on the boot log) and presents it; from then on console text goes
# to serial and the terminal. The boot harness reads the terminal's last two rows back from the QEMU screendump
# (the desktop line, then KERNEL OK as a whole row, light 8x16 glyphs on the dark terminal), and the
# colour bars are checked pixel by pixel in the same screendump (build/os/desktop.ppm), so a wrong framebuffer
# byte order (red and blue swapped) fails. Step 4 (the compositor): the monitor moves the cursor onto the About
# window's title bar (under Help), presses, drags it 300 pixels right and releases, then sends a key; serial must
# show the focus change and the new position, and the screendump must show About's focused title bar on top of
# Help at the new place, Help's title bar (unfocused) where About no longer covers it, and terminal (not About's
# body) where About was.
# desktop-0257: serial must show "desktop: interrupts enabled on the desktop cpu" before "desktop: input ready";
# the kernel panics if the desktop CPU has IF=0 (NVMe MSI-X completions routed to cpu0 would never be delivered).
# Step 5: before the desktop starts, gfxdeny (manifest caps(fs)) must be refused a
# window and gfxapp (caps(gfx) only) opens one, draws in it and is refused a file and a foreign handle; its window
# (at 600,420) must show the first colour bar it drew and an unfocused title bar. Step 6 (the desktop shell, panel.cudi): after
# the drag the cursor goes down to the taskbar and presses About's button (About is focused, so it is minimized), opens
# the launcher with the Incudela button, chooses About Incudela (restored and raised, menu closed), then presses Help's
# button (Help raised); serial must show each step, and the screendump must show the taskbar, Help's button and
# title focused, Help on top of About, About's title unfocused and no launcher left on screen.
# graphics-0258 (Linux /dev/fb0): before the desktop starts, lxfbrun grants /efi/incudela/lib and /dev/fb0 and execs the
# dynamically linked glibc program lxfb in the compatibility sandbox; it must pass its 26 fbdev checks, and its 320x240
# surface must show as a fifth window (title, colour bars, gradient and pwrite row checked pixel by pixel). Approved addition: os/result-count went from 38 to 39 results.
# desktop-0261 (keyboard and mouse events for native apps, close and resize): before the desktop starts the kernel also
# starts deskpad (caps(gfx) only), which keeps running and opens two windows (Deskpad 360x200, Close me 200x60), so
# the desktop has 7 windows and the launcher 7 entries (its About entry is now at y 600). After choosing About the
# cursor clicks into Deskpad (focus and a click event at 179,84), types shift-h i x backspace shift-1 (Deskpad must
# report the text "Hi!"), presses Close me's close box (the program is asked and closes it), drags Deskpad's
# bottom-right grip 100,50 (resized to 455x245; the program redraws at the new size) and clicks inside it again
# (409,144), then raises Help from the taskbar and sends the key that ends the session. The screendump must show
# Deskpad's caret after the third character, the click marker, the status bar along the new bottom edge, its
# unfocused title and close box, Help's close box, and terminal where Close me was.
cd "$(dirname "$0")/../.."
Q="-cpu max -display none -no-reboot -net none -m 256 -smp 4 -serial stdio -device isa-debug-exit,iobase=0xf4,iosize=0x04"
L=build/os
B=$L/boot
T=$(mktemp -d /tmp/forge-desktop.XXXXXX)
trap 'rm -rf $T' EXIT
[ -x $B ] && [ -f $L/vdisk.img ] || { echo "FAIL os/desktop (needs tests/os/run.sh outputs)"; exit 0; }
cp -r build/kernel/iso $T/iso
# the key (`forge.desktop` before the Incudela rename, read until 0.22.0)
sed -i 's|multiboot2 /boot/kernel.elf$|multiboot2 /boot/kernel.elf incudela.desktop|' $T/iso/boot/grub/grub.cfg
grep -q 'incudela.desktop' $T/iso/boot/grub/grub.cfg || { echo "FAIL os/desktop (grub.cfg edit)"; exit 0; }
env -u SOURCE_DATE_EPOCH grub-mkrescue -o $T/desktop.iso $T/iso >/dev/null 2>&1 || { echo "FAIL os/desktop (grub-mkrescue)"; exit 0; }
VD="-drive file=$L/vdisk.img,format=raw,if=none,id=vd,readonly=on -device virtio-blk-pci,drive=vd"
rm -f $L/desktop.ppm
# step 6 path: (500,178) -> About's taskbar button (290,748), the Incudela button (44,748), the launcher's About
# Incudela entry (44,576), ... Help's taskbar button (477,752); PS/2 moves stay under 128 pixels per packet.
# desktop-0262: 7 windows do not fit 200-pixel buttons, so the taskbar narrows them to 124 (pitch 132: About's button
# at 228..351); once Close me is closed 6 remain (146, pitch 154: Help's at 404..549, About's at 250..395). The
# launcher lists 7 windows and Start deskpad (8 entries from y 540: About Incudela at 564..587).
# desktop-0263: with Start term the launcher has 9 entries from y 516 (About Incudela at 540..563, clicked at 552);
# its second opening has 8 (Start deskpad at 684..707, clicked at 696).
# desktop-0264: Start files and Start editor add two entries, so About Incudela, Start deskpad and Start term each
# move up 48 pixels (About clicked at 504, Start deskpad and Start term at 648); Shut down stays at 720.
SH=""
CX=500; CY=178
go() {
    while [ $CX -ne $1 ] || [ $CY -ne $2 ]; do
        dx=$(($1 - CX)); dy=$(($2 - CY))
        [ $dx -gt 100 ] && dx=100; [ $dx -lt -100 ] && dx=-100
        [ $dy -gt 100 ] && dy=100; [ $dy -lt -100 ] && dy=-100
        SH="${SH}mouse_move $dx $dy;"; CX=$((CX + dx)); CY=$((CY + dy))
    done
}
CLICK="mouse_button 1;mouse_button 0;"
go 290 748; SH="${SH}${CLICK}"
go 44 748; SH="${SH}${CLICK}"
go 44 504; SH="${SH}${CLICK}"
go 200 500; SH="${SH}${CLICK}sendkey shift-h;sendkey i;sendkey x;sendkey backspace;sendkey shift-1;"
go 213 646; SH="${SH}${CLICK}"
go 376 611; SH="${SH}mouse_button 1;"; go 476 661; SH="${SH}mouse_button 0;"
go 430 560; SH="${SH}${CLICK}"
# desktop-0262: open the launcher again (Close me is closed: 6 windows and Start deskpad, 7 entries from y 564) and
# start a second deskpad (its windows take entries 5 and 7: Deskpad at 20,519 after the taskbar clamp, Close me at
# 240,180); maximize that Deskpad (box 348..362 on its title), restore it from the box of the maximized 962x705
# window at 31,15 (959..973), press its close box (the program exits), close its orphaned Close me (box 425..439),
# then Alt+Tab twice: the lowest windows other than the terminal are Help, then gfxapp's, so Help is not focused
# when its taskbar button is pressed (raise, not minimize)
go 44 748; SH="${SH}${CLICK}"
go 44 648; SH="${SH}${CLICK}"
go 355 527; SH="${SH}${CLICK}"
go 966 23; SH="${SH}${CLICK}"
go 372 526; SH="${SH}${CLICK}waitfor:wm: closed Deskpad: type, click, resize;"
go 432 187; SH="${SH}${CLICK}sendkey alt-tab;sendkey alt-tab;"
go 477 752; SH="${SH}${CLICK}"
R=$(FORGE_BOOT_INPUT="desktop: input ready|mouse_move -104 -103;mouse_move -104 -103;mouse_move -104 0;mouse_button 1;mouse_move 100 0;mouse_move 100 0;mouse_move 100 0;mouse_button 0;${SH}sendkey a" $B desktop $L/desktop.log 200 "multiboot2 (BIOS)|shell and kexec sessions skipped: desktop mode (incudela.desktop)|gfxdeny: window denied|denied syscall 431: capability 'gfx' not declared in its manifest|denied syscall 2: capability 'fs' not declared in its manifest|gfxapp: window 1, 12 draws, open file denied, other handle refused|desktop app: gfxapp (pid |) drew 12 times into its 300x120 window; gfx without the cap, fs without the cap and another handle refused|lxfbrun: 2 grants (/efi/incudela/lib, /dev/fb0), exec lxfb in the compatibility sandbox|lxfb: PASS (26 checks)|desktop app: Linux lxfb drew its 320x240 /dev/fb0 surface (1280 bytes written, 2 presents)|desktop: gfx 1024x768 BGRX, self-test OK, |pixels presented, terminal 128x37, 7 windows|desktop: interrupts enabled on the desktop cpu|desktop: input ready, mouse on|mouse: buttons 1 at 200,178|wm: focus About Incudela|mouse: buttons 0 at 500,178|wm: About Incudela moved to 400,170|mouse: buttons 1 at 290,748|shell: About Incudela minimized|desktop: launcher programs: deskpad|shell: launcher open, 11 entries|shell: launch About Incudela|deskpad: 2 windows open, waiting for input|desktop app: deskpad (pid |) opened 2 windows (360x200 and 200x60) and waits for input|wm: focus Deskpad: type, click, resize|deskpad: click at 179,84|deskpad: text \"Hi!\"|wm: close requested: Close me|deskpad: closing its second window|wm: closed Close me|wm: Deskpad: type, click, resize resized to 455x245|deskpad: resized to 455x245|deskpad: click at 409,144|apps: | events delivered, 0 dropped, 5 windows opened, 1 started from the launcher|shell: launcher open, 10 entries|shell: start deskpad|wm: opened Deskpad: type, click, resize|wm: Deskpad: type, click, resize maximized to 960x688|deskpad: resized to 960x688|wm: Deskpad: type, click, resize restored to 360x200|deskpad: resized to 360x200|deskpad: closing, exiting|wm: closed Deskpad: type, click, resize|wm: alt+tab focus Help|shell: taskbar raise Help|key: scan code 1e|desktop: input events: |cursor at 477,752, dropped 0|raises, |damage repaints|shell: 1 launches, 1 minimized, 1 restored|KERNEL OK" "restored^KERNEL OK" -- $Q $VD -boot d -cdrom $T/desktop.iso)
case "$R" in PASS*) ;; *) echo "$R"; exit 0;; esac
# the colour bars: centre of bar i (of 8, across the full width, 96 pixels tall) must be the 0xRRGGBB it was drawn in
C=$(python3 - $L/desktop.ppm <<'P'
import sys
d = open(sys.argv[1], 'rb').read()
t = d.split(maxsplit=4)
w, h, px = int(t[1]), int(t[2]), t[4]
want = [0xFFFFFF, 0xFFFF00, 0x00FFFF, 0x00FF00, 0xFF00FF, 0xFF0000, 0x0000FF, 0x808080]
bw = min(w, 1024) // 8
bad = []
for i, c in enumerate(want):
    o = (48 * w + i * bw + bw // 2) * 3
    got = (px[o] << 16) | (px[o + 1] << 8) | px[o + 2]
    if got != c:
        bad.append('bar %d: %06x, want %06x' % (i, got, c))
def at(x, y):
    o = (y * w + x) * 3
    return (px[o] << 16) | (px[o + 1] << 8) | px[o + 2]
# step 4: About (focused title 3b6ea8) dragged to x=400 over Help; Help's title (unfocused 3a4250) left of it;
# About's old place shows the terminal, not About's body (2a3446)
# step 6: Help raised from the taskbar sits on top of About (focused title over About's body), About's title is
# unfocused; the taskbar shows the Incudela button, Help's button focused, About's not; the launcher is closed
for x, y, c, what in [(410, 175, 0x3A4250, 'About title at its new place'), (384, 252, 0x3B6EA8, 'Help title'),
                     (500, 252, 0x3B6EA8, 'Help title over About'),
                     (603, 422, 0x3A4250, 'app title'), (622, 497, 0xE04040, 'app bar 0 (drawn by gfxapp)'),
                     (1018, 750, 0x0C1220, 'taskbar'), (10, 744, 0x2D7D46, 'Incudela button'),
                     (520, 742, 0x3B6EA8, 'Help button (focused)'), (300, 742, 0x3A4250, 'About button'),
                     (1000, 742, 0x3A4250, 'sixth button (narrowed, all six fit)'),
                     # graphics-0258: the Linux /dev/fb0 window at (690,140): unfocused title, the 8 colour bars lxfb drew
                     # through its MAP_SHARED mapping (row 8), its red/green gradient (x 200, y 200) and the bottom row
                     # it wrote with pwrite (row 239); surface pixel (x, y) is at screen (691 + x, 156 + y)
                     (1000, 145, 0x3A4250, 'Linux fb0 title'),
                     (711, 164, 0xFF0000, 'fb0 bar 0'), (751, 164, 0x00FF00, 'fb0 bar 1'), (791, 164, 0x0000FF, 'fb0 bar 2'),
                     (831, 164, 0xFFFF00, 'fb0 bar 3'), (871, 164, 0x00FFFF, 'fb0 bar 4'), (911, 164, 0xFF00FF, 'fb0 bar 5'),
                     (951, 164, 0xFFFFFF, 'fb0 bar 6'), (991, 164, 0x000000, 'fb0 bar 7'),
                     (891, 356, 0x9FAB80, 'fb0 gradient'), (900, 395, 0xFFFFFF, 'fb0 pwrite row'),
                     # desktop-0261: Deskpad at (20,400), resized to 455x245 content (window 457x262): unfocused title and
                     # its close box; the caret after "Hi!" (content 32,24); the marker of the click at content 409,144;
                     # the status bar it drew along the new bottom edge (content rows 227-244); Help's close box
                     (440, 405, 0x3A4250, 'Deskpad title'), (461, 410, 0xB04848, 'Deskpad close box'),
                     (53, 448, 0xFFD040, 'Deskpad caret after Hi!'), (430, 560, 0x40E0A0, 'Deskpad click marker'),
                     (470, 650, 0x285A8C, 'Deskpad status bar at the new bottom'), (745, 258, 0xB04848, 'Help close box'),
                     # desktop-0262: the maximize box left of Deskpad's close box (it still runs)
                     (445, 410, 0x4A5A70, 'Deskpad maximize box')]:
    if at(x, y) != c:
        bad.append('%s (%d,%d): %06x, want %06x' % (what, x, y, at(x, y), c))
if at(110, 250) == 0x2A3446:
    bad.append('About body still at its old place (110,250)')
if at(100, 650) == 0x2A3446:
    bad.append('launcher still open (100,650)')
# desktop-0261: Close me (20,640, 202x77) was closed: no window body or its background there
if at(100, 690) in (0x2A3446, 0x503040):
    bad.append('Close me still on screen (100,690)')
# desktop-0262: the second deskpad's windows were closed (Deskpad at 20,519 and Close me at 240,180)
if at(100, 700) in (0x2A3446, 0x101828):
    bad.append('second Deskpad still on screen (100,700)')
if at(300, 220) == 0x503040:
    bad.append('second Close me still on screen (300,220)')
print('; '.join(bad) if bad else 'ok')
P
)
[ "$C" = ok ] || { echo "FAIL os/desktop (colour bars: $C)"; exit 0; }
# desktop-0262: a second boot with `incudela.desktop incudela.live`: the session has no time limit and a kernel-kept
# key does not end it (key a is echoed and the session goes on); it ends only from the launcher's last entry, Shut down
# (always at y 708..731, the launcher's bottom entry).
# desktop-0263 (the native terminal): before Shut down the launcher (7 windows, Start deskpad, Start term, Shut down:
# after Close me is closed: 9 entries, Start term still at 684..707 because the menu is bottom-aligned) starts term; its Terminal window (642x417 at 240,180) runs sh on a
# channel. Typed into it: hello (runs /efi/incudela/bin/hello), grants (refused: sh in a terminal holds only fs, spawn
# and ipc), ls /efi/incudela/bin (more rows than the window), then PgUp (23 rows back). Its close box (865..879)
# closes the channel: sh reads end of input and exits and term reaps it. A second term is started and runs hello, and
# stays open for the screendump (Terminal status bar and background checked); the launcher then has 11 entries.
cp -r build/kernel/iso $T/live
sed -i 's|multiboot2 /boot/kernel.elf$|multiboot2 /boot/kernel.elf incudela.desktop incudela.live|' $T/live/boot/grub/grub.cfg
grep -q 'incudela.desktop incudela.live' $T/live/boot/grub/grub.cfg || { echo "FAIL os/desktop (live grub.cfg edit)"; exit 0; }
env -u SOURCE_DATE_EPOCH grub-mkrescue -o $T/live.iso $T/live >/dev/null 2>&1 || { echo "FAIL os/desktop (live grub-mkrescue)"; exit 0; }
# type a line: QEMU key names for a-z, 0-9, space and /, then Enter
tk() { local t="$1" i c; for ((i = 0; i < ${#t}; i++)); do c="${t:i:1}"; case "$c" in " ") c=spc;; "/") c=slash;; esac; SH="${SH}sendkey $c;"; done; SH="${SH}sendkey ret;"; }
SH=""; CX=512; CY=384
SH="${SH}sendkey a;"
go 44 748; SH="${SH}${CLICK}"
go 44 648; SH="${SH}${CLICK}"
go 500 400; SH="${SH}${CLICK}"
tk hello; SH="${SH}waitfor:[hello exited;"
tk grants; SH="${SH}waitfor:sh: grants: denied;"
tk "ls /efi/incudela/bin"; SH="${SH}waitfor:  bash  ;"
SH="${SH}sendkey pgup;"
go 872 187; SH="${SH}${CLICK}"
# desktop-0263: the close box only asks the terminal. Under O0 the terminal can still be drawing the
# directory listing, so it handles that request later. Wait until serial shows "wm: closed Terminal":
# the program has closed its window and the slot is free, before the second terminal is launched.
SH="${SH}waitfor:wm: closed Terminal;"
go 44 748; SH="${SH}${CLICK}"
go 44 648; SH="${SH}${CLICK}"
go 500 400; SH="${SH}${CLICK}"
tk hello; SH="${SH}waitfor:hello from ring 3;"
# desktop-0263: close Close me now that both terminals have their slots, so KERNEL OK is uncovered
go 213 646; SH="${SH}${CLICK}"
SH="${SH}waitfor:wm: closed Close me;"
go 44 748; SH="${SH}${CLICK}"
go 44 720; SH="${SH}${CLICK}"
rm -f $L/desktop-live.ppm
RL=$(FORGE_BOOT_INPUT="desktop: input ready|${SH%;}" $B desktop-live $L/desktop-live.log 200 "multiboot2 (BIOS)|shell and kexec sessions skipped: desktop mode (incudela.desktop)|desktop: live session (incudela.live): runs until Shut down in the launcher|desktop: launcher programs: deskpad term files editor|desktop: input ready, mouse on|key: scan code 1e|shell: launcher open, 12 entries|shell: start term|wm: opened Terminal|term: sh started (pid |) on a channel, 80x24 text, 256 rows of scrollback|term| Incudela sh: builtins ls, wait|term| sh$ hello|term| hello from ring 3: Incudela user program, pid |term| sh$ grants|denied syscall 429: capability 'grant' not declared in its manifest|term| sh: grants: denied|term| sh$ ls /efi/incudela/bin|term|   hello  |term: scrollback at 23 rows back|wm: close requested: Terminal|term: closed; sh read end of input and exited, status 0|wm: closed Terminal|shell: launcher open, 12 entries|shell: shut down|desktop: live session ended from the launcher|apps: | 2 started from the launcher|desktop: input events: |KERNEL OK" "restored^KERNEL OK" -- $Q $VD -boot d -cdrom $T/live.iso)
case "$RL" in PASS*) ;; *) echo "FAIL os/desktop (live session: $RL)"; exit 0;; esac
# the second Terminal (240,180, content from 241,196) is still open: its status bar (content rows 384-399) and its
# background right of the text
CL=$(python3 - $L/desktop-live.ppm <<'P'
import sys
d = open(sys.argv[1], 'rb').read()
t = d.split(maxsplit=4)
w, h, px = int(t[1]), int(t[2]), t[4]
def at(x, y):
    o = (y * w + x) * 3
    return (px[o] << 16) | (px[o + 1] << 8) | px[o + 2]
bad = []
for x, y, c, what in [(700, 588, 0x285A8C, 'Terminal status bar'), (840, 500, 0x0C1018, 'Terminal background'),
                     (866, 183, 0xB04848, 'Terminal close box')]:
    if at(x, y) != c:
        bad.append('%s (%d,%d): %06x, want %06x' % (what, x, y, at(x, y), c))
print('; '.join(bad) if bad else 'ok')
P
)
[ "$CL" = ok ] || { echo "FAIL os/desktop (live screendump: $CL)"; exit 0; }
# desktop-0264: a third live boot with an explicitly created Incudela FS partition (16 MiB) on NVMe. The launcher
# (7 windows, Start deskpad, Start term, Start files, Start editor, Shut down: 12 entries from y 444) starts Files
# (Start files is always at y 672, Start editor at 696, Shut down at 720). Files (422x357 at 240,180) creates a.txt,
# renames it to b.txt and opens it in Text Editor (402x337 at 60,140). Closing the editor with unsaved changes asks
# first; Ctrl+S saves, and the saved text is reopened. Files deletes a second file after confirmation, refuses changes
# in the read-only system documents and opens app_bash.sh there read-only. The launcher then starts the editor itself,
# which saves notes.txt. Both windows stay open for the screendump; the host reads the saved files back from the disk.
[ -f build/efi/disk.img ] || { echo "FAIL os/desktop (files: needs build/efi/disk.img)"; exit 0; }
cp --sparse=always build/efi/disk.img $T/files-nv.img
python3 tools/incudela-part.py create $T/files-nv.img 16 --yes-add-incudela-partition > $T/files-part.out || { echo "FAIL os/desktop (files: data partition)"; exit 0; }
SH=""; CX=512; CY=384
SH="${SH}sendkey a;"
fc() { go $1 $2; SH="${SH}${CLICK}"; }
fk() { local k; for k in "$@"; do SH="${SH}sendkey $k;"; done; }
ft() { local t="$1" i c; for ((i = 0; i < ${#t}; i++)); do c="${t:i:1}"; [ "$c" = . ] && c=dot; SH="${SH}sendkey $c;"; done; }
fc 44 748; fc 44 672; SH="${SH}waitfor:wm: opened Files;"
fc 580 188
fk ctrl-n; ft a.txt; fk ret; SH="${SH}waitfor:files: created a.txt;"
fk ctrl-r backspace backspace backspace backspace backspace; ft b.txt; fk ret; SH="${SH}waitfor:files: renamed to b.txt;"
fk home ret; SH="${SH}waitfor:editor: ready b.txt;"
fc 150 148
ft hi; fk ret; ft there
fc 452 148; SH="${SH}waitfor:editor: unsaved changes;"
fc 150 148
fk ctrl-s; SH="${SH}waitfor:editor: saved b.txt (8 bytes);"
fc 452 148; SH="${SH}waitfor:wm: closed Text Editor;"
fc 580 188
fk home ret; SH="${SH}waitfor#2:editor: ready b.txt;"
fc 452 148; SH="${SH}waitfor#2:wm: closed Text Editor;"
fc 580 188
fk ctrl-n; ft z.txt; fk ret; SH="${SH}waitfor:files: created z.txt;"
fk end delete n delete y; SH="${SH}waitfor:files: deleted z.txt;"
fk tab home ctrl-n ret; SH="${SH}waitfor:editor: ready app_bash.sh;"
fc 150 148
fk x ctrl-s; SH="${SH}waitfor:editor: save refused app_bash.sh;"
fc 452 148; SH="${SH}waitfor#3:wm: closed Text Editor;"
fc 44 748; fc 44 696; SH="${SH}waitfor:editor: ready notes.txt;"
fc 150 148
ft ok; fk ctrl-s; SH="${SH}waitfor:editor: saved notes.txt (2 bytes);"
fc 213 646; SH="${SH}waitfor:wm: closed Close me;"
fc 44 748; fc 44 720
rm -f $L/desktop-files.ppm
RF=$(FORGE_BOOT_NO_RETRY=1 FORGE_BOOT_INPUT="desktop: input ready|${SH%;}" $B desktop-files $L/desktop-files.log 300 "multiboot2 (BIOS)|Incudela FS OK|desktop: launcher programs: deskpad term files editor|desktop: input ready, mouse on|key: scan code 1e|shell: launcher open, 12 entries|shell: start files| (files) runs with 2 manifest handles, no root capability|wm: opened Files|files: /data (0 entries)|files: created a.txt|files: renamed to b.txt|files: /data (1 entries)|files: opened b.txt| (editor) runs with 1 manifest handles, no root capability|wm: opened Text Editor|editor: opened b.txt|editor: unsaved changes|editor: saved b.txt (8 bytes)|wm: closed Text Editor|files: created z.txt|files: deleted z.txt|files: change refused in /efi/incudela/docs|files: opened app_bash.sh|editor: opened app_bash.sh|editor: save refused app_bash.sh|shell: start editor|editor: ready notes.txt|editor: saved notes.txt (2 bytes)|shell: launcher open, 13 entries|shell: shut down|desktop: live session ended from the launcher|apps: | 2 started from the launcher|KERNEL OK" "restored^KERNEL OK" -- $Q $VD -drive file=$T/files-nv.img,format=raw,if=none,id=fnv,cache=writethrough -device nvme,drive=fnv,serial=forge-nv1 -boot d -cdrom $T/live.iso)
case "$RF" in PASS*) ;; *) echo "FAIL os/desktop (files and editor: $RF)"; exit 0;; esac
CF=$(python3 - $L/desktop-files.log $L/desktop-files.ppm $T/files-nv.img <<'P'
import subprocess, sys
log = open(sys.argv[1], errors='replace').read()
bad = []
seq = ['shell: start files', 'files: /data (0 entries)', 'files: created a.txt', 'files: renamed to b.txt',
       'files: opened b.txt', 'editor: opened b.txt', 'editor: unsaved changes', 'editor: saved b.txt (8 bytes)',
       'wm: closed Text Editor', 'editor: opened b.txt', 'files: created z.txt', 'files: deleted z.txt',
       'files: change refused in /efi/incudela/docs', 'editor: opened app_bash.sh',
       'editor: save refused app_bash.sh', 'shell: start editor', 'editor: saved notes.txt (2 bytes)',
       'shell: shut down']
pos = 0
for m in seq:
    i = log.find(m, pos)
    if i < 0:
        bad.append('missing or out of order: ' + m)
        break
    pos = i + len(m)
if log.count('wm: closed Text Editor') != 3:
    bad.append('Text Editor did not close exactly three times')
for m in ['desktop: manifest refused', 'files: open failed', 'files: create refused', 'editor: save failed']:
    if m in log:
        bad.append('unexpected: ' + m)
d = open(sys.argv[2], 'rb').read()
t = d.split(maxsplit=4)
w, h, px = int(t[1]), int(t[2]), t[4]
def at(x, y):
    o = (y * w + x) * 3
    return (px[o] << 16) | (px[o + 1] << 8) | px[o + 2]
for x, y, c, what in [(640, 525, 0x285A8C, 'Files status bar'), (640, 450, 0x101828, 'Files background'),
                     (440, 465, 0x285A8C, 'Text Editor status bar'), (440, 400, 0x101828, 'Text Editor background'),
                     (646, 181, 0xB04848, 'Files close box'), (446, 141, 0xB04848, 'Text Editor close box')]:
    if at(x, y) != c:
        bad.append('%s (%d,%d): %06x, want %06x' % (what, x, y, at(x, y), c))
def disk(name):
    return subprocess.run(['python3', 'tools/incudela-part.py', 'read', sys.argv[3], name], capture_output=True)
for name, want in [('b.txt', b'hi\nthere'), ('notes.txt', b'ok')]:
    r = disk(name)
    if r.returncode != 0 or r.stdout != want:
        bad.append('disk /data/%s: %r, want %r' % (name, r.stdout, want))
for name in ['a.txt', 'z.txt']:
    if disk(name).returncode == 0:
        bad.append('disk /data/%s still exists' % name)
print('; '.join(bad) if bad else 'ok')
P
)
[ "$CF" = ok ] || { echo "FAIL os/desktop (files and editor: $CF)"; exit 0; }
# desktop-0265: a fourth live boot exercising daily-use polish: higher resolution (1280x800), the 16x32 large font
# (incudela.font=large), and USB HID keyboard + mouse through qemu-xhci (MSI-X vector 0x52).
# At 1280x800 with 2x font: taskbar height is 48 (y 752..799), Start button is x 4..163, launcher row height is 40
# (12 entries from y 268; Shut down is entry 11 at y 708..747).
cp -r build/kernel/iso $T/d5
sed -i 's|set gfxmode=1024x768x32,auto|set gfxmode=1280x800x32,auto|' $T/d5/boot/grub/grub.cfg
sed -i 's|multiboot2 /boot/kernel.elf$|multiboot2 /boot/kernel.elf incudela.desktop incudela.live incudela.font=large|' $T/d5/boot/grub/grub.cfg
grep -q 1280x800x32 $T/d5/boot/grub/grub.cfg || { echo "FAIL os/desktop (d5 gfxmode edit)"; exit 0; }
grep -q incudela.font=large $T/d5/boot/grub/grub.cfg || { echo "FAIL os/desktop (d5 grub.cfg edit)"; exit 0; }
# desktop-0265: GRUB ignores gfxmode/gfxpayload for the multiboot2 payload while the console is serial and
# honours the kernel's multiboot2 framebuffer request (1024x768). VBE lists 1280x800x32, and changing that
# request to 1280x800 makes the BIOS boot 1280x800. Patch only this ISO's kernel copy so other boots stay 1024x768.
python3 - $T/d5/boot/kernel.elf <<'PY' || { echo "FAIL os/desktop (d5 framebuffer request)"; exit 0; }
import sys
p = sys.argv[1]
b = bytearray(open(p, "rb").read())
old = bytes.fromhex("0500010014000000000400000003000020000000")
new = bytes.fromhex("0500010014000000000500002003000020000000")
i = b.find(old)
if i < 0 or b.find(old, i + 1) >= 0:
    sys.exit("multiboot2 framebuffer request 1024x768 not found exactly once")
b[i:i + len(old)] = new
open(p, "wb").write(b)
PY
env -u SOURCE_DATE_EPOCH grub-mkrescue -o $T/d5.iso $T/d5 >/dev/null 2>&1 || { echo "FAIL os/desktop (d5 grub-mkrescue)"; exit 0; }
SH=""; CX=640; CY=400
SH="${SH}waitfor:desktop: gfx 1280x800;"
SH="${SH}sendkey a;"
go 204 656; SH="${SH}${CLICK}waitfor:wm: closed Close me;"
go 80 776; SH="${SH}${CLICK}waitfor:shell: launcher open, 11 entries;"
go 80 728; SH="${SH}${CLICK}"
rm -f $L/desktop-d5.ppm
RD=$(FORGE_BOOT_NO_RETRY=1 FORGE_BOOT_INPUT="desktop: input ready|${SH%;}" $B desktop-d5 $L/desktop-d5.log 200 "multiboot2 (BIOS)|xHCI: HID boot keyboard: interface |xHCI: HID boot mouse: interface |xHCI: HID boot keyboard on MSI-X vector 0x52 -> cpu0|xHCI: HID pointer on MSI-X vector 0x52 -> cpu0|desktop: gfx 1280x800|desktop: font 16x32 (incudela.font=large)|desktop: input ready, mouse on|desktop: usb hid: kbd(slot | mouse(slot | msi-x|key: scan code 1e|shell: launcher open, 11 entries|shell: shut down|desktop: live session ended from the launcher|desktop: usb hid events: |KERNEL OK" "restored^KERNEL OK" -- $Q -M q35 $VD -device qemu-xhci,id=xh -device usb-kbd,bus=xh.0 -device usb-mouse,bus=xh.0 -boot d -cdrom $T/d5.iso)
case "$RD" in PASS*) ;; *) echo "FAIL os/desktop (d5 high-res/font/usb-hid: $RD)"; exit 0;; esac
CD=$(python3 - $L/desktop-d5.log $L/desktop-d5.ppm <<'P'
import re, sys
log = open(sys.argv[1], errors='replace').read()
bad = []
m = re.search(r'desktop: usb hid events: (\d+) keys, (\d+) pointer reports, (\d+) irqs', log)
if not m:
    bad.append('missing usb hid events summary')
else:
    k, p, ir = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if k < 1 or p < 4 or ir < 2:
        bad.append('low usb hid counts: keys=%d ptr=%d irqs=%d' % (k, p, ir))
d = open(sys.argv[2], 'rb').read()
t = d.split(maxsplit=4)
w, h, px = int(t[1]), int(t[2]), t[4]
if (w, h) != (1280, 800):
    bad.append('resolution %dx%d, want 1280x800' % (w, h))
else:
    def at(x, y):
        o = (y * w + x) * 3
        return (px[o] << 16) | (px[o + 1] << 8) | px[o + 2]
    for x, y, c, what in [(80, 48, 0xFFFFFF, 'bar 0'), (880, 48, 0xFF0000, 'bar 5'),
                         (1200, 48, 0x808080, 'bar 7'), (2, 776, 0x0C1220, '48px taskbar'),
                         (12, 776, 0x2D7D46, 'large Start button')]:
        if at(x, y) != c:
            bad.append('%s (%d,%d): %06x, want %06x' % (what, x, y, at(x, y), c))
print('; '.join(bad) if bad else 'ok')
P
)
[ "$CD" = ok ] || { echo "FAIL os/desktop (d5 screendump/usb: $CD)"; exit 0; }
# L1: a fifth desktop boot. lxevrun starts lxevdev, which checks evdev ioctls, stays idle while unfocused,
# then reads KEY_A and mouse events after the Linux /dev/fb0 window is focused. `|` cannot appear in waitfor.
cp -r build/kernel/iso $T/iso-l1
sed -i 's|multiboot2 /boot/kernel.elf$|multiboot2 /boot/kernel.elf incudela.desktop|' $T/iso-l1/boot/grub/grub.cfg
env -u SOURCE_DATE_EPOCH grub-mkrescue -o $T/desktop-l1.iso $T/iso-l1 >/dev/null 2>&1 || { echo "FAIL os/desktop (l1 grub-mkrescue)"; exit 0; }
SH=""
CX=512; CY=384
go 850 200; SH="${SH}${CLICK}sendkey a;mouse_move 20 10;${CLICK}waitfor:lxevdev: PASS;"
# end the boot-test session: a left press/release and a key the kernel desktop kept
SH="${SH}mouse_button 1;mouse_button 0;sendkey a"
RL1=$(FORGE_BOOT_INPUT="desktop: input ready|waitfor:lxevdev: ready;sendkey b;waitfor:lxevdev: unfocused idle;${SH}" $B desktop-l1 $L/desktop-l1.log 200 "multiboot2 (BIOS)|shell and kexec sessions skipped: desktop mode (incudela.desktop)|lxevrun: 4 grants (event0, event1, event2, /dev/fb0), exec lxevdev in the compatibility sandbox|lxevdev: ready|lxevdev: unfocused idle|lxevdev: PASS (|desktop: input ready, mouse on|KERNEL OK" "KERNEL OK" -- $Q $VD -boot d -cdrom $T/desktop-l1.iso)
case "$RL1" in PASS*) ;; *) echo "FAIL os/desktop (l1 evdev: $RL1)"; exit 0;; esac
echo "$R [8 colour bars exact, windows where dragged, app canvas, taskbar and launcher, deskpad input/resize/close, launcher start, maximize/restore, Alt+Tab; live session: terminal runs sh (hello, refused grants, scrollback, close), ended from the launcher; files: create, rename, delete, read-only refusal; editor saves and reopens; d5: 1280x800, 16x32 font, USB HID keyboard + mouse; l1: Linux evdev KEY_A and mouse while the fb0 window is focused]"
