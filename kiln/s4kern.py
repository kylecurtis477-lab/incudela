import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
import sys
K = (_KILN_REPO + '/examples/kernel/')

def rep(f, a, b):
    p = K + f
    s = open(p).read()
    c = s.count(a)
    if c != 1:
        sys.exit(f'count {c} in {f}: {a[:80]!r}')
    open(p, 'w').write(s.replace(a, b, 1))

# 1. gfx.cudi: add wm_lock, lock gfx_present, and sti() at top of desktop_show
rep('gfx.cudi',
'''gfx_presented: u64''',
'''gfx_presented: u64
wm_lock: u64''')

rep('gfx.cudi',
'''def gfx_present() -> u64:
# copy the damaged rectangle of the back buffer to the screen; returns the pixels copied
    if gfx_dx0 >= gfx_dx1 or gfx_dy0 >= gfx_dy1:
        return 0
    y = gfx_dy0
    while y < gfx_dy1:
        x = gfx_dx0
        while x < gfx_dx1:
            fb_px(y * fb_pitch + x * 4, gfx_px(u64(gfx_buf[y * gfx_w + x])))
            x += 1
        y += 1
    n = (gfx_dx1 - gfx_dx0) * (gfx_dy1 - gfx_dy0)
    gfx_presented += n
    gfx_dx0 = gfx_w
    gfx_dy0 = gfx_h
    gfx_dx1 = 0
    gfx_dy1 = 0
    return n''',
'''def gfx_present() -> u64:
# copy the damaged rectangle of the back buffer to the screen; returns the pixels copied
    f = irq_save()
    spin_lock(addr(wm_lock))
    if gfx_dx0 >= gfx_dx1 or gfx_dy0 >= gfx_dy1:
        spin_unlock(addr(wm_lock))
        irq_restore(f)
        return 0
    y = gfx_dy0
    while y < gfx_dy1:
        x = gfx_dx0
        while x < gfx_dx1:
            fb_px(y * fb_pitch + x * 4, gfx_px(u64(gfx_buf[y * gfx_w + x])))
            x += 1
        y += 1
    n = (gfx_dx1 - gfx_dx0) * (gfx_dy1 - gfx_dy0)
    gfx_presented += n
    gfx_dx0 = gfx_w
    gfx_dy0 = gfx_h
    gfx_dx1 = 0
    gfx_dy1 = 0
    spin_unlock(addr(wm_lock))
    irq_restore(f)
    return n''')

rep('gfx.cudi',
'''def desktop_show():
# the desktop: the terminal (step 2) opens on the boot log and receives console text from here on, then the
# compositor (step 4, wm.cudi) takes over the screen: desktop background (desk_bg), the terminal as window 0 and two
# floating windows, repainted by damage rectangles; then the input window (step 3)
    if gfx_init(bi.fb_format) == 0:''',
'''def desktop_show():
# the desktop: the terminal (step 2) opens on the boot log and receives console text from here on, then the
# compositor (step 4, wm.cudi) takes over the screen: desktop background (desk_bg), the terminal as window 0 and two
# floating windows, repainted by damage rectangles; then the input window (step 3)
    sti()  # Kiln stage 4: kernel.cud calls cli() before fb_consistent(); re-enable IRQs on cpu0 so NVMe MSI-X wakes sleeping reads
    if gfx_init(bi.fb_format) == 0:''')

# 2. wm.cudi: lock wm_paint, place larger app window cleanly on 1024x768 desktop
rep('wm.cudi',
'''def wm_paint(x0: u64, y0: u64, x1: u64, y1: u64):
# repaint the rectangle [x0, x1) x [y0, y1) from the models, bottom to top
    if x1 > gfx_w:
        x1 = gfx_w
    if y1 > gfx_h:
        y1 = gfx_h
    if x0 >= x1 or y0 >= y1:
        return
    gfx_clip(x0, y0, x1, y1)
    desk_bg(x0, y0, x1, y1)
    i: u64 = 0
    while i < wm_n:
        w = wm_z[i]
        if wm_meets(w, x0, y0, x1, y1) != 0:
            wm_draw(w)
        i += 1
    if pn_meets(x0, y0, x1, y1) != 0:
        pn_draw()
    if wm_cur != 0 and cur_x < x1 and cur_x + CUR_W > x0 and cur_y < y1 and cur_y + CUR_H > y0:
        wm_cur_draw()
    gfx_clip(0, 0, gfx_w, gfx_h)
    wm_paints += 1''',
'''def wm_paint(x0: u64, y0: u64, x1: u64, y1: u64):
# repaint the rectangle [x0, x1) x [y0, y1) from the models, bottom to top
    if x1 > gfx_w:
        x1 = gfx_w
    if y1 > gfx_h:
        y1 = gfx_h
    if x0 >= x1 or y0 >= y1:
        return
    f = irq_save()
    spin_lock(addr(wm_lock))
    gfx_clip(x0, y0, x1, y1)
    desk_bg(x0, y0, x1, y1)
    i: u64 = 0
    while i < wm_n:
        w = wm_z[i]
        if wm_meets(w, x0, y0, x1, y1) != 0:
            wm_draw(w)
        i += 1
    if pn_meets(x0, y0, x1, y1) != 0:
        pn_draw()
    if wm_cur != 0 and cur_x < x1 and cur_x + CUR_W > x0 and cur_y < y1 and cur_y + CUR_H > y0:
        wm_cur_draw()
    gfx_clip(0, 0, gfx_w, gfx_h)
    wm_paints += 1
    spin_unlock(addr(wm_lock))
    irq_restore(f)''')

rep('wm.cudi',
'''    if app_pid != 0:
        wm_add(WM_APP, 536, 384, app_w + 2, app_h + WM_TB + 1)  # Kiln stage 2: fully on screen above the taskbar''',
'''    if app_pid != 0:
        ax: u64 = 536
        ay: u64 = 384
        if app_w > 480:
            ax = 180
            ay = 148
        wm_add(WM_APP, ax, ay, app_w + 2, app_h + WM_TB + 1)  # Kiln stage 4: fits larger app window cleanly on 1024x768''')

# 3. appwin.cudi: raise app window limit to 800x560
rep('appwin.cudi',
'''APP_MAXW = 480  # Kiln: was 320
APP_MAXH = 320  # Kiln: was 160
app_buf: u32[153600]  # Kiln: was 51200''',
'''APP_MAXW = 800  # Kiln stage 4: was 480
APP_MAXH = 560  # Kiln stage 4: was 320
app_buf: u32[448000]  # Kiln stage 4: 800 * 560''')

print('patched kernel ok')
