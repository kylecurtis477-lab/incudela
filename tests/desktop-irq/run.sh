#!/bin/bash
# tests/desktop-irq/run.sh (desktop-0257): host-only source checks for the two desktop kernel fixes reported by
# REA (CPU 0 left with IF=0 for the desktop session; compositor drawing state shared without a lock).
# No QEMU: the runtime check is in tests/os/desktop.sh, which requires the kernel's
# "desktop: interrupts enabled on the desktop cpu" line (the kernel panics when the desktop CPU has IF=0).
# Checks:
#   sti-before-desktop   kernel.cud restores the interrupts saved before fb_consistent(), just before desktop_show()
#   if-check             desktop_input() reads RFLAGS and panics when IF (bit 9) is clear, and prints the enabled line
#   desktop-test-line    tests/os/desktop.sh expects "desktop: interrupts enabled on the desktop cpu"
#   wm-lock-paint        wm_paint() takes wm_lock with irq_save before gfx_clip and releases it on exit
#   wm-lock-present      gfx_present() takes wm_lock with irq_save and releases it on both returns
#   app-blit-snapshot    app_blit() copies the clip globals once and never reads them again
#   panic-no-terminal    panic() and forge_bounds_fail() clear gfx_on, so a failure inside wm_lock does not
#                        re-enter wm_paint (which would wait for the lock this CPU already holds)
#   race-*               deterministic interleavings of the extracted paint, blit and present functions (race.cud)
cd "$(dirname "$0")/../.."
fail=0
ok() { echo "PASS desktop-irq-$1"; }
bad() { echo "FAIL desktop-irq-$1: $2"; fail=1; }
K=examples/kernel

# irq_restore between the irq_save() before fb_consistent() and desktop_show()
if python3 - "$K/kernel.cud" <<'PY'
import sys
from pathlib import Path
s = Path(sys.argv[1]).read_text()
body = s.split("\ndef after_overflow():", 1)[1].split("\ndef ", 1)[0]
lines = [l for l in body.splitlines() if l.strip() and not l.lstrip().startswith("#")]
end = lines.index("        desktop_show()")
starts = [i for i in range(end) if lines[i] == "    fb_irq = irq_save()"]
if not starts:
    sys.exit(1)
seg = lines[starts[-1]:end]
checks = [i for i, l in enumerate(seg) if "fb_consistent()" in l]
good = (len(seg) >= 2 and checks and seg[-2:] == ["    if desktop_wanted() != 0:", "        irq_restore(fb_irq)"]
        and not any(l.strip() == "cli()" for l in seg[1:]))
sys.exit(0 if good else 1)
PY
then
    ok sti-before-desktop
else
    bad sti-before-desktop "no irq_restore(fb_irq) between the console check and desktop_show()"
fi

di=$(awk '/^def desktop_input/ { on = 1 } on && /^def / && !/^def desktop_input/ { exit } on' $K/input.cudi)
if echo "$di" | grep -q 'read_rflags() & 0x200' && echo "$di" | grep -q 'panic("desktop: interrupts disabled during the desktop session")' && echo "$di" | grep -q 'desktop: interrupts enabled on the desktop cpu'; then
    ok if-check
else
    bad if-check "desktop_input() does not check and report RFLAGS.IF"
fi

if grep -q 'desktop: interrupts enabled on the desktop cpu|desktop: input ready' tests/os/desktop.sh; then
    ok desktop-test-line
else
    bad desktop-test-line "tests/os/desktop.sh does not require the interrupts-enabled line"
fi

wp=$(awk '/^def wm_paint\(/ { on = 1; print; next } on && /^def / { exit } on' $K/wm.cudi)
lk=$(echo "$wp" | grep -n 'spin_lock(addr(wm_lock))' | head -1 | cut -d: -f1)
cl=$(echo "$wp" | grep -n 'gfx_clip(x0, y0, x1, y1)' | head -1 | cut -d: -f1)
if [ -n "$lk" ] && [ -n "$cl" ] && [ "$lk" -lt "$cl" ] && echo "$wp" | grep -q 'f = irq_save()' &&
   [ "$(echo "$wp" | grep -c 'spin_unlock(addr(wm_lock))')" = 1 ] && echo "$wp" | grep -q 'irq_restore(f)'; then
    ok wm-lock-paint
else
    bad wm-lock-paint "wm_paint() does not hold wm_lock (irq_save) across its repaint"
fi

gp=$(awk '/^def gfx_present/ { on = 1; print; next } on && /^def / { exit } on' $K/gfx.cudi)
if echo "$gp" | grep -q 'f = irq_save()' && [ "$(echo "$gp" | grep -c 'spin_lock(addr(wm_lock))')" = 1 ] &&
   [ "$(echo "$gp" | grep -c 'spin_unlock(addr(wm_lock))')" = 2 ] && [ "$(echo "$gp" | grep -c 'irq_restore(f)')" = 2 ]; then
    ok wm-lock-present
else
    bad wm-lock-present "gfx_present() does not take and release wm_lock on both returns"
fi

ab=$(awk '/^def app_blit/ { on = 1; print; next } on && /^def / { exit } on' $K/appwin.cudi)
snap=$(echo "$ab" | grep -n 'cy1 = gfx_cy1' | cut -d: -f1)
later=$(echo "$ab" | tail -n +"$((snap + 1))" | grep -c 'gfx_c[xy][01]')
if [ -n "$snap" ] && [ "$later" = 0 ] && echo "$ab" | grep -q 'cx0 = gfx_cx0' && echo "$ab" | grep -q 'cy0 = gfx_cy0' && echo "$ab" | grep -q 'cx1 = gfx_cx1'; then
    ok app-blit-snapshot
else
    bad app-blit-snapshot "app_blit() reads the clip globals more than once"
fi

pn=$(awk '/^def panic\(/ { on = 1; print; next } on && /^def / { exit } on' $K/console.cudi)
bf=$(awk '/^def forge_bounds_fail/ { on = 1; print; next } on && /^def / { exit } on' $K/console.cudi)
if echo "$pn" | grep -q 'gfx_on = 0' && echo "$bf" | grep -q 'gfx_on = 0'; then
    ok panic-no-terminal
else
    bad panic-no-terminal "panic() or forge_bounds_fail() still prints through the desktop terminal"
fi
# deterministic interleavings of the real wm_paint, app_blit and gfx_present
if ! python3 tests/desktop-irq/generate.py; then
    bad race-extract "could not extract compositor functions"
else
    for flags in "" "--fs-opt" "--fs-ssa" "-O0" "-g --fs-ssa"; do
        nm=default
        [ -n "$flags" ] && nm=$(echo "$flags" | tr ' ' '_')
        rm -f build/desktop-irq/t
        if build/cudc tests/desktop-irq/race.cud build/desktop-irq/t.s $flags $CUDC_FLAGS > build/desktop-irq/err.txt 2>&1 &&
           build/fas -o build/desktop-irq/t.o build/desktop-irq/t.s >> build/desktop-irq/err.txt 2>&1 &&
           build/fld -o build/desktop-irq/t build/desktop-irq/t.o >> build/desktop-irq/err.txt 2>&1; then
            out=$(build/desktop-irq/t 2>&1); rc=$?
            if [ "$rc" = 0 ] && [ "$out" = "desktop race ok" ]; then
                ok "race-$nm"
            else
                bad "race-$nm" "exit $rc: $out"
            fi
        else
            bad "race-$nm" "$(cat build/desktop-irq/err.txt)"
        fi
    done
fi
exit $fail
