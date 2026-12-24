/* lxglibc.c -- next-0249 (shared libraries, slice 3): dynamically linked glibc 2.41 test program
   for Incudela's Linux compatibility sandbox. Linked by tools/glibc/dyn.sh against the pinned glibc 2.41
   built from source by tools/glibc/build.sh, with PT_INTERP /efi/incudela/lib/ld-linux-x86-64.so.2 and
   RUNPATH /efi/incudela/lib. Exercises ld.so's MAP_FIXED segment mapping of libc.so.6, the glibc startup
   syscalls (access, openat, pread64, arch_prctl, set_tid_address, set_robust_list, rseq, mprotect,
   prlimit64, getuid, getrandom), malloc (brk) and stdio (fstat + ioctl TCGETS on stdout, isatty).
   Prints "lxglibc: PASS (5 checks)" and exits 0 when every check holds. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/auxv.h>

static int checks = 0;
static int fails = 0;

static void check(int ok, const char *what) {
    checks++;
    if (!ok) {
        fails++;
        printf("lxglibc: FAIL %s\n", what);
    }
}

int main(int argc, char **argv) {
    printf("lxglibc: hello from glibc 2.41, argc %d\n", argc);
    check(getuid() == 1000 && geteuid() == 1000 && getgid() == 1000 && getegid() == 1000, "getuid/geteuid/getgid/getegid == 1000");
    char *m = malloc(100000);
    if (m) memset(m, 7, 100000);
    check(m != 0 && m[0] == 7 && m[99999] == 7, "malloc 100000 + memset");
    free(m);
    check(isatty(1) == 1, "isatty(stdout) via ioctl TCGETS");
    unsigned long at_base = getauxval(AT_BASE);
    unsigned long at_phdr = getauxval(AT_PHDR);
    unsigned long pie_bias = at_phdr ? (at_phdr - 64UL) : 0UL;
    printf("lxglibc: aslr pie 0x%lx interp 0x%lx\n", pie_bias, at_base);
    check(at_base >= 0x00007f0000000000UL && at_base < 0x00007f8000000000UL && (at_base & 0x1fffffUL) == 0 &&
          pie_bias >= 0x400000UL && pie_bias < 0x0000100000000000UL && (pie_bias & 0x1fffffUL) == 0,
          "ASLR PIE and AT_BASE biases in range and 2 MiB aligned");
    check(strlen("abc") == 3 && strchr("forge", 'g') != 0, "libc string functions");
    printf("lxglibc: argv[1] %s\n", argc > 1 ? argv[1] : "(none)");
    if (fails == 0)
        printf("lxglibc: PASS (%d checks)\n", checks);
    else
        printf("lxglibc: FAILED (%d of %d checks)\n", fails, checks);
    return fails == 0 ? 0 : 1;
}
