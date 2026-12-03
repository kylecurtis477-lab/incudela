# Linux compatibility (Phase 11.1)

Forge can run static x86-64 Linux programs through a **Linux syscall personality**
(`examples/kernel/linux.cudi`). It is a second syscall table, not a second kernel: memory, the
console, scheduling and capabilities are Forge's, seen through Linux numbers and Linux structs.

## Who may run under it (the 6.4 gate)

A Linux image is one whose ELF header says EI_OSABI = 3, or EI_OSABI = 0 (the System V default,
used by most static musl builds) with a PT_GNU_RELRO program header (`elf_is_linux` in
`examples/kernel/user.cudi`). Incudela programs are also EI_OSABI = 0, but `fld` does not emit
GNU_RELRO, so they stay Incudela. It runs only if **all** of these hold:

1. It is **sealed** (`tools/cudseal.py`): the verifier's unsafe report matches the audited baseline
   and the build key signed it. Unsealed (reason 1) and tampered (reason 5) images are refused before
   the ABI byte is looked at. The seal covers the OSABI byte, so a Forge program cannot be re-tagged
   after sealing.
2. The Linux layer is up (`compat_sandbox_ready`, set by `lx_init` at boot).
3. It was launched **in the compat sandbox**: sh `run app`, i.e. syscall 426 (exec with sandbox),
   which verifies with `SEAL_USER | SEAL_COMPAT`. The process gets only the handles its
   `/efi/incudela/apps/<app>.mf` manifest grants (Phase 5.3 / 10.2), plus its sealed capabilities.

Every other path still refuses it with reason 6 ("Linux ABI image needs the compatibility sandbox"):
plain `exec` from sh, the boot loader's init, the seal self-test (`linuxabi`, and `osabi0` for an
OSABI 0 Linux image when that file is on the ESP; an older disk without `osabi0`, such as the
61b3e85 old-to-new kexec ESP, skips that self-test check). Today the only Linux
images on the ESP are built here from source (`lxtest`); no third-party binary is shipped.

Inside the personality a process reaches **only** the Linux table. No Forge syscall is reachable,
including the driver (400+), kexec/ktest (408/409, still also gated by `ktest_hooks`) and grant
syscalls: they return -ENOSYS like any unknown number.

## Syscalls (11.1a to 11.1e, then item 9; 64 in all)

| nr | name | notes |
|----|------|-------|
| 0 | read | Forge read on the fd (grants and rights checked); a `/data` fd whose inode was unlinked or reused -> ESTALE |
| 1 | write | Forge write; a `/data` fd whose inode was unlinked or reused -> ESTALE |
| 2 | open | (11.1e part 4, item 9) no cwd, so the path must be absolute and name a held directory handle's label exactly (-> a dup of that handle, sharing its position) or lie under it (-> openat(handle, rest)); relative, `..`, outside every handle, or a mere label prefix -> EACCES; write flags on the ESP, /obj or `/proc` -> EROFS; write flags on `/data` (a mounted Incudela FS granted with `wdir`) create, trunc, append or exclusive-create a user-visible file; O_TRUNC zeros the stale tail and releases unused blocks, so a later sparse write leaves zeros in the gap; kernel and object-store names under `/data` -> EACCES; O_DIRECTORY / O_CLOEXEC as for openat |
| 3 | close | |
| 87 | unlink | (item 9) a user-visible `/data` file through a held `wdir` handle with CAP_WRITE; reserved names and paths outside `/data` -> EACCES; missing -> ENOENT; a still-open fd of the unlinked file (and of a later file created in the same inode slot) gets ESTALE on read, write, fstat and lseek; close and fcntl still work |
| 89 | readlink | (item 9 batch 4) the target of a `/proc` symlink (`/proc/self` is the decimal pid, `/proc/self/exe` is the image path); not NUL-terminated; a regular file -> EINVAL; ungranted / missing paths as for open |
| 267 | readlinkat | (item 9 batch 4) like readlink, relative to a held `/proc` handle or AT_FDCWD with an absolute path |
| 262 | newfstatat | (item 9 batch 4) path resolved like open/openat, then fstat; AT_EMPTY_PATH with an empty path stats the handle; AT_SYMLINK_NOFOLLOW does not follow a `/proc` symlink; AT_NO_AUTOMOUNT is ignored; other flags -> EINVAL; bad buffer -> EFAULT |
| 8 | lseek | (11.1e part 12) FAT32 files: SEEK_SET 0 / SEEK_CUR 1 / SEEK_END 2; past the end is allowed (reads there return 0), a result below 0 or another whence -> EINVAL; a directory only rewinds (SEEK_SET 0, else EINVAL); the console -> ESPIPE; bad fd -> EBADF; a `/data` fd whose inode was unlinked or reused -> ESTALE |
| 20 | writev | (11.1e part 2) iovecs copied in one at a time, each through write (same fd checks); iovcnt > 1024 -> EINVAL, bad iov -> EFAULT; a later fault or short write returns the bytes so far |
| 33 | dup2 | (11.1e part 11) dup's rules (rights carried over, grant ledger counted), then the copy moves to newfd; what newfd held is closed only once the dup succeeded; newfd is not close-on-exec; oldfd == newfd returns it after checking oldfd; bad oldfd or newfd >= 16 -> EBADF |
| 35 | nanosleep | (11.1e part 9) sleeps whole 10 ms scheduler ticks (100 Hz), rounded up, capped at one day; not interrupted by signals yet, so rem is never written; tv_nsec >= 1e9 or negative tv_sec -> EINVAL, bad pointer -> EFAULT |
| 63 | uname | (11.1e part 3) sysname `Linux`, nodename `forge`, release `0.2.6-forge`, version `#1 Forge Linux compat sandbox`, machine `x86_64`, domainname `(none)`; bad pointer -> EFAULT |
| 72 | fcntl | (11.1e part 7, item 9) F_DUPFD 0 / F_DUPFD_CLOEXEC 1030 (dup's rules, lowest free fd >= arg; arg >= 16 -> EINVAL), F_GETFD 1 / F_SETFD 2 (FD_CLOEXEC), F_GETFL 3 (console O_RDWR; a `/data` file O_RDONLY / O_WRONLY / O_RDWR and O_APPEND when opened that way; an F_SOCK is O_RDWR, plus O_NONBLOCK when set; everything else O_RDONLY), F_SETFL 4 sets O_NONBLOCK on an F_SOCK (other types still only when it changes nothing; other flags -> EINVAL); bad fd -> EBADF, other commands -> EINVAL |
| 79 | getcwd | (11.1e part 8) always "/" (returns 2, the length with the NUL): there is no working directory, relative paths stay EACCES; size < 2 -> ERANGE, bad pointer -> EFAULT |
| 4 | stat | (11.1e part 5) path resolved exactly like open (absolute, at or under a held directory handle; else EACCES / ENOENT), then fstat of that handle, which is closed again; bad buffer -> EFAULT |
| 6 | lstat | (11.1e part 6, item 9 batch 4) like stat 4, but does not follow a `/proc` symlink (`/proc/self` is S_IFLNK); a regular FAT32 file is unchanged |
| 5 | fstat | (11.1c, item 9 batch 4) 144-byte struct stat: st_dev 0xF0, st_ino = first cluster + 1, st_mode S_IFREG 0444 / S_IFDIR 0555 (0755 for `/data`) / S_IFLNK 0777 (`/proc` symlinks, st_size is the target length) / S_IFCHR 0620 (console, st_rdev 0x401) / S_IFIFO 0600, st_size, st_blksize 4096, st_blocks; bad fd -> EBADF, bad pointer -> EFAULT, revoked grant -> EACCES; a `/data` fd whose inode was unlinked or reused -> ESTALE |
| 107 | geteuid | (11.1e part 10) 1000, the uid the auxv already reports (AT_UID = AT_EUID = AT_GID = AT_EGID = 1000): an ordinary unprivileged id, because a sandboxed image holds no root capability and nothing in the kernel checks Linux uids; getuid 102 / getgid 104 / getegid 108 are not in the table yet (ENOSYS) and would return the same 1000 |
| 217 | getdents64 | (11.1c, item 9 batch 4) linux_dirent64 records (d_ino synthetic, d_off = directory position, d_type DT_DIR / DT_REG / DT_LNK, 8-byte aligned); buffer must be >= 768 bytes (else EINVAL); non-directory -> ENOTDIR, no read right -> EPERM, revoked grant -> EACCES; a `/proc` listing includes `self` (DT_LNK) and the caller's pid (DT_DIR) |
| 59 / 322 | execve / execveat | (11.1d) sealed Linux images only, reached through a held handle (see Exec below); Forge, unsealed or tampered images -> ENOEXEC, no cwd (relative path, AT_FDCWD) or outside every handle -> EACCES, live clone()d threads -> EBUSY, bad pointers -> EFAULT, argv over 16 entries / 127 bytes -> E2BIG, an argument with a space -> EINVAL, unknown flags -> EINVAL |
| 13 | rt_sigaction | (11.1d part 2) signals 1..31; sigsetsize must be 8; SIGKILL / SIGSTOP, unknown flags (SA_ONSTACK included), or a handler without SA_RESTORER -> EINVAL; bad pointers -> EFAULT; SIG_IGN drops a pending one |
| 14 | rt_sigprocmask | (11.1d part 2) per-thread blocked set; SIG_BLOCK / SIG_UNBLOCK / SIG_SETMASK, other how -> EINVAL; SIGKILL / SIGSTOP silently stay unblocked |
| 15 | rt_sigreturn | (11.1d part 2) restores the frame written at delivery (see Signals); a frame without the Forge magic, or rip / rsp outside user space -> killed with SIGSEGV |
| 62 | kill | (11.1d part 2) only its own pid (or 0); any other pid -> EPERM, logged (the sandbox); signal 0 probes; > 31 -> EINVAL |
| 234 | tgkill | (11.1d part 2) tgid must be its own pid (else EPERM); tid must be its main thread or a live clone()d thread (else ESRCH) |
| 257 | openat | (11.1c) only relative to a directory handle the sandbox holds (Forge `openat` rules: no absolute paths, no `..`); AT_FDCWD with a relative path -> EACCES (there is no ambient cwd); AT_FDCWD with an absolute path follows open (11.1e), write/create/truncate/append flags -> EROFS, O_DIRECTORY on a file -> ENOTDIR; O_CLOEXEC / O_NONBLOCK / O_NOFOLLOW / O_LARGEFILE accepted |
| 9 | mmap | anonymous private, or a file-backed mapping of a granted regular file (item 9); PROT_EXEC -> EACCES (W^X: no new code), MAP_FIXED -> EINVAL; MAP_SHARED+PROT_WRITE of an ESP / FAT file -> EACCES; of a `/data` (Incudela FS) file with CAP_WRITE, stores are visible to read() and write() is visible in the mapping (same process), and munmap/exit write the file back; MAP_PRIVATE is a copy; r8/r9 come from the saved frame |
| 22 / 293 | pipe / pipe2 | (item 9) a 4096-byte ring with a read end and a write end; close of the write end is EOF, close of the read end is EPIPE and SIGPIPE (default action ends the writer, status 128+13; SIG_IGN or a blocked SIGPIPE then write returns EPIPE); pipe2 accepts only O_CLOEXEC (O_NONBLOCK -> EINVAL); fstat is S_IFIFO 0600; lseek -> ESPIPE; bad pointer -> EFAULT |
| 53 | socketpair | (item 9) AF_UNIX SOCK_STREAM, SOCK_DGRAM or SOCK_SEQPACKET: two connected bidirectional ends (4096-byte ring each way); close of one end is EOF on read and EPIPE plus SIGPIPE on write for the other (default action ends the writer; SIG_IGN then EPIPE); SOCK_CLOEXEC and SOCK_NONBLOCK are accepted on the type (a non-blocking read or write that would wait returns EAGAIN); fcntl F_SETFL can set O_NONBLOCK on an F_SOCK; at most 8 Sock objects exist system-wide (pairs, listeners and datagram sockets share the 8-slot table); a process may own at most 6; abstract names and UDP loopback ports are scoped to the sandbox instance (fork keeps the same sid; default deny across sandboxes); AF_INET -> EAFNOSUPPORT, any other type (SOCK_RAW) -> ESOCKTNOSUPPORT, nonzero protocol -> EPROTONOSUPPORT; fstat is S_IFSOCK 0600; lseek -> ESPIPE; bad pointer -> EFAULT; a SOCK_DGRAM or SOCK_SEQPACKET pair keeps message boundaries (see sendto and recvfrom); a closed SOCK_SEQPACKET peer is EOF / EPIPE |
| 41 | socket | (item 9) AF_UNIX SOCK_STREAM, SOCK_DGRAM or SOCK_SEQPACKET, or AF_INET SOCK_DGRAM (loopback only, protocol 0 or 17): an unbound socket (same type flags as socketpair); a stream or sequenced-packet write or read before connect/accept -> ENOTCONN; a datagram write with no destination -> EDESTADDRREQ; AF_INET SOCK_STREAM (protocol 0 or 6) is loopback only; AF_INET SOCK_SEQPACKET -> ESOCKTNOSUPPORT; other AF_INET protocols -> EPROTONOSUPPORT; other types -> ESOCKTNOSUPPORT; other domains -> EAFNOSUPPORT |
| 49 | bind | (item 9) AF_UNIX abstract addresses (`sun_path[0] == 0`) and pathnames (an in-sandbox namespace key only; no host or Incudela FS inode is created or opened); already bound -> EINVAL; name in use -> EADDRINUSE (SO_REUSEADDR does not override a name); addrlen < 2 or > 110 -> EINVAL; bad fd -> EBADF, not a socket -> ENOTSOCK, bad pointer -> EFAULT. Pathname and abstract names are distinct and are scoped to the sandbox instance (default deny across sandboxes). AF_INET SOCK_DGRAM or SOCK_STREAM: INADDR_ANY or INADDR_LOOPBACK, port 0 assigns an unused ephemeral port in 0xC000..0xEFFF; a non-loopback address -> EADDRNOTAVAIL, except that AF_INET SOCK_STREAM may bind 10.0.2.15 (the NIC address) with the `/net` grant (EACCES without it, EADDRNOTAVAIL with no NIC, EADDRINUSE if that port is bound to 10.0.2.15 in any sandbox or used by a live NIC connection, a connection in TIME_WAIT included unless the socket set SO_REUSEADDR); an overlapping bind of the same type (same port, INADDR_ANY overlaps every address) -> EADDRINUSE (TCP and UDP have separate port spaces); addrlen < 16 -> EINVAL |
| 50 | listen | (item 9) on a bound AF_UNIX SOCK_STREAM or SOCK_SEQPACKET socket, or a bound AF_INET SOCK_STREAM socket; backlog 0 is 1, more than 8 is 8; listen on a connected socketpair end or an unbound socket -> EINVAL. On a socket bound to 10.0.2.15 it is a NIC listener (TCP passive open; EACCES without the `/net` grant): the backlog counts queued connections plus handshakes in progress, and a SYN beyond it gets a RST; listening again changes the backlog |
| 42 | connect | (item 9) on an AF_UNIX SOCK_STREAM or SOCK_SEQPACKET socket: a bound or unbound client connects to a listening abstract or pathname name; completes immediately and queues a new connected pair for accept; missing name or a closed listener -> ECONNREFUSED; already connected -> EISCONN; a full listen queue blocks or returns EAGAIN if O_NONBLOCK. On an AF_UNIX SOCK_DGRAM socket: sets a default destination (a bound abstract or pathname datagram name); a missing name -> ECONNREFUSED; connect on a socketpair end -> EISCONN; listen and accept stay EOPNOTSUPP. On an AF_INET SOCK_DGRAM socket: sets a default destination (INADDR_ANY or INADDR_LOOPBACK; the peer need not exist); an unbound socket is auto-bound to INADDR_ANY and an ephemeral port; a non-loopback address -> EADDRNOTAVAIL; already connected -> EISCONN. On an AF_INET SOCK_STREAM socket: a bound or unbound client connects to a listening INADDR_ANY or INADDR_LOOPBACK port in the same sandbox; completes immediately and queues a new connected pair for accept (no NIC, no wire handshake); a missing listener -> ECONNREFUSED; already connected -> EISCONN; a full listen queue blocks or returns EAGAIN if O_NONBLOCK; INADDR_ANY as the destination is treated as loopback; ports are scoped to the sandbox instance (default deny). Any other IPv4 address is a real TCP connection over the NIC (kernel `tcp.cudi`; virtio-net, else e1000; QEMU user networking, guest 10.0.2.15/24, gateway 10.0.2.2): it needs a `/net` handle from the manifest (`read /net`; otherwise EACCES), and a NIC (otherwise ENETUNREACH); no ARP reply -> EHOSTUNREACH; a RST to the SYN -> ECONNREFUSED; no SYN-ACK -> ETIMEDOUT; a blocking connect waits for the handshake; a non-blocking connect (SOCK_NONBLOCK or F_SETFL O_NONBLOCK) returns EINPROGRESS, then ppoll reports POLLOUT (success) or POLLERR (failure) and SO_ERROR holds 0 or the errno (cleared when read); a second connect while the handshake is in progress is EALREADY; 10.0.2.15 itself, 127.x other than 127.0.0.1, 0.x, broadcast and multicast -> ENETUNREACH; a socket bound to 127.0.0.1 -> ENETUNREACH. getsockname then reports 10.0.2.15 and the ephemeral port, getpeername the peer. A peer FIN reads as EOF; shutdown(SHUT_WR) or the last close sends FIN after the queued data; a peer RST makes reads return 0 and writes EPIPE (ECONNRESET is not reported yet). When we close first (our FIN before the peer's), the connection stays in TIME_WAIT for 2 MSL once both FINs are ACKed: 60 s by default (MSL 30 s, as Linux), the boot token incudela.tcp_tw_ms=N (1000..60000) changes it, and tests/os/lxtcp.sh boots with 3000. During it the local port stays in use, a retransmitted peer FIN is ACKed again, a SYN or RST for that 4-tuple is ignored, and a connect from a socket bound to the same local port to the same peer is EADDRNOTAVAIL |
| 43 / 288 | accept / accept4 | (item 9) return the server end of a queued connection; accept4 accepts SOCK_CLOEXEC and SOCK_NONBLOCK; an empty queue blocks or returns EAGAIN if O_NONBLOCK; a peer address, if requested, is the unnamed AF_UNIX family (addrlen 2), or the client's sockaddr_in for AF_INET (on a NIC listener the remote host and port, e.g. 10.0.2.2 for a QEMU hostfwd) |
| 44 | sendto | (item 9) six arguments (fd, buf, len, flags, dest, addrlen). On an AF_UNIX SOCK_DGRAM socket: one message to the abstract or pathname name given (a bound datagram socket), or to the peer of a socketpair end or the default destination when no address is given. On an AF_UNIX SOCK_SEQPACKET socket: one framed message on a connected pair (ENOTCONN if not connected; an address is EISCONN when connected); an address after connect or on a connected pair end -> EISCONN; no address and no default destination -> EDESTADDRREQ; a missing name or a closed peer -> ECONNREFUSED; more than 512 bytes -> EMSGSIZE; a full receiver ring blocks, or returns EAGAIN with O_NONBLOCK or MSG_DONTWAIT; a bad family -> EAFNOSUPPORT; flags other than MSG_DONTWAIT and MSG_NOSIGNAL -> EOPNOTSUPP. On an AF_INET SOCK_DGRAM socket: one message to the loopback address given, or to the default destination when no address is given; a missing receiver drops the datagram and still returns n; an address after connect -> EISCONN; no address and no default destination -> EDESTADDRREQ; a non-loopback address -> EADDRNOTAVAIL; an unbound socket is auto-bound. On a stream socket it is send: no address, and flags may be MSG_DONTWAIT and/or MSG_NOSIGNAL (other flags are EOPNOTSUPP); an address on a connected stream is EISCONN, on an unconnected one EOPNOTSUPP; MSG_NOSIGNAL returns EPIPE without SIGPIPE |
| 45 | recvfrom | (item 9) six arguments (fd, buf, len, flags, src, addrlenp). On an AF_UNIX SOCK_DGRAM or SOCK_SEQPACKET socket: one message (a buffer shorter than the message gets the first bytes and the rest is dropped; an empty datagram returns 0; a sequenced-packet socket must be connected, else ENOTCONN; a closed sequenced-packet peer is EOF); with a source address the sender's name is stored (an abstract name, or a pathname with a trailing NUL in addrlen when it fits; at most the caller's addrlen bytes) and the full length written back, or 0 if the sender has no name; after connect, messages whose sender is not the default destination are dropped; an empty queue blocks, or returns EAGAIN with O_NONBLOCK or MSG_DONTWAIT; a bad addrlen pointer -> EFAULT before the message is taken. read and write on a datagram socket are recv and send. On an AF_INET SOCK_DGRAM socket the source is a 16-byte sockaddr_in (family, port, addr). On a stream socket it is recv with addrlen 0 |
| 46 | sendmsg | (item 9) three arguments (fd, msg, flags). Gathers `msg_iov` (IOV_MAX 1024) into one send. A datagram or sequenced-packet send is one message (EMSGSIZE over 512 bytes). AF_UNIX may carry `SCM_RIGHTS` (SOL_SOCKET); each fd is a dup with the same rights. Passing stays in the same sandbox sid (default deny). AF_INET SCM_RIGHTS is EOPNOTSUPP; a control buffer shorter than a cmsghdr is ignored; a null control with a non-zero controllen is EFAULT; a malformed cmsghdr is EINVAL; an unknown cmsg is EOPNOTSUPP. Flags are MSG_DONTWAIT and MSG_NOSIGNAL, as for sendto. A name on a connected stream is EISCONN. Each call keeps its msghdr, gathered bytes and parsed `SCM_RIGHTS` Files in its own per-call scratch on its kernel stack (nothing file-scope), so a sendmsg that sleeps on a full buffer keeps its own fds while other calls run. |
| 47 | recvmsg | (item 9) three arguments (fd, msg, flags). Receives into the iovec (one datagram, or up to 512 stream bytes). `SCM_RIGHTS` fds are installed in the receiver's table. A short control buffer or a plain read/recvfrom sets MSG_CTRUNC and closes leftover fds; unread rights are closed when the message is dropped or the socket is closed. A received socket fd that would exceed SOCK_PROC_MAX is not installed (MSG_CTRUNC). MSG_DONTWAIT is accepted on stream, datagram and sequenced-packet sockets; a truncated datagram or sequenced-packet message sets MSG_TRUNC in `msg_flags`. The sender name is written to `msg_name` when one is given. The iovec, control buffer, received bytes and popped `SCM_RIGHTS` Files are per-call scratch on the caller's kernel stack: two processes asleep in recvmsg (or sendmsg) at once, on one CPU or several, never see each other's pointers, data or fds. A socket that is only reachable through in-flight `SCM_RIGHTS` (passed into its own queue, or a ring of in-flight sockets) is collected when an fd closes, as Linux `unix_gc` does: its queued rights are dropped, its slot is freed and its peer sees EOF/EPIPE. Rights a client queued on a connection that is never accepted are dropped when the client and then the listener close (a new socket in that slot inherits nothing). |
| 51 | getsockname | (item 9) the local AF_UNIX address of a socket (an abstract name after bind, a pathname with a trailing NUL in addrlen when it fits, or addrlen 2 if unnamed). A short buffer copies what fits and still reports the full length. On a connected stream, the accept end is the listener's name and the connect end is the client's bind name (unnamed if it did not bind). AF_INET: a 16-byte sockaddr_in (unbound is port 0 addr 0) |
| 52 | getpeername | (item 9) the peer AF_UNIX address. A connected stream or socketpair end: the other end's local name (addrlen 2 if unnamed). A datagram socket after connect: the default destination. Unconnected or listening: ENOTCONN. AF_INET after connect: a 16-byte sockaddr_in |
| 48 | shutdown | (item 9) SHUT_RD (0), SHUT_WR (1) or SHUT_RDWR (2) on a connected stream or a datagram with a default destination; unconnected or listening -> ENOTCONN; how > 2 -> EINVAL; not a socket -> ENOTSOCK. SHUT_RD discards the receive buffer and later reads return 0; SHUT_WR makes later writes return EPIPE plus SIGPIPE (or EPIPE without SIGPIPE if the send used MSG_NOSIGNAL) and the peer's reads return 0 after draining. The fd stays open. Idempotent |
| 54 | setsockopt | (item 9) five arguments (fd, level, optname, optval, optlen). SOL_SOCKET (1) only; another level -> ENOPROTOOPT. SO_REUSEADDR (2) is settable (a nonzero int stores 1); optlen < 4 -> EINVAL; a bad pointer -> EFAULT. On AF_INET SOCK_DGRAM, two sockets that both have SO_REUSEADDR may bind the same loopback port; it does not override EADDRINUSE on an AF_UNIX abstract name. On AF_INET and AF_INET6 SOCK_STREAM a bind to 10.0.2.15 or fec0::15 with SO_REUSEADDR may take a port held only by a connection in TIME_WAIT (as on Linux; a connect on the same 4-tuple is still EADDRNOTAVAIL). Other options -> ENOPROTOOPT. Not a socket -> ENOTSOCK, bad fd -> EBADF |
| 55 | getsockopt | (item 9) five arguments (fd, level, optname, optval, optlenp). SOL_SOCKET only; another level or an unknown option -> ENOPROTOOPT. Reports SO_TYPE, SO_ACCEPTCONN (1 iff listening), SO_ERROR (0 in this slice), SO_DOMAIN, SO_PROTOCOL (0 on AF_UNIX, 17 on AF_INET SOCK_DGRAM), SO_SNDBUF and SO_RCVBUF (4096), and SO_REUSEADDR. Copies min(optlen, 4) bytes of the int and writes that length back. A bad pointer -> EFAULT. Not a socket -> ENOTSOCK, bad fd -> EBADF |
| 11 | munmap | |
| 12 | brk | Linux semantics: returns the current break on failure |
| 24 | sched_yield | (11.1b) |
| 16 | ioctl | console fds: TCGETS (cooked, echoing termios), TIOCGWINSZ (framebuffer rows x cols, 25x80 on serial); other requests -> ENOTTY, non-console -> ENOTTY, bad fd -> EBADF |
| 39 / 110 / 186 | getpid / getppid / gettid | getpid is the process (main thread) id; gettid is per thread |
| 56 | clone | (11.1b threads; item 9 fork-style) thread clone still requires CLONE_VM\|FS\|FILES\|SIGHAND\|THREAD, plus SYSVSEM, SETTLS, PARENT_SETTID, CHILD_SETTID, CHILD_CLEARTID, DETACHED; at most 8 clone()d threads live; a clone whose flags are only the CSIGNAL byte (musl's fork, typically SIGCHLD) is a process fork; other flag combinations or a bad thread stack -> EINVAL, TLS above USER_TOP -> EPERM, no slot -> EAGAIN |
| 57 | fork | (item 9) eager-copy process fork; the child returns 0, the parent the child's pid; cloexec bits, signal dispositions and the blocked mask are inherited; pending signals are not |
| 58 | vfork | (item 9) the same eager-copy process fork as 57; address spaces are not shared and the parent is not suspended. Ash uses vfork to run a simple external command |
| 61 | wait4 | (item 9) reaps a child; WNOHANG is honoured; other options -> EINVAL; a non-null rusage is zeroed; the status word is Linux's `(exit_code & 0xff) << 8` |
| 202 | futex | (11.1b) FUTEX_WAIT / FUTEX_WAKE (PRIVATE flag accepted); stale value -> EAGAIN, misaligned or kernel address -> EINVAL, timeouts -> EINVAL (not yet), other ops -> ENOSYS |
| 218 | set_tid_address | sets the calling thread's clear-child-tid word, returns its tid |
| 60 / 231 | exit / exit_group | exit ends one clone()d thread (the main thread waits for the others first); exit_group ends the whole process |
| 158 | arch_prctl | (11.1b) ARCH_SET_FS (address must be below USER_TOP, else EPERM), ARCH_GET_FS (bad pointer -> EFAULT); ARCH_SET_GS / others -> EINVAL |
| 271 | ppoll | (11.1e part 13, item 9) files, directories and the console are always ready (a console read then blocks as usual); an F_SOCK reports real POLLIN / POLLOUT and ppoll waits if only sockets are in the set and none are ready; timeout and sigmask are unused; a closed fd -> POLLNVAL, a negative fd skipped; nfds > 64 -> EINVAL, bad pointer -> EFAULT |
| other | | -ENOSYS, counted per process (`Proc.lx_unsup`), first 4 logged: `linux: pid N syscall X not supported -> ENOSYS` |

Errno values are Linux's: Forge's error codes were already the negated Linux errnos.

## Registers

The Linux ABI preserves every register except rax, rcx and r11 across `syscall`. Since 11.1a the
kernel's syscall frame (`examples/kernel/user.cudi`, `SF_SIZE = 128`) saves rdi, rsi, rdx, r10, r8 and
r9 and restores them on return, for Forge programs too (previously they were zeroed). A fresh exec
still starts with all registers zero. The kexec handoff carries the bigger frame (format v4; since v5 inside a process-state v1 record, pstate.cudi) and the
process's ABI (record word +56, bit 40).

## Thread-local storage (11.1b)

Each kernel `Thread` has an `fsbase`. `arch_prctl(ARCH_SET_FS)` stores it and loads
IA32_FS_BASE (MSR 0xC0000100) at once; `schedule_l` reloads the MSR whenever the next thread's
`fsbase` differs from the current one. The kernel itself never uses FS, so the MSR always belongs to
the running user thread. fork copies the caller's FS base, exec resets it to 0, and the kexec
handoff carries it (process record word +120).

## Threads and futex (11.1b part 2)

- `clone` reuses the fork path in thread mode (`sys_fork(frame, ustack)`): a new kernel Thread with
  a copy of the caller's syscall frame (rax = 0, RSP = the new stack), the same Proc and page tables,
  the caller's FPU state and FS base (or the CLONE_SETTLS one). It is listed in `Proc.xthr[8]`.
- All threads of a process are pinned to the CPU its main thread runs on: no cross-CPU TLB
  shootdown is needed for munmap/brk, and futex check-then-sleep is atomic with interrupts off.
  Parallel threads on several CPUs are future work.
- Futex waiters sit in a 64-entry kernel table keyed by (address space, user address).
- CLONE_CHILD_CLEARTID: when a thread exits the kernel writes 0 to the word and FUTEX_WAKEs it
  (pthread_join).
- Group exit (exit_group, or the main thread exiting first): the process is marked exiting; every
  waiter is woken; each other thread ends at its next syscall, futex wake-up or user-mode timer tick;
  the main thread waits until it is the last, then exits with the group status. Threads are freed
  with the process: `linux: pid N finished: K threads created, all joined and freed; ...`.
- Limits: a thread blocked in a console read delays a group exit until the read returns; close of
  an fd returns EBUSY while another thread is inside read/write/ioctl; kexec already refuses sandboxed
  Linux processes, so threads never need to cross a kexec.

## Test: lxthreads

`run lxthreads` (examples/user/lxthreads.cud, raw syscalls only): 4 clone()d workers, each on its
own mmap'd stack with its own TLS block, add 2000 each to one counter under a futex mutex (three-state
lock, yielding inside the critical section so the others sleep in FUTEX_WAIT): `counter 8000 (expected
8000)`. Then per-thread `%fs` checks, distinct gettid and shared getpid, join through
CLONE_CHILD_CLEARTID, futex EAGAIN/EINVAL, clone(fork) reaped by wait4, and a group exit with one thread
spinning in user mode and one asleep in FUTEX_WAIT: `lxthreads: PASS (10 checks)`, the kernel's
`6 threads created, all joined and freed` and `[lxthreads exited 0 (sandboxed)]`.

## Process start

exec of a Linux image builds the System V x86-64 start stack at `USTACK_TOP - 1024`:

    rsp -> argc
           argv[0..argc-1]   argv[0] = last path component, then the space-separated args
           NULL
           NULL              (empty environment)
           auxv: AT_PAGESZ 4096, AT_ENTRY, AT_UID/EUID/GID/EGID 1000, AT_SECURE 0,
                 AT_RANDOM -> 16 bytes, AT_EXECFN -> the path, AT_NULL

AT_RANDOM bytes are rdtsc-seeded splitmix64. That is enough for a test program's stack canary; it is
**not** a cryptographic RNG.

## Test: lxtest

`examples/user/lxtest.cud` is a Linux program written in Cuditor with no Forge runtime: a naked
`_start` hands rsp to `lx_main`, and every call is a raw `syscall` with Linux numbers. build.sh
compiles it with cudc/fas/fld, sets EI_OSABI = 3, then seals it. tests/os/run.sh checks:

- `lxtest` from plain sh -> `verify: /efi/incudela/bin/lxtest refused: Linux ABI image needs the compatibility sandbox`
- `run lxtest` -> argc/argv, 9 auxv entries (AT_PAGESZ, AT_ENTRY == &_start, AT_SECURE, AT_RANDOM),
  brk grow/touch/shrink, mmap/munmap, the PROT_EXEC and MAP_FIXED refusals, TCGETS/TIOCGWINSZ,
  ENOTTY/EBADF, getpid/gettid/set_tid_address/getppid, 12 registers preserved across a syscall,
  TLS (arch_prctl SET/GET_FS, `%fs:0` self pointer read 400000 times across 400 yields and timer
  preemptions, plus the EPERM/EFAULT/EINVAL refusals), Forge syscall 409 -> ENOSYS, then
  `lxtest: PASS (30 checks)` and `[lxtest exited 0 (sandboxed)]`.

## Files (11.1c)

A sandboxed Linux binary has no root capability and no cwd: it reaches files only through the
handles its manifest grants (from fd 4 on). `openat(dirfd, path, flags)` maps to Forge `openat` on
that handle, so the grant ledger, the audit log and revocation all apply unchanged (an `openat`
appears in `audit` as a use of the grant). Everything is read-only: write-ish flags get EROFS before
any lookup. `getdents64` converts Forge directory records into linux_dirent64 in a kernel buffer
(the directory is asked for at most rem*11/28 bytes so converted records always fit), which is why
it needs a buffer of at least 768 bytes (glibc and musl use 32 KiB). `fstat` synthesizes a stat
from the handle's type, size and first cluster.

## Test: lxfs

`run lxfs` (manifest `examples/apps/lxfs.mf`: `dir /efi/incudela/docs`, fd 4) fstats the console
(S_IFCHR) and the dir (S_IFDIR), lists it with getdents64 (2 records: `Long File Name Notes.txt`,
`big.bin`, both DT_REG; a second call returns 0), opens `big.bin` with openat + O_CLOEXEC, fstats it
(S_IFREG, 98304 bytes) and reads 4096 bytes, then checks the refusals: AT_FDCWD, absolute and `..`
paths -> EACCES, O_WRONLY -> EROFS, O_DIRECTORY on a file -> ENOTDIR, a missing name -> ENOENT,
fstat of a bad fd -> EBADF, getdents64 on the console -> ENOTDIR and with a 100-byte buffer ->
EINVAL. 14 checks; it exits with the failure count.

## Exec (11.1d)

The process stays in the compat sandbox across execve: same pid, same sandbox name, no root
capability (it was dropped at `run` and nothing gives it back). The image is reached only through a
handle the process already holds:

- `execve("/abs/path", argv, envp)`: the path must start with the label of one of its directory
  handles with LOOKUP (a manifest `dir` grant is labelled with its path), and the rest is opened
  relative to that handle exactly like `openat` (no `..`, grant ledger and revocation apply).
- `execveat(dirfd, name, argv, envp, 0)`: `name` relative to `dirfd`; AT_FDCWD -> EACCES.
- `execveat(fd, "", argv, envp, AT_EMPTY_PATH)`: the file handle itself (fexecve).

The file needs READ on its handle, is charged to its grant as an `exec` use in `audit`, and is
verified with SEAL_USER | SEAL_COMPAT: an unsealed or tampered image fails the seal, and a sealed
Incudela image (OSABI 0) is refused because a Linux process may only become another Linux process. After
the checks, handles opened with O_CLOEXEC are closed; all others (including the manifest grants) are
kept, and `caps &= new seal's caps` -- carried or narrowed, never widened. argv[1..] are passed
(space-joined, at most 16 / 127 bytes), envp is not (the new image starts with an empty
environment, as at `run`). execve while clone()d threads live -> EBUSY (Linux would kill them; not
yet).

## Test: lxexec

`run lxexec` (manifest `examples/apps/lxexec.mf`: `dir /efi/incudela/bin`, fd 4) runs three images in
one process. Stage 1 checks the refusals (Forge `cat`, `unsealed`, `tampered` -> ENOEXEC;
`/efi/incudela/docs/big.bin`, a relative path, `..`, AT_FDCWD -> EACCES; bad path / argv pointers ->
EFAULT; an argument with a space -> EINVAL), opens `hello` twice (once O_CLOEXEC) and execve()s
`/efi/incudela/bin/lxexec stage2 ...`. Stage 2 checks the same pid, the O_CLOEXEC fd gone (EBADF), the
plain fd and fd 4 still there, AT_FDCWD still refused, then `execveat(4, "lxexec")` -> stage 3, which
checks fexecve (AT_EMPTY_PATH) of the held Forge `hello` -> ENOEXEC and an unknown flag -> EINVAL.
21 checks across the three images.

## Signals (11.1d part 2)

Signals 1..31, delivered only to the process itself (kill / tgkill of any other pid -> EPERM, logged
`linux: pid N kill(a, s) refused: outside the sandbox (only its own pid)`). Pending signals are per
process (kill) or per thread (tgkill); the blocked set is per thread, inherited by clone() and kept
across execve (handlers reset to SIG_DFL, as on Linux).

- Delivery happens on the way out of a Linux syscall (lowest unblocked signal first); a thread
  waiting in futex is not interrupted.
- A handler runs with rdi = signo, rsi = siginfo (si_signo, si_code SI_USER or SI_TKILL or
  SEGV_MAPERR / SEGV_ACCERR, si_pid or si_addr), rdx = the frame. Its signal is blocked unless
  SA_NODEFER; SA_RESETHAND resets it to SIG_DFL. It returns through its SA_RESTORER.
- The frame is Forge's own layout, not Linux's ucontext: 20 words below the red zone, word 0 the
  restorer, 1 magic | signo, 2 saved mask, 3 rax (the interrupted syscall's result), 4..11 rcx rdx
  rsi rdi r8 r9 r10 r11, 12 rip, 13 rsp, 14 rflags, 16..19 siginfo. A handler may edit rip / rax
  (lxsig does, to step over a faulting instruction); rt_sigreturn keeps rflags to the arithmetic
  flags + IF and refuses a kernel rip / rsp. Callee-saved registers survive through the handler's ABI.
  rt_sigreturn restores rcx and r11 as well: it stores them in the thread (`sig_rx`) and sets the
  syscall frame's pad word to point there, and the exit path (user.cudi `sigret_exit`) then leaves by
  iretq, since sysret would need rcx = rip and r11 = rflags. Every other syscall still leaves by sysret.
- A user page fault with a SIGSEGV handler installed and unblocked runs it
  (`linux: pid N SIGSEGV at rip=.. addr=.. -> its handler`); otherwise the process is killed as before.
- Default actions: SIGCHLD, SIGURG, SIGWINCH, SIGCONT and the stop signals are ignored (no job
  control); every other signal ends the process with status 128 + signo
  (`linux: pid N killed by signal S (default action)`).

## Test: lxsig

`run lxsig` (35 checks): rt_sigaction refusals; a SA_SIGINFO handler run by kill(self) (siginfo,
the signal blocked inside the handler, the mask and kill's result restored by rt_sigreturn);
SIG_BLOCK keeps SIGUSR1 pending until SIG_SETMASK; SIGKILL / SIGSTOP unblockable; tgkill of its own
tid (SI_TKILL), an unknown tid -> ESRCH, pid 1 -> EPERM; SIG_IGN, SIGCHLD ignored by default,
SA_RESETHAND; a read of 0x10 (SEGV_MAPERR) and a write to its own code (SEGV_ACCERR), each resumed
by the handler past the instruction with a new rax; and a load that faults with rcx = 0x5A5A0000 and
r11 = 0xA5A5 sees both intact after the resume (`rcx + r11 ... 1515890085`). `run lxsig term` sends itself SIGTERM with the
default action and exits 143.

## Test: lxproc

`run lxproc` (examples/user/lxproc.cud, raw syscalls only; manifest `dir /efi/incudela/docs` and
`dir /proc`): newfstatat of a granted file matches stat and fstat (including AT_EMPTY_PATH on the
directory handle and a relative name under it); ungranted / missing / `..` / a bad buffer are
EACCES, ENOENT, EACCES, EFAULT. lstat and newfstatat(AT_SYMLINK_NOFOLLOW) of `/proc/self` are
S_IFLNK; stat of `/proc/self` is S_IFDIR; readlink of `/proc/self` is the decimal pid; readlink and
readlinkat of `/proc/self/exe` return `/efi/incudela/bin/lxproc`; a regular file is EINVAL; a write
open of `/proc` is EROFS; getdents64 of `/proc` includes `self` (DT_LNK) and the pid (DT_DIR);
syscall 409 is ENOSYS. `lxproc: PASS (N checks)` and `[lxproc exited 0 (sandboxed)]`.

## Not yet

- Timed futex waits, FUTEX_REQUEUE/WAKE_OP, threads running in parallel on several CPUs.
- Real-time signals (32..64), sigaltstack, signals to other processes, interrupting a futex wait.
- AF_UNIX pathname bind and connect are done (an in-sandbox namespace only; no host FS exposure; default deny across sandboxes; SO_REUSEADDR does not override EADDRINUSE). AF_INET SOCK_DGRAM and SOCK_STREAM loopback are done (INADDR_ANY and INADDR_LOOPBACK only; loopback stream connect is in-kernel). AF_INET SOCK_STREAM connect to any other IPv4 address is a real TCP active open over virtio-net or e1000 (kernel `tcp.cudi`, QEMU user networking; needs the `/net` manifest grant; no UDP over the NIC, no TIME_WAIT). A SOCK_STREAM bind to 10.0.2.15 (the NIC address; the same grant, else EACCES; the port is global across sandboxes, else EADDRINUSE) and listen make a NIC listener: an incoming SYN gets a SYN-ACK, the peer's ACK queues the connection, and accept returns it with the peer's address (passive open). A SYN with no NIC listener on its port, or when the listener's queue plus its handshakes in progress reach the backlog, is refused with a RST (as Linux with tcp_abort_on_overflow). A listener on INADDR_ANY stays loopback only in this slice. `run lxipc tcpin` (tests/os/lxtcp.sh) checks it with the Cuditor host peer tests/os/tcpinpeer.cud connecting in through a QEMU hostfwd. The same is done for AF_INET6 on [fec0::15]: the `/net` grant (EACCES without it), one NIC port space shared with 10.0.2.15 (EADDRINUSE across families and sandboxes), the SYN-ACK, backlog and RST rules above, and accept / getpeername returning a 28-byte sockaddr_in6. in6addr_any (::) is not made NIC-wide: with no AF_INET6 loopback it would be the only AF_INET6 wildcard, so a bind to :: or ::1 stays EOPNOTSUPP (a documented limit, like the loopback-only INADDR_ANY). `run lxipc tcpin6` (37 checks) checks it with the Cuditor host peer tests/os/tcpin6peer.cud (fec0::98), which is the whole network of a QEMU stream netdev because QEMU 10's hostfwd is IPv4 only: after the guest's listeners exist its connect to [fec0::98]:7000 is refused (the ready signal), the peer resolves fec0::15 by NDP and connects in with 12000 bytes, a SYN with no listener and a second SYN to a full backlog 1 get a RST. AF_INET6 is SOCK_STREAM only: connect to any address other than :: and ::1 (ECONNREFUSED: no AF_INET6 listener can exist) is the same TCP active open over IPv6 (guest fec0::15 on QEMU slirp's fec0::/64, static, no SLAAC or DAD; on-link neighbors found by NDP Neighbor Solicitation, no Neighbor Advertisement is EHOSTUNREACH; anything off fec0::/64 goes via the router fec0::2; IPv4-mapped, link-local and multicast addresses are ENETUNREACH; MSS min(peer, 1440); no extension headers); getsockname and getpeername write a 28-byte sockaddr_in6; AF_INET6 bind and listen work on [fec0::15] only (below; :: and ::1 are EOPNOTSUPP, another address EADDRNOTAVAIL) and AF_INET6 SOCK_DGRAM is ESOCKTNOSUPPORT in this slice. NIC-side ephemeral TCP ports are allocated globally across sandboxes (the guest has one IPv4 and one IPv6 address; `tcp_find` / `tcp6_find` match only the 4-tuple) and are chosen at random in 49152..61439 (RFC 6056); loopback names stay per sandbox; `os/lxtcp` has two sandboxes connect to the same IPv4 host peer (b starts only after a's established line is already on the console, with a still connected) and requires distinct local ports. shutdown (48) is done on a connected stream or a datagram with a default destination. setsockopt (54) and getsockopt (55) are done for SOL_SOCKET options (SO_REUSEADDR is settable; on AF_INET SOCK_DGRAM it allows two binds to the same loopback port when both sockets have the flag). AF_UNIX SOCK_STREAM and SOCK_DGRAM socketpair, abstract bind/listen/accept/connect for streams, abstract bind with sendto/recvfrom and connect as a default destination for datagrams, and getsockname and getpeername are done, including SOCK_NONBLOCK and ppoll on a socket. pipe2 O_NONBLOCK is still EINVAL. At most 8 Sock objects exist system-wide (pairs, listeners and datagram sockets share the table); a process may own at most 6. Abstract names and UDP loopback ports are scoped to the sandbox instance (fork keeps the same sid; default deny across sandboxes; a cross-sandbox manifest grant is not in this slice). send/sendto accept MSG_DONTWAIT and MSG_NOSIGNAL (EPIPE without SIGPIPE). sendmsg (46) and recvmsg (47) gather or scatter a msghdr iovec; AF_UNIX SCM_RIGHTS is done (recvmsg installs the fds; MSG_CTRUNC and close of leftover or unread rights; passing stays in the same sandbox, default deny). AF_UNIX SOCK_SEQPACKET is done (connection-oriented like a stream, message boundaries like a datagram; AF_INET SOCK_SEQPACKET stays ESOCKTNOSUPPORT). A same-process coherent MAP_SHARED file map of `/data` is done (file-backed MAP_PRIVATE is a copy; MAP_SHARED+PROT_WRITE of an ESP file stays EACCES). Writable files on `/data` are done (an explicitly created Incudela FS partition only). A read-only `/proc` (`self` and `self/exe` only; a `dir /proc` grant is required) is done. vfork is implemented as an eager-copy fork (not a shared-memory vfork).
- Busybox (the Phase 11.1 acceptance test) needs a third-party static binary; it will be added only
  after the owner approves downloading one, and it will run under the same gate (sealed + sandboxed).
## BusyBox acceptance (11.1e)

BusyBox is built from source only; no prebuilt third-party binary is used.

- Sources (fetched into `$BB_SRC`, default /workspace/bb, outside the repo), pinned in `tools/busybox/build.sh`:
  - busybox-1.38.0.tar.bz2, sha256 matches busybox.net's .sha256; GPG signature GOOD (Denys Vlasenko, C9E9416F76E610DBD09D040F47B70C55ACC9965B).
  - musl-1.2.5.tar.gz: good signature (gpg GOODSIG/VALIDSIG, made 2024-02-29 20:08 CST) by the musl libc key `8364 8929 0BB6 B70F 99FF  DA05 56BC DB59 3020 450F` (musl libc <musl@libc.org>, created 2014-04-27). The fingerprint was cross-checked on 2026-11-03 against three independent sources that agree: musl.libc.org/musl.pub, keyserver.ubuntu.com, and Debian's packaging (sources.debian.org musl 1.2.5-3 `debian/upstream/signing-key.asc`); keys.openpgp.org has no copy. The key is kept at `tools/busybox/keys/musl.pub.asc` (import it into `$BB_SRC/gnupg`); the SHA-256 pin, which also matches Alpine's published sha512, still applies.
  - make-4.4.1.tar.gz (host had no make): GPG signature made in 2023 by a key that has since expired (EXPKEYSIG, accepted with a note).
- Host compiler: Debian gcc 14.2.0, used to build make and musl; BusyBox is compiled with `musl-gcc --static`. bzip2 decompression uses Python's bz2 (`tools/busybox/bzip2` shim). The build runs as `build/busybox-build` (tools/busybox/build.cud); `tools/busybox/build.sh` is kept as the reference.
- Config: `tools/busybox/busybox.config` (allnoconfig + a small applet set).
- Image: static EXEC at 0x400000, EI_OSABI set to 3 (the build still pokes the byte; an unpoked musl image is also detected as Linux because it has PT_GNU_RELRO), sealed `cudseal.py --foreign` (level 3, unsafe 0, caps 0). `--foreign` also accepts EI_OSABI = 0 with PT_GNU_RELRO. `image_verify` refuses a level-3 seal on anything but a capability-free Linux image (reason 8); the 6.4 gate still refuses it outside the compat sandbox.
- Manifest `examples/apps/busybox.mf`: one `dir /efi/incudela/docs` grant.

Status: echo, true, false, basename, env work. Added: writev 20 (11.1e part 2; seq, expr now work; lxtest checks it); uname 63 (11.1e part 3: sysname Linux, nodename forge, release 0.2.6-forge, machine x86_64; `uname -s -m` works). open 2 (11.1e part 4: absolute paths under a grant; wc, sha256sum and cat of granted files work, a file outside is EACCES). stat 4 (11.1e part 5; `ls` of a directory outside the grant -> Permission denied). lstat 6 (11.1e part 6; same as stat, no symlinks). fcntl 72 (11.1e part 7; `ls` of the granted directory and `printf` work). getcwd 79 (11.1e part 8; `pwd` prints /). nanosleep 35 (11.1e part 9; `sleep 1` works). geteuid 107 (11.1e part 10; ash starts without an ENOSYS, `sh -c exit 3` exits 3). dup2 33 (11.1e part 11; ash `<` / `>` redirections). lseek 8 (11.1e part 12; `tail` works). ppoll 271 (11.1e part 13; ash's `read` builtin). 11.1 accepted: `busybox sh /efi/incudela/docs/hello.sh` (functions, loops, arithmetic, case, test, a `while read` over a redirected file, printf) runs to completion in the sandbox; the config also enables grep, test and head/tail options. Fork (57), vfork (58, the same eager-copy fork), fork-style clone, pipe (22), pipe2 (293) and file-backed mmap are implemented and tested by `run lxipc`. Ash pipelines and ash running an external command are in the gate: `run busybox sh /efi/incudela/docs/pipeline.sh` (a builtin pipeline, a pipeline to `/efi/incudela/docs/busybox wc`, and a simple `/efi/incudela/docs/busybox echo`). The manifest still grants only `dir /efi/incudela/docs`; `/efi/incudela/bin` stays denied, so a sealed copy of busybox is installed under docs for the external command. A `sh -c` line with `${IFS}` is not used for a pipeline: IFS includes a newline and breaks the script. Writable files on `/data` (item 9 batch 3) are tested by `run lxwrite` in `tests/os/lxwrite.sh`, not in the main boot script (that boot has no Incudela partition). The personality has 64 syscalls, including unlink 87, newfstatat, readlink, a read-only `/proc`, socketpair, AF_UNIX abstract bind, listen, accept, accept4 and connect, sendto, recvfrom, sendmsg and recvmsg (AF_UNIX SOCK_DGRAM and AF_INET SOCK_DGRAM loopback), getsockname and getpeername, shutdown, and SOL_SOCKET setsockopt and getsockopt. send/sendto accept MSG_DONTWAIT and MSG_NOSIGNAL; sendmsg and recvmsg gather or scatter a msghdr iovec; AF_UNIX SCM_RIGHTS is done. Abstract names and UDP loopback ports are scoped to the sandbox instance; a process may own at most 6 of the 8 system-wide Sock objects.

## Application pass/fail list (item 9)

Updated 2026-11-30 (AF_UNIX SOCK_SEQPACKET). Programs are launched with `run` in the OS boot script unless noted.

### Pass

- `lxtest`, `lxthreads`, `lxfs`, `lxexec`, `lxsig` (existing Linux personality tests).
- `osabi0`: a tiny static Linux program with EI_OSABI = 0 and PT_GNU_RELRO, sealed `--foreign`. When the image is on the ESP, the boot self-test and a bare `osabi0` are refused with reason 6, and `run osabi0` exits 0 in the sandbox. The self-test skips the osabi0 check on an older ESP that does not have the file (the 61b3e85 old-to-new kexec disk). Incudela programs (also OSABI 0, no GNU_RELRO) are unchanged.
- `lxipc`: pipe and pipe2, fork, vfork and `clone(SIGCHLD)` reaped by wait4, a file-backed mmap of `/efi/incudela/docs/hello.sh`, AF_UNIX SOCK_STREAM, SOCK_DGRAM and SOCK_SEQPACKET `socketpair`, abstract bind, listen, accept, accept4 and connect, AF_UNIX SOCK_DGRAM sendto/recvfrom (message boundaries, connect as a default destination), AF_UNIX SOCK_SEQPACKET (connection-oriented, message boundaries, EOF/EPIPE on a closed peer), getsockname and getpeername, AF_INET SOCK_DGRAM and SOCK_STREAM loopback, off-machine AF_INET SOCK_STREAM connect without the `/net` grant (EACCES) and with no NIC (ENETUNREACH), the AF_INET6 SOCK_STREAM errors that need no NIC, shutdown, and SOL_SOCKET getsockopt/setsockopt. A write to a pipe or socket with no reader raises SIGPIPE (default action ends the writer; with SIG_IGN the write returns EPIPE). `send`/`sendto` with `MSG_NOSIGNAL` returns EPIPE without SIGPIPE; `MSG_DONTWAIT` is accepted on stream and datagram send/sendto. `SOCK_NONBLOCK` and fcntl `F_SETFL` `O_NONBLOCK` make a read or write that would wait return EAGAIN; `ppoll` reports real socket readiness and waits when only sockets are in the set. All socket kinds share one 8-slot system-wide table; a process may own at most 6. Abstract names and UDP loopback ports are scoped to the sandbox instance (a same-sandbox fork still shares names; two sandboxes cannot see each other; a cross-sandbox manifest grant is not in this slice). `sendmsg`/`recvmsg` gather or scatter a msghdr iovec, including AF_UNIX SCM_RIGHTS (a truncated datagram sets MSG_TRUNC). `run lxipc iso-srv` / `run lxipc iso-cli` covers isolation (756 checks, up from 754: an AF_INET6 bind to ::1 is EOPNOTSUPP and to fec0::99 EADDRNOTAVAIL; before that 754, up from 735: AF_INET6 SOCK_STREAM socket, getsockname [::]:0, SO_DOMAIN and SO_PROTOCOL, bind and listen EOPNOTSUPP, short address EINVAL, wrong family EAFNOSUPPORT, ::1 and :: ECONNREFUSED, EACCES without `/net`, ENETUNREACH with no NIC and for IPv4-mapped and link-local addresses; before that 735, up from 732: an off-machine connect without the `/net` grant is EACCES and with no NIC ENETUNREACH; before that 732, up from 714: two recvmsg callers and a sendmsg caller asleep at once keep their own msghdr, data and fds; SCM_RIGHTS cycles are collected without leaking a slot, and a socket still reachable through an open reader is delivered; rights queued on a never-accepted connection are dropped when the listener closes). A bare `lxipc` without `run` is refused.
- BusyBox applets already in the 11.1e gate: echo, true, false, basename, env, seq, expr, uname, wc, sha256sum, cat of a granted file, ls of a granted directory and a denied one, printf, pwd, sleep, `sh -c exit 3`, ash `<` / `>` redirections, tail, `sh /efi/incudela/docs/hello.sh`, grep.
- Ash pipelines and ash running an external command, via `run busybox sh /efi/incudela/docs/pipeline.sh`: a builtin `echo | while read` pipeline, a pipeline to `/efi/incudela/docs/busybox wc -c`, and a simple `/efi/incudela/docs/busybox echo`. The external image is a sealed copy of busybox under the existing docs grant (`/efi/incudela/bin` stays denied).
- `lxproc`: newfstatat (AT_FDCWD, relative to a held dir, AT_EMPTY_PATH, AT_SYMLINK_NOFOLLOW), readlink and readlinkat of `/proc/self` (the decimal pid) and `/proc/self/exe` (the image path), lstat of those links, stat of `/proc/self` as a directory, getdents of `/proc` (`self` is DT_LNK), and a write open of `/proc` -> EROFS. A bare path outside every grant stays EACCES. Launched with `run lxproc` in the main OS boot (manifest: docs and `/proc`). Following `/proc/self/exe` to the image is not in the test (the bin directory is not granted).
- `lxwrite`, via `tests/os/lxwrite.sh` (`run lxwrite` on a boot whose NVMe disk has an explicitly created Incudela FS partition): write opens of a granted ESP file stay EROFS; `wdir /data` allows create, write, read, append, lseek, fstat, unlink and O_EXCL on a user-visible file; after unlink and recreate of the same name, read/write/fstat/lseek of the old fd return ESTALE (close and fcntl still work); after O_TRUNC, a sparse write past the old start leaves zeros in the gap; a MAP_SHARED map of a `/data` file is coherent with read() and write() in the same process and munmap persists the stores (MAP_PRIVATE is a copy; MAP_SHARED+PROT_WRITE of an ESP file or a read-only `/data` fd stays EACCES); kernel and object-store names (`persist.dat`, `hello.txt`, `objects.*`), ".", "..", and names with a control byte stay EACCES and are hidden from getdents (`ffs_user_ok`). The ESP and every other GPT partition are byte-identical afterwards (`snap()` in `tests/os/lxwrite.sh` is plain shell, not python3, and hashes the image with the Incudela GPT range masked out). Ash `>` onto `/data` is not in the gate (the busybox manifest cannot grant `/data` on boots that have no Incudela partition). A kexec variant of the stale-handle check is not practical: kexec refuses to run while a sandboxed process is alive; the inode generation is still carried in the kexec file record cluster word and in the superblock. After `lxwrite` exits, the same boot still kexecs with that NVMe disk and the ESP virtio-blk attached; the log must contain `NVMe: I/O completions on MSI-X vector 0x53`, `kexec handoff OK`, `NVMe: MSI-X Enable on handoff: off`, and `virtio-blk: MSI-X Enable on handoff: off` (the Enable bits `nvme_init` and `vb_init` find before they clear them; `hw_quiesce` must have left both off). The same `hw_quiesce` also drops xHCI MSI-X Enable (vector 0x52) and AHCI MSI Enable (vector 0x54). `os/drivers` already types through a USB keyboard and, after `hello usb`, types `kexec next` the same way; the log must contain `xHCI: HID boot keyboard on MSI-X vector 0x52` and `xHCI: MSI-X Enable on handoff: off`. `os/efi-loader-gpt` already kexecs with a q35 SATA disk and requires `AHCI: command completions on MSI vector 0x54` and `AHCI: MSI Enable on handoff: off`.
- `lxipc tcp`, via `tests/os/lxtcp.sh` (`run lxipc tcp` on two boots, one with a legacy virtio-net and one with an e1000, each on a QEMU user network whose guestfwd sends 10.0.2.100:7777 to `tee -a` on the host): a child without the `/net` grant gets EACCES (and the kernel logs the sandbox denial), the unused on-link 10.0.2.99 gets EHOSTUNREACH, the closed host port 10.0.2.2:1 gets ECONNREFUSED from the RST, then a real handshake to 10.0.2.100:7777, getsockname 10.0.2.15 and an ephemeral port, getpeername 10.0.2.100:7777, EISCONN on a second connect, 12000 bytes echoed (more than the 4096-byte windows), shutdown(SHUT_WR) with the peer FIN read as EOF, EPIPE after SHUT_WR, and a second connection closed with close() alone (21 checks). The host copy must be exactly the 12030 bytes sent; each boot then ends its shell session with no leaked frames or heap and kexecs.

### Not yet in the gate

- AF_UNIX pathname bind and connect are done (an in-sandbox namespace only; no host FS exposure; default deny across sandboxes; SO_REUSEADDR does not override EADDRINUSE). AF_INET SOCK_DGRAM and SOCK_STREAM loopback are done (INADDR_ANY and INADDR_LOOPBACK only; loopback stream connect is in-kernel). AF_INET SOCK_STREAM connect to any other IPv4 address is a real TCP active open over virtio-net or e1000 (kernel `tcp.cudi`, QEMU user networking; needs the `/net` manifest grant; no UDP over the NIC, no TIME_WAIT). A SOCK_STREAM bind to 10.0.2.15 (the NIC address; the same grant, else EACCES; the port is global across sandboxes, else EADDRINUSE) and listen make a NIC listener: an incoming SYN gets a SYN-ACK, the peer's ACK queues the connection, and accept returns it with the peer's address (passive open). A SYN with no NIC listener on its port, or when the listener's queue plus its handshakes in progress reach the backlog, is refused with a RST (as Linux with tcp_abort_on_overflow). A listener on INADDR_ANY stays loopback only in this slice. `run lxipc tcpin` (tests/os/lxtcp.sh) checks it with the Cuditor host peer tests/os/tcpinpeer.cud connecting in through a QEMU hostfwd. The same is done for AF_INET6 on [fec0::15]: the `/net` grant (EACCES without it), one NIC port space shared with 10.0.2.15 (EADDRINUSE across families and sandboxes), the SYN-ACK, backlog and RST rules above, and accept / getpeername returning a 28-byte sockaddr_in6. in6addr_any (::) is not made NIC-wide: with no AF_INET6 loopback it would be the only AF_INET6 wildcard, so a bind to :: or ::1 stays EOPNOTSUPP (a documented limit, like the loopback-only INADDR_ANY). `run lxipc tcpin6` (37 checks) checks it with the Cuditor host peer tests/os/tcpin6peer.cud (fec0::98), which is the whole network of a QEMU stream netdev because QEMU 10's hostfwd is IPv4 only: after the guest's listeners exist its connect to [fec0::98]:7000 is refused (the ready signal), the peer resolves fec0::15 by NDP and connects in with 12000 bytes, a SYN with no listener and a second SYN to a full backlog 1 get a RST. AF_INET6 is SOCK_STREAM only: connect to any address other than :: and ::1 (ECONNREFUSED: no AF_INET6 listener can exist) is the same TCP active open over IPv6 (guest fec0::15 on QEMU slirp's fec0::/64, static, no SLAAC or DAD; on-link neighbors found by NDP Neighbor Solicitation, no Neighbor Advertisement is EHOSTUNREACH; anything off fec0::/64 goes via the router fec0::2; IPv4-mapped, link-local and multicast addresses are ENETUNREACH; MSS min(peer, 1440); no extension headers); getsockname and getpeername write a 28-byte sockaddr_in6; AF_INET6 bind and listen work on [fec0::15] only (below; :: and ::1 are EOPNOTSUPP, another address EADDRNOTAVAIL) and AF_INET6 SOCK_DGRAM is ESOCKTNOSUPPORT in this slice. NIC-side ephemeral TCP ports are allocated globally across sandboxes (the guest has one IPv4 and one IPv6 address; `tcp_find` / `tcp6_find` match only the 4-tuple) and are chosen at random in 49152..61439 (RFC 6056); loopback names stay per sandbox; `os/lxtcp` has two sandboxes connect to the same IPv4 host peer (b starts only after a's established line is already on the console, with a still connected) and requires distinct local ports. shutdown (48) is done on a connected stream or a datagram with a default destination. setsockopt (54) and getsockopt (55) are done for SOL_SOCKET options (SO_REUSEADDR is settable; on AF_INET SOCK_DGRAM it allows two binds to the same loopback port when both sockets have the flag). AF_UNIX SOCK_STREAM socketpair, plus bind, listen, accept, accept4 and connect on abstract names, and AF_UNIX SOCK_DGRAM (socketpair, bind on abstract names, sendto, recvfrom, and connect as a default destination), plus getsockname and getpeername, are done, including SOCK_NONBLOCK and ppoll on a socket, and send/sendto MSG_DONTWAIT and MSG_NOSIGNAL. sendmsg (46) and recvmsg (47) gather or scatter a msghdr iovec; AF_UNIX SCM_RIGHTS is done (recvmsg installs the fds; MSG_CTRUNC and close of leftover or unread rights; passing stays in the same sandbox, default deny). AF_UNIX SOCK_SEQPACKET is done (connection-oriented like a stream, message boundaries like a datagram; AF_INET SOCK_SEQPACKET stays ESOCKTNOSUPPORT). pipe2 O_NONBLOCK is still EINVAL. At most 8 Sock objects exist system-wide (pairs, listeners and datagram sockets share the 8-slot table); a process may own at most 6. Abstract names and UDP loopback ports are scoped to the sandbox instance (default deny across sandboxes; a cross-sandbox manifest grant is not in this slice).
