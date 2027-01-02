import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
import sys

# 1. input.cudi: wrap desktop: input ready print in con_lock so it never interleaves with Kiln startup output
p_inp = (_KILN_REPO + '/examples/kernel/input.cudi')
s_inp = open(p_inp).read()
a_inp = '''    puts("desktop: input ready, mouse ")
    if ms_ready != 0:
        puts("on\\n")
    else:
        puts("not answering\\n")'''
b_inp = '''    f_con = irq_save()
    spin_lock(addr(con_lock))
    puts("desktop: input ready, mouse ")
    if ms_ready != 0:
        puts("on\\n")
    else:
        puts("not answering\\n")
    spin_unlock(addr(con_lock))
    irq_restore(f_con)'''
assert s_inp.count(a_inp) == 1, 'input.cudi mismatch'
open(p_inp, 'w').write(s_inp.replace(a_inp, b_inp, 1))

# 2. kiln.cud: stage 4 polish, 800x560 layout, faster edge-AA & viewport-only clear, crisp text, panel load_armed cancel
p = (_KILN_REPO + '/examples/user/kiln.cud')
s = open(p).read()

def rep(a, b):
    global s
    c = s.count(a)
    if c != 1:
        sys.exit(f'count {c} in kiln.cud: {a[:80]!r}')
    s = s.replace(a, b, 1)

rep('''KW = 480
KH = 320
SW = 480   # stage 3: render at native resolution; antialiasing is a post-process
SH = 320
PANEL = 124
TOPBAR = 22
STATUS_H = 18''',
'''KW = 800
KH = 560
SW = 800   # stage 4: larger native-resolution window with fast edge-AA
SH = 560
PANEL = 188
TOPBAR = 32
STATUS_H = 26
PROFILE: u64 = 0''')

rep('''@unsafe
def clear_ss():
    fp: ptr[u32] = ptr[u32](ss)
    zp: ptr[f64] = ptr[f64](zb)
    y: u64 = 0
    while y < SH:
        t: f64 = f64(y) / f64(SH)
        r: u64 = u64(34.0 + 22.0 * t)
        g: u64 = u64(38.0 + 24.0 * t)
        b: u64 = u64(50.0 + 26.0 * t)
        col = u32((r << 16) | (g << 8) | b)
        x: u64 = 0
        while x < SW:
            fp[y * SW + x] = col
            zp[y * SW + x] = 1.0e30
            x += 1
        y += 1''',
'''@unsafe
def clear_ss():
    fp: ptr[u32] = ptr[u32](ss)
    zp: ptr[f64] = ptr[f64](zb)
    y: u64 = TOPBAR
    y1: u64 = SH - STATUS_H
    vh: f64 = f64(y1 - TOPBAR)
    while y < y1:
        t: f64 = f64(y - TOPBAR) / vh
        r: u64 = u64(30.0 + 22.0 * t)
        g: u64 = u64(34.0 + 24.0 * t)
        b: u64 = u64(46.0 + 26.0 * t)
        col = u32((r << 16) | (g << 8) | b)
        row = y * SW
        x: u64 = PANEL
        while x < SW:
            fp[row + x] = col
            zp[row + x] = 1.0e30
            x += 1
        y += 1''')

rep('''    c_focal = f64(SH) * 1.2
    # centre the view in the viewport area right of the panel
    c_cx = f64(SW) / 2.0 + f64(PANEL)
    c_cy = f64(SH) / 2.0 + f64(TOPBAR) - f64(STATUS_H) / 2.0''',
'''    c_focal = f64(SH - TOPBAR - STATUS_H) * 1.25
    # centre the view in the viewport area right of the panel
    c_cx = f64(PANEL + SW) / 2.0
    c_cy = f64(TOPBAR + SH - STATUS_H) / 2.0''')

rep('''@unsafe
def downsample():
# copy the frame, then smooth only pixels that sit on an edge (differ from a neighbour by more than a threshold)
    fp: ptr[u32] = ptr[u32](fb)
    sp2: ptr[u32] = ptr[u32](ss)
    i: u64 = 0
    while i < KW * KH:
        fp[i] = sp2[i]
        i += 1
    if aa_on == 0:
        return
    y: u64 = 1
    while y < KH - 1:
        x: u64 = 1
        while x < KW - 1:
            c = u64(sp2[y * KW + x])
            l = u64(sp2[y * KW + x - 1])
            r = u64(sp2[y * KW + x + 1])
            u = u64(sp2[(y - 1) * KW + x])
            d = u64(sp2[(y + 1) * KW + x])
            edge: u64 = 0
            if cdiff(c, l) > 28 or cdiff(c, r) > 28 or cdiff(c, u) > 28 or cdiff(c, d) > 28:
                edge = 1
            if edge != 0:
                rr = (((c >> 16) & 255) * 4 + ((l >> 16) & 255) + ((r >> 16) & 255) + ((u >> 16) & 255) + ((d >> 16) & 255)) / 8
                gg = (((c >> 8) & 255) * 4 + ((l >> 8) & 255) + ((r >> 8) & 255) + ((u >> 8) & 255) + ((d >> 8) & 255)) / 8
                bb = ((c & 255) * 4 + (l & 255) + (r & 255) + (u & 255) + (d & 255)) / 8
                fp[y * KW + x] = u32((rr << 16) | (gg << 8) | bb)
            x += 1
        y += 1''',
'''@unsafe
def downsample():
# copy the viewport, then smooth only pixels on an edge; high-nibble test skips flat/gradient interiors
    fp: ptr[u32] = ptr[u32](fb)
    sp2: ptr[u32] = ptr[u32](ss)
    y0: u64 = TOPBAR
    y1: u64 = KH - STATUS_H
    y: u64 = y0
    while y < y1:
        row = y * KW
        x: u64 = PANEL
        while x < KW:
            fp[row + x] = sp2[row + x]
            x += 1
        y += 1
    if aa_on == 0:
        return
    y = y0 + 1
    while y < y1 - 1:
        row = y * KW
        x = PANEL + 1
        while x < KW - 1:
            idx = row + x
            c = u64(sp2[idx])
            l = u64(sp2[idx - 1])
            r = u64(sp2[idx + 1])
            u = u64(sp2[idx - KW])
            d = u64(sp2[idx + KW])
            if (((c ^ l) | (c ^ r) | (c ^ u) | (c ^ d)) & 0xF0F0F0) != 0:
                if cdiff(c, l) > 28 or cdiff(c, r) > 28 or cdiff(c, u) > 28 or cdiff(c, d) > 28:
                    rr = (((c >> 16) & 255) * 4 + ((l >> 16) & 255) + ((r >> 16) & 255) + ((u >> 16) & 255) + ((d >> 16) & 255)) >> 3
                    gg = (((c >> 8) & 255) * 4 + ((l >> 8) & 255) + ((r >> 8) & 255) + ((u >> 8) & 255) + ((d >> 8) & 255)) >> 3
                    bb = ((c & 255) * 4 + (l & 255) + (r & 255) + (u & 255) + (d & 255)) >> 3
                    fp[idx] = u32((rr << 16) | (gg << 8) | bb)
            x += 1
        y += 1''')

rep('''@unsafe
def draw_text(x0: u64, y0: u64, s: ptr[u8], c: u64):
    fp: ptr[u32] = ptr[u32](fb)
    i: u64 = 0
    while mem_get8(u64(s) + i) != 0 and i < 120:
        ch = mem_get8(u64(s) + i)
        if ch >= 128:
            ch = 63
        r: u64 = 0
        while r < 7:
            bits = u64(font[ch * 7 + r])
            k: u64 = 0
            while k < 5:
                if ((bits >> (4 - k)) & 1) != 0:
                    x = x0 + i * 6 + k
                    y = y0 + r
                    if x < KW and y < KH:
                        fp[y * KW + x] = u32(c)
                k += 1
            r += 1
        i += 1''',
'''@unsafe
def draw_text(x0: u64, y0: u64, s: ptr[u8], c: u64):
    fp: ptr[u32] = ptr[u32](fb)
    i: u64 = 0
    while mem_get8(u64(s) + i) != 0 and i < 120:
        ch = mem_get8(u64(s) + i)
        if ch >= 128:
            ch = 63
        r: u64 = 0
        while r < 7:
            bits = u64(font[ch * 7 + r])
            k: u64 = 0
            while k < 5:
                if ((bits >> (4 - k)) & 1) != 0:
                    x = x0 + i * 7 + k
                    y = y0 + r
                    if x < KW and y < KH:
                        fp[y * KW + x] = u32(c)
                k += 1
            r += 1
        i += 1

@unsafe
def draw_text2(x0: u64, y0: u64, s: ptr[u8], c: u64):
    fp: ptr[u32] = ptr[u32](fb)
    i: u64 = 0
    while mem_get8(u64(s) + i) != 0 and i < 40:
        ch = mem_get8(u64(s) + i)
        if ch >= 128:
            ch = 63
        r: u64 = 0
        while r < 7:
            bits = u64(font[ch * 7 + r])
            k: u64 = 0
            while k < 5:
                if ((bits >> (4 - k)) & 1) != 0:
                    x = x0 + i * 12 + k * 2
                    y = y0 + r * 2
                    if x + 1 < KW and y + 1 < KH:
                        fp[y * KW + x] = u32(c)
                        fp[y * KW + x + 1] = u32(c)
                        fp[(y + 1) * KW + x] = u32(c)
                        fp[(y + 1) * KW + x + 1] = u32(c)
                k += 1
            r += 1
        i += 1''')

rep('''# panel buttons: x, y, w, h, id
NB = 12
btn_x: u64[12] = [6, 64, 6, 64, 6, 64, 6, 64, 6, 64, 6, 64]
btn_y: u64[12] = [40, 40, 58, 58, 94, 94, 112, 112, 148, 148, 166, 166]
btn_id: u64[12] = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]''',
'''# panel buttons: x, y, w=80, h=24, id
NB = 12
BTN_W = 80
BTN_H = 24
btn_x: u64[12] = [10, 98, 10, 98, 10, 98, 10, 98, 10, 98, 10, 98]
btn_y: u64[12] = [58, 58, 88, 88, 140, 140, 170, 170, 222, 222, 252, 252]
btn_id: u64[12] = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]''')

rep('''@unsafe
def text_w(s: ptr[u8]) -> u64:
    i: u64 = 0
    while mem_get8(u64(s) + i) != 0:
        i += 1
    return i * 6''',
'''@unsafe
def text_w(s: ptr[u8]) -> u64:
    i: u64 = 0
    while mem_get8(u64(s) + i) != 0:
        i += 1
    return i * 7''')

rep('''@unsafe
def draw_ui():
    rect(0, 0, KW, TOPBAR, C_BAR)
    rect(0, TOPBAR, KW, 1, C_LINE)
    draw_text(8, 7, "Kiln", C_ACCENT)
    draw_text(38, 7, "journal modeler", C_DIM)
    p = u64(addr(tbuf[0]))
    n = put_str(p, 0, "history ")
    n = put_dec(p, n, head)
    mem_set8(p + n, 47)
    n += 1
    n = put_dec(p, n, nops)
    mem_set8(p + n, 0)
    draw_text(KW - 8 - text_w(addr(tbuf[0])) - 70, 7, addr(tbuf[0]), C_DIM)
    if dirty != 0:
        draw_text(KW - 62, 7, "unsaved", C_WARN)
    else:
        draw_text(KW - 50, 7, "saved", C_DIM)
    # side panel
    rect(0, TOPBAR + 1, PANEL, KH - TOPBAR - STATUS_H - 1, C_PANEL)
    rect(PANEL, TOPBAR + 1, 1, KH - TOPBAR - STATUS_H - 1, C_LINE)
    draw_text(6, 29, "ADD / SELECT", C_DIM)
    draw_text(6, 83, "TRANSFORM", C_DIM)
    draw_text(6, 137, "HISTORY / FILE", C_DIM)
    i: u64 = 0
    while i < NB:
        id = btn_id[i]
        col = C_BTN
        if (id == 5 and mode == 1) or (id == 6 and mode == 2) or (id == 7 and mode == 3):
            col = C_BTN_ON
        rect(btn_x[i], btn_y[i], 54, 15, col)
        lab = btn_label(id)
        draw_text(btn_x[i] + (54 - text_w(lab)) / 2, btn_y[i] + 4, lab, C_TEXT)
        i += 1
    draw_text(6, 190, "SELECTED", C_DIM)
    if sel != 999 and sel < nnames and obj_on[sel] != 0:
        draw_text(6, 201, name_ptr(sel), C_ACCENT)
        p = u64(addr(tbuf[0]))
        n = put_str(p, 0, "centre ")
        n = put_num(p, n, centroid(sel, 0))
        mem_set8(p + n, 32)
        n += 1
        n = put_num(p, n, centroid(sel, 1))
        mem_set8(p + n, 32)
        n += 1
        n = put_num(p, n, centroid(sel, 2))
        mem_set8(p + n, 0)
        draw_text(6, 212, addr(tbuf[0]), C_TEXT)
    else:
        draw_text(6, 201, "none", C_DIM)
    draw_text(6, 228, "OBJECTS", C_DIM)
    p = u64(addr(tbuf[0]))
    n = put_dec(p, 0, live_count())
    mem_set8(p + n, 0)
    draw_text(54, 228, addr(tbuf[0]), C_TEXT)
    # list up to 5 live objects, scrolled so the selection is visible
    live: u64[256]
    nl: u64 = 0
    selpos: u64 = 0
    o: u64 = 0
    while o < nnames:
        if obj_on[o] != 0:
            if o == sel:
                selpos = nl
            live[nl] = o
            nl += 1
        o += 1
    first: u64 = 0
    if sel != 999 and selpos >= 5:
        first = selpos - 4
    y: u64 = 239
    shown: u64 = 0
    li = first
    while li < nl and shown < 5:
        o = live[li]
        col2 = C_TEXT
        if o == sel:
            col2 = C_ACCENT
            rect(4, y - 1, PANEL - 8, 9, 0x303850)
        draw_text(8, y, name_ptr(o), col2)
        y += 10
        shown += 1
        li += 1
    if first > 0:
        draw_text(PANEL - 14, 228, "^", C_DIM)
    # status bar
    rect(0, KH - STATUS_H, KW, STATUS_H, C_BAR)
    rect(0, KH - STATUS_H, KW, 1, C_LINE)
    sc = C_TEXT
    if status_warn != 0:
        sc = C_WARN
    draw_text(6, KH - STATUS_H + 6, addr(status[0]), sc)
    hint: ptr[u8] = "arrows orbit  Tab next  B box  M/T/G mode"
    if mode == 1:
        hint = "MOVE: arrows X/Z  PgUp/PgDn Y"
    elif mode == 2:
        hint = "ROTATE: arrows Y axis  up/down X"
    elif mode == 3:
        hint = "SCALE: left/right smaller/bigger"
    hw = text_w(hint)
    if 6 + text_w(addr(status[0])) + 12 < KW - 6 - hw:
        draw_text(KW - 6 - hw, KH - STATUS_H + 6, hint, C_DIM)''',
'''@unsafe
def draw_ui():
    rect(0, 0, KW, TOPBAR, C_BAR)
    rect(0, TOPBAR, KW, 1, C_LINE)
    draw_text2(12, 9, "Kiln", C_ACCENT)
    draw_text(72, 13, "journal modeler", C_DIM)
    p = u64(addr(tbuf[0]))
    n = put_str(p, 0, "history ")
    n = put_dec(p, n, head)
    mem_set8(p + n, 47)
    n += 1
    n = put_dec(p, n, nops)
    mem_set8(p + n, 0)
    draw_text(KW - 14 - text_w(addr(tbuf[0])) - 86, 13, addr(tbuf[0]), C_DIM)
    if dirty != 0:
        rect(KW - 78, 7, 66, 18, 0x3D2624)
        draw_text(KW - 69, 13, "unsaved", C_WARN)
    else:
        rect(KW - 68, 7, 56, 18, 0x22302A)
        draw_text(KW - 58, 13, "saved", 0x8FD6A8)
    # side panel
    rect(0, TOPBAR + 1, PANEL, KH - TOPBAR - STATUS_H - 1, C_PANEL)
    rect(PANEL, TOPBAR + 1, 1, KH - TOPBAR - STATUS_H - 1, C_LINE)
    draw_text(10, 44, "ADD / SELECT", C_DIM)
    draw_text(10, 126, "TRANSFORM", C_DIM)
    draw_text(10, 208, "HISTORY / FILE", C_DIM)
    i: u64 = 0
    while i < NB:
        id = btn_id[i]
        col = C_BTN
        if (id == 5 and mode == 1) or (id == 6 and mode == 2) or (id == 7 and mode == 3):
            col = C_BTN_ON
        rect(btn_x[i], btn_y[i], BTN_W, BTN_H, col)
        rect(btn_x[i], btn_y[i], BTN_W, 1, 0x454E66)
        lab = btn_label(id)
        draw_text(btn_x[i] + (BTN_W - text_w(lab)) / 2, btn_y[i] + 9, lab, C_TEXT)
        i += 1
    rect(10, 288, PANEL - 20, 1, C_LINE)
    draw_text(10, 298, "SELECTED", C_DIM)
    if sel != 999 and sel < nnames and obj_on[sel] != 0:
        draw_text(10, 314, name_ptr(sel), C_ACCENT)
        p = u64(addr(tbuf[0]))
        n = put_str(p, 0, "centre ")
        n = put_num(p, n, centroid(sel, 0))
        mem_set8(p + n, 32)
        n += 1
        n = put_num(p, n, centroid(sel, 1))
        mem_set8(p + n, 32)
        n += 1
        n = put_num(p, n, centroid(sel, 2))
        mem_set8(p + n, 0)
        draw_text(10, 328, addr(tbuf[0]), C_TEXT)
    else:
        draw_text(10, 314, "none", C_DIM)
    rect(10, 346, PANEL - 20, 1, C_LINE)
    draw_text(10, 356, "OBJECTS", C_DIM)
    p = u64(addr(tbuf[0]))
    n = put_dec(p, 0, live_count())
    mem_set8(p + n, 0)
    draw_text(70, 356, addr(tbuf[0]), C_TEXT)
    # list up to 10 live objects, scrolled so the selection is visible
    live: u64[256]
    nl: u64 = 0
    selpos: u64 = 0
    o: u64 = 0
    while o < nnames:
        if obj_on[o] != 0:
            if o == sel:
                selpos = nl
            live[nl] = o
            nl += 1
        o += 1
    first: u64 = 0
    if sel != 999 and selpos >= 10:
        first = selpos - 9
    y: u64 = 374
    shown: u64 = 0
    li = first
    while li < nl and shown < 10:
        o = live[li]
        col2 = C_TEXT
        if o == sel:
            col2 = C_ACCENT
            rect(8, y - 3, PANEL - 16, 13, 0x333D58)
        draw_text(14, y, name_ptr(o), col2)
        y += 15
        shown += 1
        li += 1
    if first > 0:
        draw_text(PANEL - 18, 356, "^", C_DIM)
    # status bar
    rect(0, KH - STATUS_H, KW, STATUS_H, C_BAR)
    rect(0, KH - STATUS_H, KW, 1, C_LINE)
    sc = C_TEXT
    if status_warn != 0:
        sc = C_WARN
    draw_text(10, KH - STATUS_H + 10, addr(status[0]), sc)
    hint: ptr[u8] = "arrows orbit  Tab next  B box  M/T/G mode"
    if mode == 1:
        hint = "MOVE: arrows X/Z  PgUp/PgDn Y"
    elif mode == 2:
        hint = "ROTATE: arrows Y axis  up/down X"
    elif mode == 3:
        hint = "SCALE: left/right smaller/bigger"
    hw = text_w(hint)
    if 10 + text_w(addr(status[0])) + 16 < KW - 10 - hw:
        draw_text(KW - 10 - hw, KH - STATUS_H + 10, hint, C_DIM)''')

rep('''@unsafe
def action(id: u64):
    if id == 1:''',
'''@unsafe
def action(id: u64):
    if id != 12:
        load_armed = 0
    if id == 1:''')

rep('''# mouse: screen coords -> window content coords
WIN_X = 537
WIN_Y = 401''',
'''# mouse: screen coords -> window content coords (window at 180,148; border 1, titlebar 16)
WIN_X = 181
WIN_Y = 165''')

rep('''if mx >= i64(btn_x[i]) and mx < i64(btn_x[i] + 54) and my >= i64(btn_y[i]) and my < i64(btn_y[i] + 15):''',
'''if mx >= i64(btn_x[i]) and mx < i64(btn_x[i] + BTN_W) and my >= i64(btn_y[i]) and my < i64(btn_y[i] + BTN_H):''')

rep('''    out("kiln: replay+render(2x2 SSAA) avg cycles ")
    out_u64((t1 - t0) / 5)
    out("\\n")
    aa_on = 0
    t0 = rdtsc()
    i = 0
    while i < 5:
        render()
        i += 1
    t1 = rdtsc()
    out("kiln: render no-AA avg cycles ")
    out_u64((t1 - t0) / 5)
    out("\\n")
    aa_on = 1
    render()
    pt0 = rdtsc()
    pi: u64 = 0
    while pi < 5:
        clear_ss()
        pi += 1
    pt1 = rdtsc()
    pi = 0
    while pi < 5:
        draw_grid()
        pi += 1
    pt2 = rdtsc()
    pi = 0
    while pi < 5:
        downsample()
        pi += 1
    pt3 = rdtsc()
    out("kiln: profile clear ")
    out_u64((pt1 - pt0) / 5)
    out(" grid ")
    out_u64((pt2 - pt1) / 5)
    out(" downsample ")
    out_u64((pt3 - pt2) / 5)
    out("\\n")
    flush()''',
'''    out("kiln: replay+render(edge-AA) avg cycles ")
    out_u64((t1 - t0) / 5)
    out("\\n")
    aa_on = 0
    t0 = rdtsc()
    i = 0
    while i < 5:
        render()
        i += 1
    t1 = rdtsc()
    out("kiln: render no-AA avg cycles ")
    out_u64((t1 - t0) / 5)
    out("\\n")
    aa_on = 1
    if PROFILE != 0:
        render()
        pt0 = rdtsc()
        pi: u64 = 0
        while pi < 5:
            clear_ss()
            pi += 1
        pt1 = rdtsc()
        pi = 0
        while pi < 5:
            draw_grid()
            pi += 1
        pt2 = rdtsc()
        pi = 0
        while pi < 5:
            downsample()
            pi += 1
        pt3 = rdtsc()
        out("kiln: profile clear ")
        out_u64((pt1 - pt0) / 5)
        out(" grid ")
        out_u64((pt2 - pt1) / 5)
        out(" smooth ")
        out_u64((pt3 - pt2) / 5)
        out("\\n")
    flush()''')

open(p, 'w').write(s)
print('patched input.cudi and kiln.cud ok')
