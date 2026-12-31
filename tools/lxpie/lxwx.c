/* tools/lxpie/lxwx.c: strict W^X / PROT_EXEC / mprotect test program for Incudela Linux
 * shared libraries slice 2 (next-0248, docs/linux-compat.md). Built as a static-PIE musl image,
 * tagged EI_OSABI=3, sealed --foreign. Manifest grants dir /efi/incudela/lib (fd 4) holding
 * lxcode.bin (6 bytes: mov $42, %eax; ret). Verifies permitted read-only file PROT_EXEC and
 * mprotect(RO->RX) execution, and all strict W^X refusals (W+X, anon PROT_EXEC, mprotect to X
 * on written anon pages or pages ever made writable, and bad mprotect arguments). */
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <unistd.h>

static int checks = 0, fails = 0;

static void chk(int cond, const char *name) {
    checks++;
    if (!cond) {
        fails++;
        printf("lxwx: FAIL %s\n", name);
    }
}

static long raw_mmap(uint64_t a, uint64_t n, uint64_t prot, uint64_t flags, long fd, uint64_t off) {
    return syscall(SYS_mmap, a, n, prot, flags, fd, off);
}

static long raw_mprotect(uint64_t a, uint64_t n, uint64_t prot) {
    return syscall(SYS_mprotect, a, n, prot);
}

int main(void) {
    int fd = (int)syscall(SYS_openat, 4, "lxcode.bin", O_RDONLY, 0);
    chk(fd >= 0, "openat lxcode.bin");
    if (fd < 0) {
        printf("lxwx: openat failed errno=%d\n", errno);
        return 1;
    }

    long va_rx = raw_mmap(0, 4096, PROT_READ | PROT_EXEC, MAP_PRIVATE, fd, 0);
    int r1 = (va_rx > 0) ? ((int (*)(void))(uintptr_t)va_rx)() : -1;
    chk(va_rx > 0 && r1 == 42, "mmap ro-file RX executes -> 42");

    long va_ro = raw_mmap(0, 4096, PROT_READ, MAP_PRIVATE, fd, 0);
    long mp_ok = (va_ro > 0) ? raw_mprotect((uint64_t)va_ro, 4096, PROT_READ | PROT_EXEC) : -1;
    int r2 = (mp_ok == 0) ? ((int (*)(void))(uintptr_t)va_ro)() : -1;
    chk(va_ro > 0 && mp_ok == 0 && r2 == 42, "mmap ro-file R -> mprotect RX -> 42");

    long r_wx = raw_mmap(0, 4096, PROT_READ | PROT_WRITE | PROT_EXEC, MAP_PRIVATE, fd, 0);
    chk(r_wx == -1 && errno == EACCES, "mmap file RWX -> EACCES");

    long r_mp_rwx = raw_mprotect((uint64_t)va_ro, 4096, PROT_READ | PROT_WRITE | PROT_EXEC);
    chk(r_mp_rwx == -1 && errno == EACCES, "mprotect RWX -> EACCES");

    long r_mp_wx = raw_mprotect((uint64_t)va_ro, 4096, PROT_WRITE | PROT_EXEC);
    chk(r_mp_wx == -1 && errno == EACCES, "mprotect WX -> EACCES");

    long r_arx = raw_mmap(0, 4096, PROT_READ | PROT_EXEC, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    chk(r_arx == -1 && errno == EACCES, "mmap anon RX -> EACCES");

    long va_anon = raw_mmap(0, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    int anon_ok = (va_anon > 0);
    if (anon_ok) {
        uint8_t *b = (uint8_t *)(uintptr_t)va_anon;
        b[0] = 0xb8; b[1] = 0x2a; b[2] = 0x00; b[3] = 0x00; b[4] = 0x00; b[5] = 0xc3;
    }
    long r_mp_ax = anon_ok ? raw_mprotect((uint64_t)va_anon, 4096, PROT_READ | PROT_EXEC) : 0;
    chk(anon_ok && r_mp_ax == -1 && errno == EACCES, "mprotect written anon -> RX EACCES");

    long r_mp_aro = anon_ok ? raw_mprotect((uint64_t)va_anon, 4096, PROT_READ) : -1;
    long r_mp_ax2 = (r_mp_aro == 0) ? raw_mprotect((uint64_t)va_anon, 4096, PROT_READ | PROT_EXEC) : 0;
    chk(r_mp_aro == 0 && r_mp_ax2 == -1 && errno == EACCES, "mprotect anon R->RX -> EACCES");

    long va_f2 = raw_mmap(0, 4096, PROT_READ, MAP_PRIVATE, fd, 0);
    long r_f2_rw = (va_f2 > 0) ? raw_mprotect((uint64_t)va_f2, 4096, PROT_READ | PROT_WRITE) : -1;
    if (r_f2_rw == 0) ((uint8_t *)(uintptr_t)va_f2)[1] = 0x2b;
    long r_f2_rx = (r_f2_rw == 0) ? raw_mprotect((uint64_t)va_f2, 4096, PROT_READ | PROT_EXEC) : 0;
    chk(va_f2 > 0 && r_f2_rw == 0 && r_f2_rx == -1 && errno == EACCES, "mprotect file R->RW->RX -> EACCES");

    long r_unal = raw_mprotect((uint64_t)va_rx + 1, 4096, PROT_READ);
    int e_unal = errno;
    long r_badp = raw_mprotect((uint64_t)va_rx, 4096, 8);
    int e_badp = errno;
    chk(r_unal == -1 && e_unal == EINVAL && r_badp == -1 && e_badp == EINVAL, "mprotect EINVAL");

    long r_unmap = raw_mprotect((uint64_t)va_rx + 4096, 4096, PROT_READ);
    chk(r_unmap == -1 && errno == ENOMEM, "mprotect unmapped -> ENOMEM");

    if (va_rx > 0) munmap((void *)(uintptr_t)va_rx, 4096);
    if (va_ro > 0) munmap((void *)(uintptr_t)va_ro, 4096);
    if (va_anon > 0) munmap((void *)(uintptr_t)va_anon, 4096);
    if (va_f2 > 0) munmap((void *)(uintptr_t)va_f2, 4096);
    close(fd);

    if (fails == 0) {
        printf("lxwx: PASS (%d checks)\n", checks);
    }
    return fails ? 1 : 0;
}
