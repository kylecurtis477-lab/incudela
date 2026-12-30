/* lxpthread.c -- Phase 11 Linux threads: dynamically linked glibc 2.41 pthreads across CPU cores.
   Built by tools/glibc/dyn.sh, sealed --foreign and run only in the compat sandbox (run lxpthread).
   Covers clone3, legacy clone, TLS, mutexes, condition variables, timed and bitset futexes,
   concurrent mappings and descriptors, sandbox and W^X refusals, fork/wait, and group exit.
   The argument "single" is for the one-CPU boot and requires every worker to report only CPU 0.
   The host-only argument "host" is used by tests/lxpthread/run.sh. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/futex.h>
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define NW 4
static int checks, fails, host, single;
static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t cv = PTHREAD_COND_INITIALIZER;
static int counter, arrived, released;
static pid_t main_pid;
static __thread int tls_value = 11;

struct clone3_args {
    uint64_t flags, pidfd, child_tid, parent_tid, exit_signal, stack, stack_size, tls;
    uint64_t set_tid, set_tid_size, cgroup;
};

#define USER_BAD 0xffff800000000000ULL
#define THREAD_FLAGS (CLONE_VM | CLONE_FS | CLONE_FILES | CLONE_SIGHAND | CLONE_THREAD | \
                      CLONE_SYSVSEM | CLONE_CHILD_CLEARTID)

extern long raw_clone3(struct clone3_args *a, long size, void (*fn)(void));
__asm__(".text\n.globl raw_clone3\nraw_clone3:\n"
        "mov $435,%eax\nsyscall\ntest %rax,%rax\njnz 1f\n"
        "xor %ebp,%ebp\ncall *%rdx\nmov $60,%eax\nxor %edi,%edi\nsyscall\nud2\n"
        "1: ret\n.section .note.GNU-stack,\"\",@progbits\n.text\n");

static void check(int ok, const char *what) {
    checks++;
    if (!ok) {
        fails++;
        printf("lxpthread: FAIL %s (errno %d)\n", what, errno);
        fflush(stdout);
    }
}

static long long now_ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (long long)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}

static int cpu_now(void) {
    unsigned c = 99;
    syscall(SYS_getcpu, &c, NULL, NULL);
    return (int)c;
}

static void pause_ms(long ms) {
    struct timespec t = {ms / 1000, (ms % 1000) * 1000000};
    nanosleep(&t, NULL);
}

static int start(pthread_t *t, void *(*fn)(void *), void *arg) {
    pthread_attr_t a;
    int r = pthread_attr_init(&a);
    if (r) return r;
    r = pthread_attr_setstacksize(&a, 128 * 1024);
    if (!r) r = pthread_create(t, &a, fn, arg);
    pthread_attr_destroy(&a);
    return r;
}

static _Atomic unsigned cpus;
static _Atomic int active, overlapped;
static long tids[NW];

static void *worker(void *arg) {
    long i = (long)(intptr_t)arg;
    int bad = tls_value != 11;
    tls_value = 100 + (int)i;
    tids[i] = syscall(SYS_gettid);
    if (getpid() != main_pid) bad = 1;

    atomic_fetch_add(&active, 1);
    long long end = now_ms() + 1500;
    long long first = now_ms();
    for (;;) {
        int c = cpu_now();
        if (c >= 0 && c < 32) atomic_fetch_or(&cpus, 1u << c);
        unsigned m = atomic_load(&cpus);
        if (m && (m & (m - 1)) && atomic_load(&active) > 1) atomic_store(&overlapped, 1);
        if (single) sched_yield();
        if ((atomic_load(&overlapped) || single) && now_ms() - first >= 100 * single + 20) break;
        if (now_ms() >= end) break;
    }
    atomic_fetch_sub(&active, 1);

    pthread_mutex_lock(&mu);
    arrived++;
    pthread_cond_broadcast(&cv);
    while (!released) pthread_cond_wait(&cv, &mu);
    pthread_mutex_unlock(&mu);

    for (int n = 0; n < 500; n++) {
        pthread_mutex_lock(&mu);
        int v = counter;
        if ((n % 100) == 0) sched_yield();
        counter = v + 1;
        pthread_mutex_unlock(&mu);
        if (tls_value != 100 + (int)i) bad = 1;
    }
    return (void *)(intptr_t)bad;
}

static _Atomic int bit_word, bit_state, bit_result;
static void *bit_waiter(void *arg) {
    (void)arg;
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    t.tv_sec += 5;
    atomic_store(&bit_state, 1);
    long r = syscall(SYS_futex, &bit_word, FUTEX_WAIT_BITSET_PRIVATE, 0, &t, NULL, 1);
    atomic_store(&bit_result, r == 0 ? 1 : 2);
    return NULL;
}

static _Atomic int phase;
static volatile int *shared_page;
static void *tlb_worker(void *arg) {
    (void)arg;
    int bad = shared_page[0] != 1234;
    atomic_store(&phase, 1);
    while (atomic_load(&phase) != 2) { }
    if (shared_page[0] != 0) bad = 1;
    shared_page[0] = 5678;
    atomic_store(&phase, 3);
    while (atomic_load(&phase) != 4) { }
    if (shared_page[0] != 5678) bad = 1;
    return (void *)(intptr_t)bad;
}

/* Incudela refuses to close while another thread has an I/O syscall active; retry in that case. */
static int close_retry(int fd) {
    for (int n = 0; n < 1000; n++) {
        if (close(fd) == 0) return 0;
        if (host || errno != EBUSY) return -1;
        sched_yield();
    }
    return -1;
}

static const char *test_file;
static void *resource_worker(void *arg) {
    long i = (long)(intptr_t)arg;
    int bad = 0;
    for (int n = 0; n < 12; n++) {
        unsigned char *p = mmap(NULL, 3 * 4096, PROT_READ | PROT_WRITE,
                                MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        if (p == MAP_FAILED) return (void *)1;
        p[0] = (unsigned char)(i + 1);
        p[8192] = (unsigned char)(n + 1);
        if (mprotect(p, 4096, PROT_READ) != 0 || p[0] != (unsigned char)(i + 1)) bad = 1;
        int fd = open(test_file, O_RDONLY);
        if (fd < 0) bad = 1;
        else {
            char b;
            if (read(fd, &b, 1) != 1) bad = 1;
            int d = fcntl(fd, F_DUPFD, 0);
            if (d < 0) bad = 1;
            if (close_retry(fd) != 0) bad = 1;
            if (d >= 0 && close_retry(d) != 0) bad = 1;
        }
        if (p[8192] != (unsigned char)(n + 1)) bad = 1;
        if (munmap(p, 3 * 4096) != 0) bad = 1;
    }
    return (void *)(intptr_t)bad;
}

static int pipefd[2];
static _Atomic int pipe_ready;
static void *pipe_reader(void *arg) {
    (void)arg;
    char c = 0;
    atomic_store(&pipe_ready, 1);
    long n;
    do { n = read(pipefd[0], &c, 1); } while (n < 0 && errno == EINTR);
    return (void *)(intptr_t)(n == 1 && c == 'x' ? 0 : 1);
}

static _Atomic int hold;
static void *holder(void *arg) {
    (void)arg;
    pthread_mutex_lock(&mu);
    while (!atomic_load(&hold)) pthread_cond_wait(&cv, &mu);
    pthread_mutex_unlock(&mu);
    return NULL;
}

static _Atomic int raw_done;
static _Atomic int raw_tid;
static void raw_child(void) {
    atomic_store(&raw_tid, (int)syscall(SYS_gettid));
    atomic_store(&raw_done, 1);
}

static void *security_worker(void *arg) {
    (void)arg;
    int bad = 0;
    void *p = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (p == MAP_FAILED) return (void *)1;
    if (!host) {
        errno = 0;
        void *x = mmap(NULL, 4096, PROT_READ | PROT_WRITE | PROT_EXEC,
                       MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        if (x != MAP_FAILED || errno != EACCES) bad = 1;
        errno = 0;
        if (mprotect(p, 4096, PROT_READ | PROT_EXEC) != -1 || errno != EACCES) bad = 1;
        int fd = open("/efi/incudela/bin/cat", O_RDONLY);
        if (fd >= 0) { close(fd); bad = 1; }
        fd = open("/efi/incudela/docs/hello.sh", O_WRONLY);
        if (fd >= 0) { close(fd); bad = 1; }
        errno = 0;
        if (syscall(409, 0, 0, 0) != -1 || errno != ENOSYS) bad = 1;
    }
    munmap(p, 4096);
    return (void *)(intptr_t)bad;
}

static _Atomic int end_word;
static _Atomic int end_ready;
static void *end_spinner(void *arg) {
    (void)arg;
    atomic_fetch_add(&end_ready, 1);
    for (;;) __asm__ volatile("pause");
    return NULL;
}
static void *end_futex(void *arg) {
    (void)arg;
    atomic_fetch_add(&end_ready, 1);
    for (;;) syscall(SYS_futex, &end_word, FUTEX_WAIT_PRIVATE, 0, NULL, NULL, 0);
    return NULL;
}
static void *end_main(void *arg) {
    (void)arg;
    return NULL;
}

static int joined_ok(pthread_t t) {
    void *r = (void *)1;
    return pthread_join(t, &r) == 0 && r == NULL;
}

static long futex_wait_ts(int op, struct timespec *ts) {
    int word = 0;
    return syscall(SYS_futex, &word, op, 0, ts, NULL, FUTEX_BITSET_MATCH_ANY);
}

static long checked_clone3(struct clone3_args *a, long size, void (*fn)(void)) {
    long r = raw_clone3(a, size, fn);
    if (r < 0) {
        errno = (int)-r;
        return -1;
    }
    return r;
}

int main(int argc, char **argv) {
    host = argc > 1 && strcmp(argv[1], "host") == 0;
    single = argc > 1 && strcmp(argv[1], "single") == 0;
    test_file = host ? "/etc/passwd" : "/efi/incudela/docs/hello.sh";
    main_pid = getpid();
    pthread_t t[16];

    /* 1-4: parallel workers, default and custom stacks below. */
    int made = 0;
    for (int i = 0; i < NW; i++) {
        if (start(&t[i], worker, (void *)(intptr_t)i) != 0) break;
        made++;
    }
    check(made == NW, "pthread_create four workers");
    pthread_mutex_lock(&mu);
    while (arrived < made) pthread_cond_wait(&cv, &mu);
    check(arrived == made, "condition variable broadcast");
    released = 1;
    pthread_cond_broadcast(&cv);
    pthread_mutex_unlock(&mu);
    int ok = 1;
    for (int i = 0; i < made; i++) if (!joined_ok(t[i])) ok = 0;
    for (int i = 0; i < made; i++) {
        if (tids[i] == main_pid) ok = 0;
        for (int j = 0; j < i; j++) if (tids[i] == tids[j]) ok = 0;
    }
    check(ok && tls_value == 11, "per-thread TLS, distinct tids, shared pid");
    check(counter == made * 500, "mutex-protected shared counter");
    unsigned m = atomic_load(&cpus);
    printf("lxpthread: worker CPU mask 0x%x\n", m);
    fflush(stdout);
    if (single)
        check(m == 1, "workers ran on the only CPU");
    else
        check(m != 0 && (m & (m - 1)) != 0 && atomic_load(&overlapped), "workers ran on multiple CPUs");

    /* 6 */
    struct timespec dl;
    clock_gettime(CLOCK_REALTIME, &dl);
    dl.tv_nsec += 30000000;
    if (dl.tv_nsec >= 1000000000) { dl.tv_sec++; dl.tv_nsec -= 1000000000; }
    int never = 0;
    pthread_mutex_lock(&mu);
    int rc = 0;
    while (rc == 0 && !never) rc = pthread_cond_timedwait(&cv, &mu, &dl);
    pthread_mutex_unlock(&mu);
    check(rc == ETIMEDOUT, "pthread_cond_timedwait timeout");

    /* 7-9 */
    int word = 1;
    errno = 0;
    ok = syscall(SYS_futex, &word, FUTEX_WAIT_PRIVATE, 0, NULL, NULL, 0) == -1 && errno == EAGAIN;
    errno = 0;
    ok = ok && syscall(SYS_futex, (char *)&word + 1, FUTEX_WAIT_PRIVATE, 0, NULL, NULL, 0) == -1 && errno == EINVAL;
    errno = 0;
    ok = ok && syscall(SYS_futex, &word, FUTEX_WAKE_BITSET_PRIVATE, 1, NULL, NULL, 0) == -1 && errno == EINVAL;
    check(ok, "futex rejects stale, misaligned and empty-bitset requests");

    struct timespec rel = {0, 30000000};
    long long before = now_ms();
    errno = 0;
    ok = futex_wait_ts(FUTEX_WAIT_PRIVATE, &rel) == -1 && errno == ETIMEDOUT;
    ok = ok && now_ms() - before >= 20;
    struct timespec mono;
    clock_gettime(CLOCK_MONOTONIC, &mono);
    mono.tv_nsec += 30000000;
    if (mono.tv_nsec >= 1000000000) { mono.tv_sec++; mono.tv_nsec -= 1000000000; }
    errno = 0;
    ok = ok && futex_wait_ts(FUTEX_WAIT_BITSET_PRIVATE, &mono) == -1 && errno == ETIMEDOUT;
    clock_gettime(CLOCK_REALTIME, &dl);
    dl.tv_nsec += 30000000;
    if (dl.tv_nsec >= 1000000000) { dl.tv_sec++; dl.tv_nsec -= 1000000000; }
    errno = 0;
    ok = ok && futex_wait_ts(FUTEX_WAIT_BITSET_PRIVATE | FUTEX_CLOCK_REALTIME, &dl) == -1 && errno == ETIMEDOUT;
    struct timespec invalid = {0, 1000000000};
    errno = 0;
    ok = ok && futex_wait_ts(FUTEX_WAIT_PRIVATE, &invalid) == -1 && errno == EINVAL;
    check(ok, "relative, monotonic and realtime futex timeouts");

    ok = start(&t[0], bit_waiter, NULL) == 0;
    if (ok) {
        while (!atomic_load(&bit_state)) sched_yield();
        long long end = now_ms() + 3000;
        int wrong = 0;
        /* Let the waiter enter the kernel before probing a nonmatching bit. */
        pause_ms(30);
        for (int n = 0; n < 3; n++) {
            if (syscall(SYS_futex, &bit_word, FUTEX_WAKE_BITSET_PRIVATE, 1, NULL, NULL, 2) != 0) wrong = 1;
            pause_ms(10);
        }
        long woke = 0;
        while (now_ms() < end && !atomic_load(&bit_result)) {
            woke += syscall(SYS_futex, &bit_word, FUTEX_WAKE_BITSET_PRIVATE, 1, NULL, NULL, 1);
            pause_ms(10);
        }
        joined_ok(t[0]);
        ok = !wrong && atomic_load(&bit_result) == 1 && woke >= 0;
    }
    check(ok, "bitset futex wakes only matching waiters");

    /* 10 */
    size_t stack_len = 64 * 1024;
    void *stack = mmap(NULL, stack_len, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    ok = stack != MAP_FAILED;
    int clear = -1;
    if (ok) {
        struct clone3_args a;
        memset(&a, 0, sizeof(a));
        a.flags = THREAD_FLAGS | CLONE_CHILD_SETTID;
        a.child_tid = (uintptr_t)&clear;
        a.stack = (uintptr_t)stack;
        a.stack_size = stack_len;
        errno = 0;
        ok = checked_clone3(&a, 8, raw_child) == -1 && errno == EINVAL;
        a.stack = USER_BAD;
        errno = 0;
        ok = ok && checked_clone3(&a, sizeof(a), raw_child) == -1;
        a.stack = (uintptr_t)stack;
        a.flags = THREAD_FLAGS | CLONE_NEWUSER;
        errno = 0;
        ok = ok && checked_clone3(&a, sizeof(a), raw_child) == -1 && errno == EINVAL;
        a.flags = THREAD_FLAGS | CLONE_CHILD_SETTID;
        unsigned char ext[96];
        memset(ext, 0, sizeof(ext));
        memcpy(ext, &a, sizeof(a));
        ext[95] = 1;
        errno = 0;
        ok = ok && checked_clone3((struct clone3_args *)ext, sizeof(ext), raw_child) == -1 && errno == E2BIG;
        long id = checked_clone3(&a, sizeof(a), raw_child);
        ok = ok && id > 0;
        if (id > 0) {
            int v;
            while ((v = __atomic_load_n(&clear, __ATOMIC_ACQUIRE)) != 0) {
                struct timespec short_t = {0, 10000000};
                syscall(SYS_futex, &clear, FUTEX_WAIT_PRIVATE, v, &short_t, NULL, 0);
            }
            ok = ok && atomic_load(&raw_done) && atomic_load(&raw_tid) == id;
        }
        munmap(stack, stack_len);
    }
    check(ok, "clone3 shared-address-space thread and invalid requests");

    /* 11 */
    shared_page = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    ok = shared_page != MAP_FAILED;
    if (ok) {
        shared_page[0] = 1234;
        ok = start(&t[0], tlb_worker, NULL) == 0;
        if (ok) {
            while (atomic_load(&phase) != 1) sched_yield();
            void *addr = (void *)shared_page;
            munmap(addr, 4096);
            void *q = mmap(addr, 4096, PROT_READ | PROT_WRITE,
                           MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED, -1, 0);
            ok = q == addr;
            atomic_store(&phase, 2);
            while (atomic_load(&phase) != 3) sched_yield();
            ok = ok && mprotect(addr, 4096, PROT_READ) == 0;
            atomic_store(&phase, 4);
            if (!joined_ok(t[0])) ok = 0;
            munmap(addr, 4096);
        }
    }
    check(ok, "unmap, replacement and protection visible across CPUs");

    /* 12 */
    made = 0;
    for (int i = 0; i < NW; i++) {
        if (start(&t[i], resource_worker, (void *)(intptr_t)i) != 0) break;
        made++;
    }
    ok = made == NW;
    for (int i = 0; i < made; i++) if (!joined_ok(t[i])) ok = 0;
    check(ok, "concurrent mapping and descriptor operations");

    /* 13 */
    ok = pipe2(pipefd, 0) == 0;
    if (ok) {
        ok = start(&t[0], pipe_reader, NULL) == 0;
        if (ok) {
            while (!atomic_load(&pipe_ready)) sched_yield();
            pause_ms(30);
            if (!host) {
                errno = 0;
                ok = close(pipefd[0]) == -1 && errno == EBUSY;
                errno = 0;
                int other = dup(pipefd[1]);
                if (other < 0) ok = 0;
                else {
                    errno = 0;
                    if (dup2(other, pipefd[0]) != -1 || errno != EBUSY) ok = 0;
                    close(other);
                }
            }
            char c = 'x';
            if (write(pipefd[1], &c, 1) != 1) ok = 0;
            if (!joined_ok(t[0])) ok = 0;
        }
        if (close(pipefd[0]) != 0) ok = 0;
        if (close(pipefd[1]) != 0) ok = 0;
    }
    check(ok, "close and dup2 preserve a descriptor in a blocking read");

    /* 14 */
    ok = start(&t[0], security_worker, NULL) == 0 && joined_ok(t[0]);
    check(ok, "worker thread keeps sandbox capabilities and strict W^X");

    /* 15: fill the thread table, refuse one more, release and reuse. */
    made = 0;
    atomic_store(&hold, 0);
    int limit = host ? 0 : 8;
    for (int i = 0; i < limit; i++) {
        if (start(&t[i], holder, NULL) != 0) break;
        made++;
    }
    ok = made == limit;
    if (!host) {
        pthread_t extra;
        int e = start(&extra, end_main, NULL);
        if (e == 0) { pthread_join(extra, NULL); ok = 0; }
        else if (e != EAGAIN) ok = 0;
    }
    pthread_mutex_lock(&mu);
    atomic_store(&hold, 1);
    pthread_cond_broadcast(&cv);
    pthread_mutex_unlock(&mu);
    for (int i = 0; i < made; i++) if (!joined_ok(t[i])) ok = 0;
    for (int i = 0; i < 12; i++) {
        if (start(&t[0], end_main, NULL) != 0 || !joined_ok(t[0])) { ok = 0; break; }
    }
    check(ok, "thread limit and repeated slot reuse");

    /* 16 */
    ok = pthread_create(&t[0], NULL, end_main, NULL) == 0 && joined_ok(t[0]);
    check(ok, "glibc default thread stack");

    /* 17 */
    fflush(stdout);
    pid_t child = fork();
    if (child == 0) {
        pthread_t a, b;
        if (start(&a, end_spinner, NULL) || start(&b, end_futex, NULL)) _exit(90);
        while (atomic_load(&end_ready) != 2) sched_yield();
        pause_ms(20);
        syscall(SYS_exit_group, 7);
        _exit(91);
    }
    int status = 0;
    ok = child > 0 && waitpid(child, &status, 0) == child && WIFEXITED(status) && WEXITSTATUS(status) == 7;
    check(ok, "fork and exit_group end spinning and futex-waiting threads");

    /* 18 */
    fflush(stdout);
    child = fork();
    if (child == 0) {
        pthread_t a;
        if (start(&a, end_main, NULL)) _exit(92);
        pthread_join(a, NULL);
        syscall(SYS_exit, 5);
        _exit(93);
    }
    status = 0;
    ok = child > 0 && waitpid(child, &status, 0) == child && WIFEXITED(status) && WEXITSTATUS(status) == 5;
    check(ok, "forked child's exit status");

    if (!fails) printf("lxpthread: PASS (%d checks)\n", checks);
    else printf("lxpthread: FAILED (%d of %d checks)\n", fails, checks);
    fflush(stdout);
    return fails ? 1 : 0;
}
