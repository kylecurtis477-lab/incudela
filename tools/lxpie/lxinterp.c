/* tools/lxpie/lxinterp.c: minimal freestanding static-PIE ELF interpreter for Incudela Linux
 * shared libraries slice 2 (next-0248, docs/linux-compat.md). Loaded by the kernel at AT_BASE
 * (0x7f8000000000) when a dynamically linked Linux image specifies PT_INTERP /efi/incudela/lib/lxinterp.
 * Verifies AT_BASE, its own load address, AT_PHDR/AT_PHENT/AT_PHNUM (pointing to the main image's
 * headers, including PT_INTERP), and AT_ENTRY, then restores the original stack pointer and jumps
 * to AT_ENTRY. Built with -nostdlib -fPIE and linked as static PIE, tagged EI_OSABI=3, sealed --foreign. */
#include <stdint.h>

static long sys_write(int fd, const char *buf, uint64_t len) {
    long ret;
    __asm__ volatile("syscall"
        : "=a"(ret)
        : "a"(1L), "D"((long)fd), "S"(buf), "d"(len)
        : "rcx", "r11", "memory");
    return ret;
}

static void sys_exit_group(int code) {
    __asm__ volatile("syscall"
        :
        : "a"(231L), "D"((long)code)
        : "rcx", "r11", "memory");
    for (;;) {}
}

static void puts_raw(const char *s) {
    uint64_t n = 0;
    while (s[n]) n++;
    sys_write(1, s, n);
}

static void put_hex(uint64_t v) {
    static const char hex[] = "0123456789abcdef";
    char buf[18];
    buf[0] = '0';
    buf[1] = 'x';
    int i = 2;
    int started = 0;
    for (int sh = 60; sh >= 0; sh -= 4) {
        int d = (int)((v >> sh) & 15);
        if (d || started || sh == 0) {
            buf[i++] = hex[d];
            started = 1;
        }
    }
    sys_write(1, buf, (uint64_t)i);
}

extern void _start(void);

uint64_t interp_main(uint64_t *sp) {
    uint64_t argc = sp[0];
    uint64_t *p = sp + 1 + argc + 1;
    while (*p) p++;
    p++;

    uint64_t at_phdr = 0, at_phent = 0, at_phnum = 0, at_base = 0, at_entry = 0;
    while (p[0] != 0) {
        if (p[0] == 3) at_phdr = p[1];
        else if (p[0] == 4) at_phent = p[1];
        else if (p[0] == 5) at_phnum = p[1];
        else if (p[0] == 7) at_base = p[1];
        else if (p[0] == 9) at_entry = p[1];
        p += 2;
    }

    uint64_t self_addr;
    __asm__ volatile("lea _start(%%rip), %0" : "=r"(self_addr));

    int ok = 1;
    if (at_base < 0x00007f0000000000UL || at_base >= 0x00007f8000000000UL || (at_base & 0x1fffffUL) != 0) ok = 0;
    if (self_addr < at_base || self_addr >= at_base + 0x100000UL) ok = 0;
    if (at_phdr == 0 || at_phent != 56 || at_phnum == 0 || at_phnum > 32) ok = 0;
    int saw_load = 0, saw_interp = 0;
    if (ok) {
        for (uint64_t i = 0; i < at_phnum; i++) {
            const uint32_t *ph = (const uint32_t *)(at_phdr + i * 56);
            if (ph[0] == 1) saw_load = 1;
            if (ph[0] == 3) saw_interp = 1;
        }
        if (!saw_load || !saw_interp) ok = 0;
    }
    if (at_entry < 0x400000UL || at_entry >= 0x0000100000000000UL || at_entry == self_addr) ok = 0;

    if (!ok) {
        puts_raw("lxinterp: FAIL\n");
        sys_exit_group(1);
    }
    puts_raw("lxinterp: PASS (5 checks) AT_BASE=");
    put_hex(at_base);
    puts_raw(" -> jumping to AT_ENTRY\n");
    return at_entry;
}

__asm__(
    ".global _start\n"
    "_start:\n"
    "  mov %rsp, %r12\n"
    "  mov %rsp, %rdi\n"
    "  and $-16, %rsp\n"
    "  call interp_main\n"
    "  mov %r12, %rsp\n"
    "  xor %edx, %edx\n"
    "  jmp *%rax\n"
);
