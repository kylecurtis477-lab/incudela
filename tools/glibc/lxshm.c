/* lxshm.c: linux-shm-0259 (Phase 11, second Wayland/X11 graphics-layer step) dynamically linked glibc 2.41 Linux
 * shared-memory client for Incudela's compatibility sandbox. It does what a wl_shm client and compositor do with a
 * buffer pool: memfd_create, ftruncate, mmap(MAP_SHARED) in two places, pass the descriptor over an AF_UNIX socket
 * with SCM_RIGHTS, draw on one side and read on the other. It also checks fork (shared pages stay shared, private
 * pages are copied), exec (an inherited memfd is mapped by the new image, a MFD_CLOEXEC one is gone), the seals
 * (F_SEAL_WRITE / SHRINK / GROW / SEAL), strict W^X (PROT_EXEC maps, mprotect to PROT_EXEC and MFD_EXEC refused)
 * and Incudela's documented limits. The kernel logs "lxshm: memfd NAME freed" when an object's last descriptor and
 * last mapping in every process are gone; tests/os/run.sh checks those lines.
 * Modes: no argument: the checks above, then exit 0 on PASS.
 *        "deny" (or argv[0] ending in lxshmdeny): the launcher granted no /dev/shm; memfd_create must fail (EACCES).
 *        "exec-child FD CLOEXECFD": the image a forked child execs into (mapped through the inherited FD).
 *        "host SELF LIBDIR": on a Linux host, the same sequence minus the Incudela-only checks. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

#ifndef MFD_EXEC
#define MFD_EXEC 0x10U
#endif
#ifndef F_SEAL_FUTURE_WRITE
#define F_SEAL_FUTURE_WRITE 0x10
#endif

static int checks, fails, host;
static const char *self = "/efi/incudela/bin/lxshm", *libdir = "";

static void check(int ok, const char *what) {
    checks++;
    if (!ok) {
        fails++;
        printf("lxshm: FAIL %s (errno %d)\n", what, errno);
    }
}

/* one section summary line; "ok" only when the section added no failure */
static int mark;
static void section(const char *line) {
    printf("lxshm: %s%s\n", line, fails == mark ? " ok" : " FAILED");
    mark = fails;
    fflush(stdout);
}

static int fails_with(long r, int e) {
    return r == -1 && errno == e;
}

static int mfail(void *p, int e) {
    return p == MAP_FAILED && errno == e;
}

static unsigned char pat(size_t i, unsigned salt) {
    return (unsigned char)((i * 31 + (i >> 8) + salt) & 0xFF);
}

static int send_fd(int sock, int fd, char tag) {
    char buf[CMSG_SPACE(sizeof(int))];
    memset(buf, 0, sizeof buf);
    struct iovec io = {.iov_base = &tag, .iov_len = 1};
    struct msghdr m = {.msg_iov = &io, .msg_iovlen = 1, .msg_control = buf, .msg_controllen = sizeof buf};
    struct cmsghdr *c = CMSG_FIRSTHDR(&m);
    c->cmsg_level = SOL_SOCKET;
    c->cmsg_type = SCM_RIGHTS;
    c->cmsg_len = CMSG_LEN(sizeof(int));
    memcpy(CMSG_DATA(c), &fd, sizeof(int));
    return sendmsg(sock, &m, 0) == 1 ? 0 : -1;
}

static int recv_fd(int sock, char *tag) {
    char buf[CMSG_SPACE(sizeof(int))];
    memset(buf, 0, sizeof buf);
    struct iovec io = {.iov_base = tag, .iov_len = 1};
    struct msghdr m = {.msg_iov = &io, .msg_iovlen = 1, .msg_control = buf, .msg_controllen = sizeof buf};
    if (recvmsg(sock, &m, 0) != 1)
        return -1;
    struct cmsghdr *c = CMSG_FIRSTHDR(&m);
    if (!c || c->cmsg_level != SOL_SOCKET || c->cmsg_type != SCM_RIGHTS || c->cmsg_len != CMSG_LEN(sizeof(int)))
        return -1;
    int fd;
    memcpy(&fd, CMSG_DATA(c), sizeof(int));
    return fd;
}

static int child_status(pid_t pid) {
    int st = 0;
    if (waitpid(pid, &st, 0) != pid)
        return -1;
    return WIFEXITED(st) ? WEXITSTATUS(st) : 128 + (WIFSIGNALED(st) ? WTERMSIG(st) : 0);
}

/* the exec'd image: FD is a plain memfd inherited across execve, CLOEXECFD was MFD_CLOEXEC and must be closed */
static int exec_child(int fd, int cfd) {
    int bad = 0;
    errno = 0;
    if (fcntl(cfd, F_GETFD) != -1 || errno != EBADF) {
        printf("lxshm: exec child: FAIL MFD_CLOEXEC descriptor %d survived execve\n", cfd);
        bad = 1;
    }
    struct stat st;
    if (fstat(fd, &st) != 0 || !S_ISREG(st.st_mode) || st.st_size != 4096) {
        printf("lxshm: exec child: FAIL fstat of the inherited memfd (errno %d)\n", errno);
        bad = 1;
    }
    if (fcntl(fd, F_GET_SEALS) != F_SEAL_SEAL) {
        printf("lxshm: exec child: FAIL seals of a memfd made without MFD_ALLOW_SEALING\n");
        bad = 1;
    }
    unsigned char *m = mmap(0, 4096, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    if (m == MAP_FAILED) {
        printf("lxshm: exec child: FAIL mmap of the inherited memfd (errno %d)\n", errno);
        return 1;
    }
    if (m[8] != 0x3C) {
        printf("lxshm: exec child: FAIL the parent's byte is not in the mapping\n");
        bad = 1;
    }
    memcpy(m, "EXEC", 4);
    printf("lxshm: exec child: inherited memfd mapped and written, MFD_CLOEXEC memfd closed%s\n", bad ? " FAILED" : "");
    return bad; /* exit drops the mapping and the descriptor */
}

int main(int argc, char **argv) {
    const char *mode = argc > 1 ? argv[1] : "";
    size_t al = strlen(argv[0]);
    if (strcmp(mode, "deny") == 0 || (al >= 9 && strcmp(argv[0] + al - 9, "lxshmdeny") == 0)) {
        int fd = memfd_create("lxshm-deny", MFD_CLOEXEC);
        int e = errno;
        if (fd < 0 && e == EACCES) {
            printf("lxshm: no /dev/shm grant: memfd_create refused (EACCES)\n");
            return 0;
        }
        printf("lxshm: FAIL memfd_create without a grant gave fd %d errno %d\n", fd, e);
        return 1;
    }
    if (strcmp(mode, "exec-child") == 0 && argc > 3)
        return exec_child(atoi(argv[2]), atoi(argv[3]));
    if (strcmp(mode, "host") == 0 && argc > 3) {
        host = 1;
        self = argv[2];
        libdir = argv[3];
    }
    setvbuf(stdout, 0, _IOLBF, 0);

    /* 1. create, size, read/write */
    int pool = memfd_create("lxshm-pool", MFD_CLOEXEC | MFD_ALLOW_SEALING);
    check(pool >= 0, "memfd_create");
    if (pool < 0)
        return 1;
    char longname[300];
    memset(longname, 'n', sizeof longname - 1);
    longname[sizeof longname - 1] = 0;
    check(fails_with(memfd_create(longname, 0), EINVAL), "name over 249 bytes EINVAL");
    check(fails_with(memfd_create("x", 0x1000), EINVAL), "unknown flag EINVAL");
    if (!host) {
        check(fails_with(memfd_create("x", MFD_EXEC), EACCES), "MFD_EXEC refused (strict W^X)");
        check(fails_with(memfd_create("x", MFD_HUGETLB), EINVAL), "MFD_HUGETLB EINVAL");
    }
    struct stat st;
    check(fstat(pool, &st) == 0 && S_ISREG(st.st_mode) && st.st_size == 0, "fstat new memfd");
    const size_t len = 3 * 4096 + 100;
    check(ftruncate(pool, len) == 0, "ftruncate");
    check(fstat(pool, &st) == 0 && st.st_size == (off_t)len, "fstat size");
    check(lseek(pool, 0, SEEK_END) == (off_t)len && lseek(pool, 0, SEEK_SET) == 0, "lseek");
    check(write(pool, "hello", 5) == 5, "write");
    char b5[8] = {0};
    check(pread(pool, b5, 5, 0) == 5 && memcmp(b5, "hello", 5) == 0, "pread");
    check(read(pool, b5, 4) == 4 && b5[0] == 0, "read at the position after write");
    check(pread(pool, b5, 8, len) == 0, "pread at the end returns 0");
    check((fcntl(pool, F_GETFL) & O_ACCMODE) == O_RDWR, "F_GETFL O_RDWR");
    section("memfd_create, ftruncate, fstat, read/write/pread, lseek");

    /* 2. strict W^X */
    if (!host) {
        errno = 0;
        check(mfail(mmap(0, len, PROT_READ | PROT_EXEC, MAP_SHARED, pool, 0), EACCES), "PROT_READ|PROT_EXEC shared refused");
        errno = 0;
        check(mfail(mmap(0, len, PROT_READ | PROT_WRITE | PROT_EXEC, MAP_SHARED, pool, 0), EACCES), "W+X shared refused");
        errno = 0;
        check(mfail(mmap(0, len, PROT_READ | PROT_EXEC, MAP_PRIVATE, pool, 0), EACCES), "PROT_EXEC private refused");
    }
    unsigned char *a = mmap(0, len, PROT_READ | PROT_WRITE, MAP_SHARED, pool, 0);
    check(a != MAP_FAILED, "mmap MAP_SHARED");
    if (a == MAP_FAILED)
        return 1;
    if (!host) {
        check(fails_with(mprotect(a, 4096, PROT_READ | PROT_EXEC), EACCES), "mprotect shared page to PROT_EXEC refused");
        check(fails_with(mprotect(a, 4096, PROT_READ | PROT_WRITE | PROT_EXEC), EACCES), "mprotect to W+X refused");
    }
    check(mprotect(a, 4096, PROT_READ) == 0 && mprotect(a, 4096, PROT_READ | PROT_WRITE) == 0, "mprotect read-only and back");
    section(host ? "W^X (host: not checked)" : "W^X: PROT_EXEC maps, mprotect to PROT_EXEC and MFD_EXEC refused");

    /* 3. one object, several maps */
    check(memcmp(a, "hello", 5) == 0, "map sees write()");
    for (size_t i = 0; i < len; i++)
        a[i] = pat(i, 1);
    unsigned char row[64];
    check(pread(pool, row, sizeof row, 8192) == (ssize_t)sizeof row && row[0] == pat(8192, 1) && row[63] == pat(8255, 1), "pread sees map stores");
    unsigned char *b = mmap(0, len, PROT_READ | PROT_WRITE, MAP_SHARED, pool, 0);
    check(b != MAP_FAILED && b != a && b[4000] == pat(4000, 1), "second map of the object");
    if (b != MAP_FAILED) {
        b[100] = 0x5A;
        check(a[100] == 0x5A, "store through one map visible in the other");
    }
    unsigned char *c = mmap(0, 4096, PROT_READ, MAP_SHARED, pool, 4096);
    check(c != MAP_FAILED && c[0] == a[4096] && c[4095] == a[8191], "read-only map at offset 4096");
    unsigned char *pv = mmap(0, len, PROT_READ | PROT_WRITE, MAP_PRIVATE, pool, 0);
    check(pv != MAP_FAILED && pv[1] == a[1], "MAP_PRIVATE map");
    if (pv != MAP_FAILED) {
        pv[0] = 'X';
        check(a[0] == pat(0, 1), "MAP_PRIVATE store stays private");
        check(munmap(pv, len) == 0, "munmap private map");
    }
    if (!host) {
        errno = 0;
        check(mfail(mmap(0, 5 * 4096, PROT_READ, MAP_SHARED, pool, 0), EINVAL), "shared map past the object's pages EINVAL");
    }
    section("two MAP_SHARED maps of one object coherent, MAP_PRIVATE a copy");

    /* 4. fork: MAP_SHARED pages are shared with the child, private pages are copied */
    unsigned char *anon = mmap(0, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    check(anon != MAP_FAILED, "anonymous map");
    anon[0] = 1;
    fflush(stdout);
    pid_t pid = fork();
    if (pid == 0) {
        a[200] = 0x77;
        anon[0] = 2;
        _exit(a[200] == 0x77 && b[200] == 0x77 ? 0 : 1);
    }
    check(pid > 0 && child_status(pid) == 0, "fork child");
    check(a[200] == 0x77 && b[200] == 0x77, "child's store to a MAP_SHARED page seen by the parent");
    check(anon[0] == 1, "child's store to a private page not seen");
    section("fork shares MAP_SHARED pages, private pages copied");

    /* 5. SCM_RIGHTS between processes, the wl_shm direction: the client makes and draws the buffer */
    int sv[2];
    check(socketpair(AF_UNIX, SOCK_STREAM, 0, sv) == 0, "socketpair");
    const size_t clen = 65536;
    fflush(stdout);
    pid = fork();
    if (pid == 0) {
        close(sv[0]);
        int m = memfd_create("lxshm-client", MFD_ALLOW_SEALING);
        if (m < 0 || ftruncate(m, clen) != 0)
            _exit(2);
        unsigned char *cm = mmap(0, clen, PROT_READ | PROT_WRITE, MAP_SHARED, m, 0);
        if (cm == MAP_FAILED)
            _exit(3);
        for (size_t i = 0; i < clen; i++)
            cm[i] = pat(i, 7);
        if (send_fd(sv[1], m, 'B') != 0)
            _exit(4);
        close(m); /* the mapping keeps the object; the parent now holds the only descriptor */
        char t = 0;
        if (read(sv[1], &t, 1) != 1 || t != 'R')
            _exit(5);
        /* exit without munmap: process exit drops this mapping */
        _exit(memcmp(cm + 1000, "ACK!", 4) == 0 && cm[999] == pat(999, 7) ? 0 : 6);
    }
    char tag = 0;
    int fd2 = recv_fd(sv[0], &tag);
    check(fd2 >= 0 && tag == 'B', "recvmsg SCM_RIGHTS");
    unsigned char *pm = MAP_FAILED;
    if (fd2 >= 0) {
        check(fstat(fd2, &st) == 0 && st.st_size == (off_t)clen, "fstat received memfd");
        pm = mmap(0, clen, PROT_READ | PROT_WRITE, MAP_SHARED, fd2, 0);
        check(pm != MAP_FAILED, "mmap received memfd");
    }
    if (pm != MAP_FAILED) {
        int same = 1;
        for (size_t i = 0; i < clen && same; i++)
            same = pm[i] == pat(i, 7);
        check(same, "client's drawing visible to the receiver");
        memcpy(pm + 1000, "ACK!", 4);
    }
    check(write(sv[0], "R", 1) == 1, "reply");
    check(pid > 0 && child_status(pid) == 0, "client saw the receiver's store");
    if (pm != MAP_FAILED) {
        check(pm[0] == pat(0, 7) && pm[clen - 1] == pat(clen - 1, 7) && memcmp(pm + 1000, "ACK!", 4) == 0, "buffer kept after the client exited");
        check(close(fd2) == 0 && pm[5000] == pat(5000, 7), "mapping outlives its last descriptor");
        check(munmap(pm, clen) == 0, "munmap received buffer"); /* frees lxshm-client */
    }
    /* a descriptor still in flight when the socket closes is dropped with it */
    fflush(stdout);
    pid = fork();
    if (pid == 0) {
        int m = memfd_create("lxshm-inflight", 0);
        if (m < 0 || ftruncate(m, 4096) != 0 || send_fd(sv[1], m, 'F') != 0)
            _exit(1);
        _exit(0);
    }
    check(pid > 0 && child_status(pid) == 0, "in-flight sender");
    check(close(sv[0]) == 0 && close(sv[1]) == 0, "close the socket pair with a memfd unread"); /* frees lxshm-inflight */
    section("SCM_RIGHTS: client buffer of 65536 bytes shared across processes, kept after the client exited");

    /* 6. exec: the new image maps an inherited memfd; the MFD_CLOEXEC pool descriptor is closed by execve */
    int m3 = memfd_create("lxshm-exec", 0);
    check(m3 >= 0 && ftruncate(m3, 4096) == 0, "memfd for exec");
    unsigned char *e3 = mmap(0, 4096, PROT_READ | PROT_WRITE, MAP_SHARED, m3, 0);
    check(e3 != MAP_FAILED, "map for exec");
    if (e3 != MAP_FAILED)
        e3[8] = 0x3C;
    check(fcntl(m3, F_GET_SEALS) == F_SEAL_SEAL && fails_with(fcntl(m3, F_ADD_SEALS, F_SEAL_GROW), EPERM), "no sealing without MFD_ALLOW_SEALING");
    char s1[16], s2[16], env[512];
    snprintf(s1, sizeof s1, "%d", m3);
    snprintf(s2, sizeof s2, "%d", pool);
    snprintf(env, sizeof env, "LD_LIBRARY_PATH=%s", libdir);
    fflush(stdout);
    pid = fork();
    if (pid == 0) {
        char *av[] = {"lxshm", "exec-child", s1, s2, 0};
        char *ev[] = {env, 0};
        execve(self, av, host ? ev : (char *[]){0});
        _exit(99);
    }
    check(pid > 0 && child_status(pid) == 0, "exec child");
    check(e3 != MAP_FAILED && memcmp(e3, "EXEC", 4) == 0, "exec'd image's store seen by the parent");
    check(close(m3) == 0, "close exec memfd");
    if (e3 != MAP_FAILED)
        check(munmap(e3, 4096) == 0, "munmap exec memfd"); /* frees lxshm-exec */
    section("exec: inherited memfd mapped by the new image, MFD_CLOEXEC memfd closed");

    /* 7. seals */
    check(fcntl(pool, F_GET_SEALS) == 0, "F_GET_SEALS 0 with MFD_ALLOW_SEALING");
    check(fails_with(fcntl(pool, F_ADD_SEALS, F_SEAL_WRITE), EBUSY), "F_SEAL_WRITE EBUSY while mapped writable");
    check(munmap(a, len) == 0 && (b == MAP_FAILED || munmap(b, len) == 0) && (c == MAP_FAILED || munmap(c, 4096) == 0), "munmap shared maps");
    check(fcntl(pool, F_ADD_SEALS, F_SEAL_WRITE) == 0, "F_SEAL_WRITE");
    check(fails_with(write(pool, "z", 1), EPERM) && fails_with(pwrite(pool, "z", 1, 0), EPERM), "write after F_SEAL_WRITE EPERM");
    errno = 0;
    check(mfail(mmap(0, len, PROT_READ | PROT_WRITE, MAP_SHARED, pool, 0), EPERM), "writable shared map after F_SEAL_WRITE EPERM");
    unsigned char *r = mmap(0, len, PROT_READ, MAP_SHARED, pool, 0);
    check(r != MAP_FAILED && r[100] == 0x5A && r[200] == 0x77 && r[300] == pat(300, 1), "read-only shared map of a sealed memfd");
    if (r != MAP_FAILED) {
        check(fails_with(mprotect(r, 4096, PROT_READ | PROT_WRITE), EACCES), "mprotect sealed map writable EACCES");
        check(munmap(r, len) == 0, "munmap sealed map");
    }
    unsigned char *w = mmap(0, len, PROT_READ | PROT_WRITE, MAP_PRIVATE, pool, 0);
    check(w != MAP_FAILED, "writable private map of a sealed memfd");
    if (w != MAP_FAILED) {
        w[0] = 1;
        check(munmap(w, len) == 0, "munmap private map of a sealed memfd");
    }
    check(fcntl(pool, F_ADD_SEALS, F_SEAL_SHRINK | F_SEAL_GROW) == 0, "F_SEAL_SHRINK | F_SEAL_GROW");
    check(fails_with(ftruncate(pool, 4096), EPERM) && fails_with(ftruncate(pool, 8 * 4096), EPERM), "ftruncate under SHRINK/GROW seals EPERM");
    check(fcntl(pool, F_ADD_SEALS, F_SEAL_SEAL) == 0 && fails_with(fcntl(pool, F_ADD_SEALS, F_SEAL_FUTURE_WRITE), EPERM), "F_SEAL_SEAL");
    check(fcntl(pool, F_GET_SEALS) == (F_SEAL_WRITE | F_SEAL_SHRINK | F_SEAL_GROW | F_SEAL_SEAL), "F_GET_SEALS");
    section("seals: WRITE (EBUSY while mapped writable), SHRINK, GROW, SEAL");

    /* 8. Incudela limits (documented in docs/linux-compat.md) */
    if (!host) {
        int m4 = memfd_create("lxshm-limits", 0);
        check(m4 >= 0 && ftruncate(m4, 8192) == 0, "memfd for limits");
        unsigned char *l4 = mmap(0, 8192, PROT_READ | PROT_WRITE, MAP_SHARED, m4, 0);
        check(l4 != MAP_FAILED, "map for limits");
        if (l4 != MAP_FAILED) {
            l4[4096] = 9;
            l4[4000] = 7;
            check(fails_with(ftruncate(m4, 4096), EBUSY), "shrink while mapped EBUSY");
            check(munmap(l4, 8192) == 0, "munmap for limits");
        }
        check(ftruncate(m4, 4000) == 0 && ftruncate(m4, 8192) == 0, "shrink then grow");
        unsigned char z[2] = {1, 1};
        check(pread(m4, z, 1, 4096) == 1 && z[0] == 0 && pread(m4, z + 1, 1, 4000) == 1 && z[1] == 0, "regrown bytes read as zero");
        check(fails_with(ftruncate(m4, 5 << 20), EFBIG), "over 4 MiB EFBIG");
        check(close(m4) == 0, "close limits memfd"); /* frees lxshm-limits */
        section("limits: shrink while mapped EBUSY, 4 MiB per memfd, shared map past the end EINVAL");
    }
    check(close(pool) == 0, "close pool"); /* frees lxshm-pool: nothing maps or holds any memfd now */
    printf("lxshm: %s (%d checks%s)\n", fails ? "FAIL" : "PASS", checks, host ? ", host" : "");
    return fails != 0;
}
