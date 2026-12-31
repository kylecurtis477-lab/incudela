/* lxdynapps.c -- next-0251 (shared libraries, slice 5): dynamically linked glibc 2.41 boot-test
   program for Incudela's Linux compatibility sandbox. Linked by tools/glibc/dyn.sh against the
   pinned glibc 2.41 (PT_INTERP /efi/incudela/lib/ld-linux-x86-64.so.2, RUNPATH /efi/incudela/lib).
   Exercises glibc fork() via clone(CLONE_CHILD_SETTID|CLONE_CHILD_CLEARTID|SIGCHLD), pipe2, wait4,
   fork+execve of dynamically linked BusyBox 1.38.0 (busybox-dyn tr a-z A-Z) over pipes,
   clock_gettime/gettimeofday/time/clock_nanosleep, dup/dup3(O_CLOEXEC), readv/writev/pread64 and
   pwrite64 refusals, getdents64 (opendir/readdir), stat/getcwd/uname/getrandom/getpgrp/umask,
   capability-sandbox refusals, strict W^X refusals, and 4 KiB-granularity PIE ASLR.
   Prints "lxdynapps: PASS (12 checks)" and exits 0 when every check holds. */
#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/auxv.h>
#include <sys/mman.h>
#include <sys/random.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/time.h>
#include <sys/uio.h>
#include <sys/utsname.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static int checks = 0;
static int fails = 0;

static void check(int ok, const char *what) {
    checks++;
    if (!ok) {
        fails++;
        printf("lxdynapps: FAIL %s (errno=%d)\n", what, errno);
    }
}

static ssize_t read_all(int fd, char *buf, size_t cap) {
    size_t got = 0;
    while (got < cap) {
        ssize_t n = read(fd, buf + got, cap - got);
        if (n <= 0) break;
        got += (size_t)n;
    }
    return (ssize_t)got;
}

int main(void) {
    /* 1. 4 KiB-granularity PIE ASLR + 2 MiB-aligned PT_INTERP ASLR */
    unsigned long at_base = getauxval(AT_BASE);
    unsigned long at_phdr = getauxval(AT_PHDR);
    unsigned long pie_bias = at_phdr ? (at_phdr - 64UL) : 0UL;
    check(at_base >= 0x00007f0000000000UL && at_base < 0x00007f8000000000UL &&
          (at_base & 0x1fffffUL) == 0 &&
          pie_bias >= 0x400000UL && pie_bias < 0x0000008000400000UL &&
          (pie_bias & 0xfffUL) == 0,
          "ASLR PIE (4 KiB) and AT_BASE (2 MiB) biases in range");

    /* 2. glibc fork() (clone with CLONE_CHILD_SETTID|CLONE_CHILD_CLEARTID) + pipe2 + wait4 */
    {
        int pfd[2] = {-1, -1};
        int pr = pipe2(pfd, O_CLOEXEC);
        pid_t parent_pid = getpid();
        int ok = 0;
        if (pr == 0) {
            pid_t c = fork();
            if (c == 0) {
                close(pfd[0]);
                char msg[64];
                int len = snprintf(msg, sizeof(msg), "%d:%d", (int)getpid(), (int)getppid());
                if (len > 0) (void)write(pfd[1], msg, (size_t)len);
                close(pfd[1]);
                _exit(42);
            } else if (c > 0) {
                close(pfd[1]);
                char buf[64];
                ssize_t n = read_all(pfd[0], buf, sizeof(buf) - 1);
                close(pfd[0]);
                int st = 0;
                pid_t w = waitpid(c, &st, 0);
                if (n > 0) {
                    buf[n] = 0;
                    int cpid = 0, cppid = 0;
                    if (sscanf(buf, "%d:%d", &cpid, &cppid) == 2 &&
                        cpid == (int)c && cppid == (int)parent_pid &&
                        w == c && WIFEXITED(st) && WEXITSTATUS(st) == 42) {
                        ok = 1;
                    }
                }
            }
        }
        check(ok, "glibc fork() + pipe2(O_CLOEXEC) + waitpid()");
    }

    /* 3. glibc fork() + execve() of dynamically linked busybox-dyn tr a-z A-Z over pipes */
    {
        int in_p[2] = {-1, -1}, out_p[2] = {-1, -1};
        int ok = 0;
        if (pipe2(in_p, O_CLOEXEC) == 0 && pipe2(out_p, O_CLOEXEC) == 0) {
            pid_t c = fork();
            if (c == 0) {
                dup2(in_p[0], 0);
                dup2(out_p[1], 1);
                close(in_p[0]); close(in_p[1]);
                close(out_p[0]); close(out_p[1]);
                char *const argv[] = {"busybox-dyn", "tr", "a-z", "A-Z", NULL};
                char *const envp[] = {NULL};
                execve("/efi/incudela/docs/busybox-dyn", argv, envp);
                _exit(126);
            } else if (c > 0) {
                close(in_p[0]);
                close(out_p[1]);
                const char *sample = "incudela-glibc-slice5\n";
                (void)write(in_p[1], sample, strlen(sample));
                close(in_p[1]);
                char out[64];
                ssize_t n = read_all(out_p[0], out, sizeof(out) - 1);
                close(out_p[0]);
                int st = 0;
                pid_t w = waitpid(c, &st, 0);
                if (n > 0) {
                    out[n] = 0;
                    if (w == c && WIFEXITED(st) && WEXITSTATUS(st) == 0 &&
                        strcmp(out, "INCUDELA-GLIBC-SLICE5\n") == 0) {
                        ok = 1;
                    }
                }
            }
        }
        check(ok, "fork+execve busybox-dyn tr a-z A-Z pipeline");
    }

    /* 4. clock_gettime + gettimeofday + time + clock_nanosleep */
    {
        struct timespec t0 = {0, 0}, t1 = {0, 0}, rt = {0, 0};
        struct timeval tv = {0, 0};
        time_t sec = time(NULL);
        int ok = (clock_gettime(CLOCK_MONOTONIC, &t0) == 0 &&
                  clock_gettime(CLOCK_REALTIME, &rt) == 0 &&
                  gettimeofday(&tv, NULL) == 0 &&
                  sec >= 1767000000L && rt.tv_sec >= 1767000000L && tv.tv_sec >= 1767000000L);
        struct timespec req = {0, 50000000L}; /* 50 ms = 5 ticks */
        if (ok && clock_nanosleep(CLOCK_MONOTONIC, 0, &req, NULL) != 0) ok = 0;
        if (ok && clock_gettime(CLOCK_MONOTONIC, &t1) != 0) ok = 0;
        long long dms = ((long long)(t1.tv_sec - t0.tv_sec) * 1000LL) +
                        ((long long)(t1.tv_nsec - t0.tv_nsec) / 1000000LL);
        if (dms < 40) ok = 0;
        /* invalid clockid must return EINVAL */
        struct timespec bad = {0, 0};
        errno = 0;
        if (clock_gettime(99, &bad) != -1 || errno != EINVAL) ok = 0;
        check(ok, "clock_gettime + gettimeofday + time + clock_nanosleep");
    }

    /* 5. dup and dup3(O_CLOEXEC) + negative checks */
    {
        int fd = open("/efi/incudela/docs/hello.sh", O_RDONLY);
        int ok = (fd >= 0);
        if (ok) {
            int d1 = dup(fd);
            int d2 = dup3(fd, 15, O_CLOEXEC);
            int f1 = (d1 >= 0) ? fcntl(d1, F_GETFD) : -1;
            int f2 = (d2 >= 0) ? fcntl(d2, F_GETFD) : -1;
            if (d1 < 0 || d2 != 15 || f1 != 0 || (f2 & FD_CLOEXEC) == 0) ok = 0;
            errno = 0;
            if (dup3(fd, fd, 0) != -1 || errno != EINVAL) ok = 0;
            errno = 0;
            if (dup3(fd, 16, 0x1234) != -1 || errno != EINVAL) ok = 0;
            if (d1 >= 0) close(d1);
            if (d2 >= 0) close(d2);
            close(fd);
        }
        check(ok, "dup + dup3(O_CLOEXEC) + EINVAL checks");
    }

    /* 6. readv + pread64 + writev + pwrite64 refusals */
    {
        int fd = open("/efi/incudela/docs/hello.sh", O_RDONLY);
        int ok = (fd >= 0);
        if (ok) {
            char a[8], b[12], c[16], ref[36];
            struct iovec iov[3] = {{a, 8}, {b, 12}, {c, 16}};
            ssize_t rv = readv(fd, iov, 3);
            ssize_t pr = pread(fd, ref, 36, 0);
            if (rv != 36 || pr != 36 ||
                memcmp(a, ref, 8) != 0 || memcmp(b, ref + 8, 12) != 0 || memcmp(c, ref + 20, 16) != 0)
                ok = 0;
            /* pwrite64 on read-only granted file must be refused */
            errno = 0;
            if (pwrite(fd, "x", 1, 0) != -1 || (errno != EPERM && errno != EROFS && errno != EACCES))
                ok = 0;
            close(fd);
        }
        int pfd[2] = {-1, -1};
        if (ok && pipe2(pfd, 0) == 0) {
            struct iovec wv[2] = {{"ab", 2}, {"cde", 3}};
            char rbuf[8];
            if (writev(pfd[1], wv, 2) != 5 || read(pfd[0], rbuf, 5) != 5 || memcmp(rbuf, "abcde", 5) != 0)
                ok = 0;
            errno = 0;
            if (pwrite(pfd[1], "x", 1, 0) != -1 || errno != ESPIPE) ok = 0;
            close(pfd[0]); close(pfd[1]);
        } else {
            ok = 0;
        }
        check(ok, "readv + writev + pread64 + pwrite64 refusals");
    }

    /* 7. opendir/readdir (getdents64) + stat on /efi/incudela/docs */
    {
        DIR *d = opendir("/efi/incudela/docs");
        int saw_hello = 0, saw_big = 0, saw_bb = 0;
        if (d) {
            struct dirent *de;
            while ((de = readdir(d)) != NULL) {
                if (strcmp(de->d_name, "hello.sh") == 0) saw_hello = 1;
                if (strcmp(de->d_name, "big.bin") == 0) saw_big = 1;
                if (strcmp(de->d_name, "busybox-dyn") == 0) saw_bb = 1;
            }
            closedir(d);
        }
        struct stat st;
        int sr = stat("/efi/incudela/docs/big.bin", &st);
        check(d != NULL && saw_hello && saw_big && saw_bb && sr == 0 && st.st_size == 98304,
              "getdents64 (opendir/readdir) + stat on granted docs");
    }

    /* 8. getcwd + uname + getrandom */
    {
        char cwd[32];
        struct utsname u;
        unsigned char rnd[16];
        memset(rnd, 0, sizeof(rnd));
        ssize_t gr = getrandom(rnd, sizeof(rnd), 0);
        int nz = 0;
        for (size_t i = 0; i < sizeof(rnd); i++) if (rnd[i] != 0) nz = 1;
        check(getcwd(cwd, sizeof(cwd)) != NULL && strcmp(cwd, "/") == 0 &&
              uname(&u) == 0 && strcmp(u.sysname, "Linux") == 0 &&
              gr == 16 && nz,
              "getcwd + uname + getrandom");
    }

    /* 9. getpgrp + getpgid + umask */
    {
        pid_t p = getpid();
        mode_t m0 = umask(0077);
        mode_t m1 = umask(0022);
        errno = 0;
        pid_t bad = getpgid(999999);
        check(getpgrp() == p && getpgid(0) == p && getpgid(p) == p &&
              bad == -1 && errno == ESRCH && m0 == 0022 && m1 == 0077,
              "getpgrp + getpgid + umask");
    }

    /* 10. Sandbox refusal: ungranted /efi/incudela/bin/cat denied */
    {
        errno = 0;
        int fd = open("/efi/incudela/bin/cat", O_RDONLY);
        check(fd == -1 && errno == EACCES, "sandbox refuses ungranted /efi/incudela/bin/cat");
        if (fd >= 0) close(fd);
    }

    /* 11. Sandbox refusal: write open on read-only ESP docs denied */
    {
        errno = 0;
        int fd = open("/efi/incudela/docs/hello.sh", O_WRONLY);
        check(fd == -1 && (errno == EROFS || errno == EACCES),
              "sandbox refuses write open on ESP docs");
        if (fd >= 0) close(fd);
    }

    /* 12. Strict W^X: refuse anonymous RWX mmap and mprotect(anon -> PROT_EXEC) */
    {
        errno = 0;
        void *rwx = mmap(NULL, 4096, PROT_READ | PROT_WRITE | PROT_EXEC,
                         MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        int rwx_ok = (rwx == MAP_FAILED && errno == EACCES);
        void *rw = mmap(NULL, 4096, PROT_READ | PROT_WRITE,
                        MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        int mp_ok = 0;
        if (rw != MAP_FAILED) {
            ((unsigned char *)rw)[0] = 0xc3; /* ret */
            errno = 0;
            if (mprotect(rw, 4096, PROT_READ | PROT_EXEC) == -1 && errno == EACCES)
                mp_ok = 1;
            munmap(rw, 4096);
        }
        check(rwx_ok && mp_ok, "strict W^X refuses RWX mmap and anon mprotect->X");
    }

    if (fails == 0)
        printf("lxdynapps: PASS (%d checks)\n", checks);
    else
        printf("lxdynapps: FAILED (%d of %d checks)\n", fails, checks);
    return fails == 0 ? 0 : 1;
}
