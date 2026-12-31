/* lxfb.c: graphics-0258 (Phase 11, first Wayland/X11 graphics-layer step) dynamically linked glibc 2.41
 * Linux fbdev client for Incudela's compatibility sandbox. It uses /dev/fb0 exactly as a Linux framebuffer
 * program does: open, FBIOGET_VSCREENINFO / FBIOGET_FSCREENINFO, FBIOPUT_VSCREENINFO, mmap(MAP_SHARED), draw,
 * FBIOPAN_DISPLAY, then reads the pixels back with pread to prove the kernel surface holds them, writes one row
 * with pwrite and checks the refusals (PROT_EXEC: EACCES under strict W^X; out-of-range mmap and modes: EINVAL).
 * The pattern (8 colour bars over a red/green gradient, a white bottom row) is what the desktop shows in the
 * "Linux /dev/fb0" window (tests/os/desktop.sh checks its pixels).
 * Modes: no argument or "desk": the checks above, then exit 0 on PASS.
 *        "deny" (or argv[0] ending in lxfbdeny): the launcher granted no /dev/fb0, open must fail with EACCES.
 *        "host": on a Linux host there is usually no accessible /dev/fb0; only the pattern self-check runs. */
#include <errno.h>
#include <fcntl.h>
#include <linux/fb.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>

static int checks, fails;

static void check(int ok, const char *what) {
    checks++;
    if (!ok) {
        fails++;
        printf("lxfb: FAIL %s (errno %d)\n", what, errno);
    }
}

static const uint32_t bars[8] = {0xFF0000, 0x00FF00, 0x0000FF, 0xFFFF00, 0x00FFFF, 0xFF00FF, 0xFFFFFF, 0x000000};

/* the pixel the pattern puts at (x, y) of a 320x240 surface; row 239 is written separately with pwrite */
static uint32_t pattern(unsigned x, unsigned y) {
    if (y < 120)
        return bars[x / 40];
    return ((uint32_t)(x * 255 / 319) << 16) | ((uint32_t)((y - 120) * 255 / 119) << 8) | 0x80;
}

int main(int argc, char **argv) {
    const char *mode = argc > 1 ? argv[1] : "";
    size_t al = strlen(argv[0]);
    if (strcmp(mode, "deny") == 0 || (al >= 8 && strcmp(argv[0] + al - 8, "lxfbdeny") == 0)) {
        int fd = open("/dev/fb0", O_RDWR);
        int e = errno;
        if (fd < 0 && e == EACCES) {
            printf("lxfb: no /dev/fb0 grant: open refused (EACCES)\n");
            return 0;
        }
        printf("lxfb: FAIL open without a grant gave fd %d errno %d\n", fd, e);
        return 1;
    }
    if (strcmp(mode, "host") == 0) {
        check(pattern(0, 0) == 0xFF0000 && pattern(319, 0) == 0x000000 && pattern(319, 239) == 0xFFFF80, "pattern");
        check(sizeof(struct fb_var_screeninfo) == 160 && sizeof(struct fb_fix_screeninfo) == 80, "struct sizes");
        printf("lxfb: %s (%d checks, host)\n", fails ? "FAIL" : "PASS", checks);
        return fails != 0;
    }
    int fd = open("/dev/fb0", O_RDWR | O_CLOEXEC);
    check(fd >= 0, "open /dev/fb0");
    if (fd < 0)
        return 1;
    struct stat st;
    check(fstat(fd, &st) == 0 && S_ISCHR(st.st_mode) && major(st.st_rdev) == 29 && minor(st.st_rdev) == 0, "fstat char device 29,0");
    struct fb_var_screeninfo v;
    struct fb_fix_screeninfo f;
    memset(&v, 0, sizeof v);
    memset(&f, 0, sizeof f);
    check(ioctl(fd, FBIOGET_VSCREENINFO, &v) == 0, "FBIOGET_VSCREENINFO");
    check(v.xres == 320 && v.yres == 240 && v.xres_virtual == 320 && v.yres_virtual == 240 && v.bits_per_pixel == 32, "mode 320x240x32");
    check(v.red.offset == 16 && v.red.length == 8 && v.green.offset == 8 && v.green.length == 8 && v.blue.offset == 0 && v.blue.length == 8, "XRGB8888 layout");
    check(ioctl(fd, FBIOGET_FSCREENINFO, &f) == 0, "FBIOGET_FSCREENINFO");
    check(f.line_length == 1280 && f.smem_len == 307200 && f.visual == FB_VISUAL_TRUECOLOR && f.type == FB_TYPE_PACKED_PIXELS, "fixed info");
    check(strcmp(f.id, "incudela-fb0") == 0 && f.smem_start == 0, "id, no physical address");
    struct fb_var_screeninfo w = v;
    w.xres = 640;
    errno = 0;
    check(ioctl(fd, FBIOPUT_VSCREENINFO, &w) == -1 && errno == EINVAL, "FBIOPUT_VSCREENINFO other mode refused");
    w = v;
    check(ioctl(fd, FBIOPUT_VSCREENINFO, &w) == 0 && w.xres == 320, "FBIOPUT_VSCREENINFO same mode");
    errno = 0;
    check(ioctl(fd, TCGETS + 0x1000, 0) == -1 && errno == ENOTTY, "unknown ioctl ENOTTY");
    errno = 0;
    check(mmap(0, f.smem_len, PROT_READ | PROT_WRITE | PROT_EXEC, MAP_SHARED, fd, 0) == MAP_FAILED && errno == EACCES, "PROT_EXEC refused (W^X)");
    errno = 0;
    check(mmap(0, f.smem_len, PROT_READ | PROT_EXEC, MAP_SHARED, fd, 0) == MAP_FAILED && errno == EACCES, "read+exec refused");
    errno = 0;
    check(mmap(0, f.smem_len + 4096, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0) == MAP_FAILED && errno == EINVAL, "mmap past the end refused");
    uint32_t *px = mmap(0, f.smem_len, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    check(px != MAP_FAILED, "mmap MAP_SHARED");
    if (px == MAP_FAILED)
        return 1;
    for (unsigned y = 0; y < 240; y++)
        for (unsigned x = 0; x < 320; x++)
            px[y * 320 + x] = pattern(x, y);
    check(ioctl(fd, FBIOPAN_DISPLAY, &v) == 0, "FBIOPAN_DISPLAY");
    uint32_t row[320];
    int same = 1;
    for (unsigned y = 0; y < 240 && same; y += 17) {
        if (pread(fd, row, sizeof row, (off_t)y * 1280) != (ssize_t)sizeof row)
            same = 0;
        for (unsigned x = 0; x < 320 && same; x++)
            same = row[x] == pattern(x, y);
    }
    check(same, "pread shows the presented pixels");
    for (unsigned x = 0; x < 320; x++)
        row[x] = 0xFFFFFF;
    check(pwrite(fd, row, sizeof row, 239 * 1280) == (ssize_t)sizeof row, "pwrite the bottom row");
    check(lseek(fd, 0, SEEK_END) == 307200 && lseek(fd, 239 * 1280, SEEK_SET) == 239 * 1280, "lseek");
    uint32_t back[4];
    check(read(fd, back, sizeof back) == (ssize_t)sizeof back && back[0] == 0xFFFFFF && back[3] == 0xFFFFFF, "read after lseek");
    errno = 0;
    check(lseek(fd, 307200, SEEK_SET) == 307200 && write(fd, back, 4) == -1 && errno == ENOSPC, "write at the end ENOSPC");
    uint32_t *ro = mmap(0, 4096, PROT_READ, MAP_SHARED, fd, 239 * 1280 / 4096 * 4096);
    check(ro != MAP_FAILED && ro[(239 * 1280 % 4096) / 4] == 0xFFFFFF, "read-only map sees the written row");
    if (ro != MAP_FAILED)
        check(munmap(ro, 4096) == 0, "munmap read-only map");
    /* keep the pwritten row: the shadow still holds the old row 239, so restore it there before munmap presents it */
    for (unsigned x = 0; x < 320; x++)
        px[239 * 320 + x] = 0xFFFFFF;
    check(munmap(px, f.smem_len) == 0, "munmap presents");
    check(pread(fd, back, 4, 0) == 4 && back[0] == 0xFF0000, "surface after munmap");
    check(close(fd) == 0, "close");
    printf("lxfb: %s (%d checks)\n", fails ? "FAIL" : "PASS", checks);
    return fails != 0;
}
