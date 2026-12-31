/* tools/lxpie/lxdyntest.c: dynamically linked PIE test image for Incudela Linux shared libraries
 * slice 2 (next-0248, docs/linux-compat.md). Linked with PT_INTERP /efi/incudela/lib/lxinterp,
 * tagged EI_OSABI=3, sealed --foreign. Runs after lxinterp validates AT_BASE/AT_PHDR/AT_ENTRY and
 * jumps to this image's _start with the original Linux start stack intact. */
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

extern void _start(void);

void dyn_main(uint64_t *sp) {
    uint64_t argc = sp[0];
    const char *argv1 = (argc >= 2) ? (const char *)sp[2] : "";
    uint64_t *p = sp + 1 + argc + 1;
    while (*p) p++;
    p++;

    uint64_t at_phdr = 0, at_phent = 0, at_phnum = 0, at_pagesz = 0, at_base = 0, at_entry = 0;
    while (p[0] != 0) {
        if (p[0] == 3) at_phdr = p[1];
        else if (p[0] == 4) at_phent = p[1];
        else if (p[0] == 5) at_phnum = p[1];
        else if (p[0] == 6) at_pagesz = p[1];
        else if (p[0] == 7) at_base = p[1];
        else if (p[0] == 9) at_entry = p[1];
        p += 2;
    }

    uint64_t self_addr;
    __asm__ volatile("lea _start(%%rip), %0" : "=r"(self_addr));

    int ok = 1;
    if (argc != 2 || argv1[0] != 'o' || argv1[1] != 'k' || argv1[2] != 0) ok = 0;
    if (at_base < 0x00007f0000000000UL || at_base >= 0x00007f8000000000UL || (at_base & 0x1fffffUL) != 0) ok = 0;
    if (at_entry != self_addr) ok = 0;
    if (at_phdr == 0 || at_phent != 56 || at_phnum == 0) ok = 0;
    if (at_pagesz != 4096) ok = 0;

    if (!ok) {
        puts_raw("lxdyntest: FAIL\n");
        sys_exit_group(1);
    }
    puts_raw("lxdyntest: PASS (5 checks) main ran after PT_INTERP handoff\n");
    sys_exit_group(0);
}

__asm__(
    ".global _start\n"
    "_start:\n"
    "  mov %rsp, %rdi\n"
    "  and $-16, %rsp\n"
    "  call dyn_main\n"
    "  ud2\n"
);
