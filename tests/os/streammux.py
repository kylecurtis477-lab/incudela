#!/usr/bin/env python3
# tests/os/streammux.py: sequential host-peer multiplexer for QEMU -netdev stream in tests/os/lxtcp.sh
# (speed-0255). Holds one QEMU -netdev stream TCP connection across multiple host peer binaries
# (tcpin6peer, bcastpeer, mcastpeer, fragpeer, icmppeer, unreachpeer, abandonpeer), running each peer
# in turn and relaying complete 4-byte-big-endian-length-prefixed Ethernet frames between QEMU and the
# active peer. Writes "peer N ready (NAME)" to READYFILE once peer N is connected, so the boot harness
# (FORGE_BOOT_PEER_READY) starts each guest scenario only after the previous peer has exited and the
# next peer is listening on the stream.
#
# usage:
#   streammux.py PORTFILE READYFILE LOGFILE -- NAME PORTFILE OUTFILE CMD [ARGS...] [-- ...]
#   streammux.py --self-test   frame-boundary and peer-handoff checks (no QEMU)

import os
import select
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time


def set_nodelay(sock):
    try:
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    except OSError:
        pass


def write_port_atomic(path, port):
    tmp = f"{path}.tmp.{os.getpid()}"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(f"{port}\n")
        f.flush()
    os.replace(tmp, path)


def log_line(logf, msg):
    logf.write(msg + "\n")
    logf.flush()


def parse_specs(argv):
    specs = []
    cur = []
    for tok in argv:
        if tok == "--":
            if cur:
                specs.append(cur)
                cur = []
        else:
            cur.append(tok)
    if cur:
        specs.append(cur)
    parsed = []
    for s in specs:
        if len(s) < 4:
            raise ValueError(f"peer spec needs NAME PORTFILE OUTFILE CMD...: {s!r}")
        parsed.append((s[0], s[1], s[2], s[3:]))
    return parsed


def drain_complete_frames(sock, buf):
    """Read any immediately available bytes from sock and drop complete frames already queued."""
    while True:
        r, _, _ = select.select([sock], [], [], 0.0)
        if not r:
            break
        try:
            chunk = sock.recv(65536)
        except OSError:
            return False
        if not chunk:
            return False
        buf.extend(chunk)
        while len(buf) >= 4:
            flen = struct.unpack("!I", buf[:4])[0]
            if flen > 65536:
                return False
            if len(buf) < 4 + flen:
                break
            del buf[:4 + flen]
    return True


def pop_frames(buf):
    """Extract all complete [uint32_be len][payload] frames from bytearray buf."""
    frames = []
    while len(buf) >= 4:
        flen = struct.unpack("!I", buf[:4])[0]
        if flen > 65536:
            raise ValueError(f"invalid stream frame length {flen}")
        if len(buf) < 4 + flen:
            break
        frames.append(bytes(buf[:4 + flen]))
        del buf[:4 + flen]
    return frames


def wait_peer_port(portfile, proc, timeout=15.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if os.path.exists(portfile):
            try:
                txt = open(portfile, "r", encoding="utf-8").read().strip()
                if txt:
                    return int(txt)
            except (OSError, ValueError):
                pass
        if proc.poll() is not None:
            return None
        time.sleep(0.02)
    return None


def connect_peer(port, timeout=5.0):
    deadline = time.monotonic() + timeout
    last_err = None
    while time.monotonic() < deadline:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.connect(("127.0.0.1", port))
            set_nodelay(s)
            return s
        except OSError as ex:
            s.close()
            last_err = ex
            time.sleep(0.02)
    raise OSError(f"connect to peer port {port} failed: {last_err}")


def relay_one(qsock, qbuf, psock, logf, name):
    """Relay complete frames between qsock (QEMU) and psock (active peer).
    Returns True if QEMU is still open (peer ended), False if QEMU closed (EOF/error)."""
    pbuf = bytearray()
    while True:
        r, _, _ = select.select([qsock, psock], [], [], 0.25)
        if qsock in r:
            try:
                chunk = qsock.recv(65536)
            except OSError as ex:
                log_line(logf, f"streammux: QEMU recv error during {name}: {ex}")
                return False
            if not chunk:
                log_line(logf, f"streammux: QEMU EOF during {name}")
                return False
            qbuf.extend(chunk)
            try:
                frames = pop_frames(qbuf)
            except ValueError as ex:
                log_line(logf, f"streammux: QEMU framing error during {name}: {ex}")
                return False
            for fr in frames:
                try:
                    psock.sendall(fr)
                except OSError:
                    return True
        if psock in r:
            try:
                chunk = psock.recv(65536)
            except OSError:
                return True
            if not chunk:
                return True
            pbuf.extend(chunk)
            try:
                frames = pop_frames(pbuf)
            except ValueError as ex:
                log_line(logf, f"streammux: peer {name} framing error: {ex}")
                return True
            for fr in frames:
                try:
                    qsock.sendall(fr)
                except OSError as ex:
                    log_line(logf, f"streammux: QEMU send error during {name}: {ex}")
                    return False


def run_mux(portfile, readyfile, logfile, specs):
    with open(logfile, "w", encoding="utf-8") as logf:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        port = srv.getsockname()[1]
        write_port_atomic(portfile, port)
        log_line(logf, f"streammux: listening on 127.0.0.1:{port} for {len(specs)} peers")

        srv.settimeout(180.0)
        try:
            qsock, _ = srv.accept()
        except OSError as ex:
            log_line(logf, f"streammux: FAIL QEMU never connected: {ex}")
            srv.close()
            return 1
        set_nodelay(qsock)
        log_line(logf, "streammux: QEMU stream netdev connected")

        qbuf = bytearray()
        qemu_alive = True
        for idx, (name, pportfile, poutfile, cmd) in enumerate(specs, 1):
            if not qemu_alive:
                log_line(logf, f"streammux: skipping peer {idx} ({name}): QEMU stream closed")
                break
            try:
                os.remove(pportfile)
            except FileNotFoundError:
                pass
            with open(poutfile, "w", encoding="utf-8") as outf:
                proc = subprocess.Popen(cmd, stdout=outf, stderr=subprocess.STDOUT)
            pport = wait_peer_port(pportfile, proc)
            if pport is None:
                rc = proc.poll()
                if rc is None:
                    proc.kill()
                    rc = proc.wait()
                log_line(logf, f"streammux: FAIL peer {idx} ({name}) did not publish port (rc={rc})")
                with open(readyfile, "a", encoding="utf-8") as rf:
                    rf.write(f"peer {idx} ready ({name})\n")
                    rf.flush()
                continue
            try:
                psock = connect_peer(pport)
            except OSError as ex:
                proc.kill()
                proc.wait()
                log_line(logf, f"streammux: FAIL peer {idx} ({name}) connect: {ex}")
                with open(readyfile, "a", encoding="utf-8") as rf:
                    rf.write(f"peer {idx} ready ({name})\n")
                    rf.flush()
                continue

            if idx > 1:
                if not drain_complete_frames(qsock, qbuf):
                    psock.close()
                    proc.kill()
                    proc.wait()
                    log_line(logf, f"streammux: QEMU EOF before peer {idx} ({name})")
                    qemu_alive = False
                    break

            with open(readyfile, "a", encoding="utf-8") as rf:
                rf.write(f"peer {idx} ready ({name})\n")
                rf.flush()
            log_line(logf, f"streammux: peer {idx} ({name}) connected on port {pport}")

            qemu_alive = relay_one(qsock, qbuf, psock, logf, name)
            psock.close()
            try:
                rc = proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                rc = proc.wait()
            log_line(logf, f"streammux: peer {idx} ({name}) exited rc={rc}")

        qsock.close()
        srv.close()
        log_line(logf, "streammux: done")
        return 0


def self_test():
    """Verify frame-boundary preservation and sequential peer handoff without QEMU."""
    with tempfile.TemporaryDirectory(prefix="forge-mux-st-") as td:
        mock_peer = os.path.join(td, "mock_peer.py")
        with open(mock_peer, "w", encoding="utf-8") as f:
            f.write(
                "import os, socket, struct, sys\n"
                "pf, tag = sys.argv[1], sys.argv[2].encode()\n"
                "s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)\n"
                "s.bind(('127.0.0.1', 0)); s.listen(1)\n"
                "open(pf, 'w').write(str(s.getsockname()[1]) + '\\n')\n"
                "c, _ = s.accept()\n"
                "hdr = b''\n"
                "while len(hdr) < 4: hdr += c.recv(4 - len(hdr))\n"
                "n = struct.unpack('!I', hdr)[0]\n"
                "body = b''\n"
                "while len(body) < n: body += c.recv(n - len(body))\n"
                "rep = tag + b':' + body\n"
                "c.sendall(struct.pack('!I', len(rep)) + rep)\n"
                "c.close(); s.close()\n"
            )
        pfile = os.path.join(td, "mux.port")
        rfile = os.path.join(td, "mux.ready")
        lfile = os.path.join(td, "mux.log")
        specs = [
            ("p1", os.path.join(td, "p1.port"), os.path.join(td, "p1.out"), [sys.executable, mock_peer, os.path.join(td, "p1.port"), "P1"]),
            ("p2", os.path.join(td, "p2.port"), os.path.join(td, "p2.out"), [sys.executable, mock_peer, os.path.join(td, "p2.port"), "P2"]),
        ]
        res = []
        t = threading.Thread(target=lambda: res.append(run_mux(pfile, rfile, lfile, specs)))
        t.start()
        for _ in range(100):
            if os.path.exists(pfile) and os.path.getsize(pfile) > 0:
                break
            time.sleep(0.02)
        mport = int(open(pfile).read().strip())
        q = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        q.connect(("127.0.0.1", mport))
        q.settimeout(5.0)

        def wait_ready(tok):
            for _ in range(150):
                if os.path.exists(rfile) and tok in open(rfile).read():
                    return True
                time.sleep(0.02)
            return False

        def recv_frame(sock):
            hdr = b""
            while len(hdr) < 4:
                hdr += sock.recv(4 - len(hdr))
            n = struct.unpack("!I", hdr)[0]
            body = b""
            while len(body) < n:
                body += sock.recv(n - len(body))
            return body

        assert wait_ready("peer 1 ready (p1)"), "peer 1 ready missing"
        # Send frame 1 split across two writes to verify frame-boundary reassembly
        f1 = struct.pack("!I", 5) + b"hello"
        q.sendall(f1[:2])
        time.sleep(0.02)
        q.sendall(f1[2:])
        assert recv_frame(q) == b"P1:hello", "bad peer 1 reply"

        assert wait_ready("peer 2 ready (p2)"), "peer 2 ready missing"
        f2 = struct.pack("!I", 5) + b"world"
        q.sendall(f2[:6])
        time.sleep(0.02)
        q.sendall(f2[6:])
        assert recv_frame(q) == b"P2:world", "bad peer 2 reply"

        q.close()
        t.join(timeout=5.0)
        assert res == [0], f"mux rc={res}"
        print("PASS streammux self-test")
        return 0


def main():
    if len(sys.argv) == 2 and sys.argv[1] == "--self-test":
        sys.exit(self_test())
    if len(sys.argv) < 6 or sys.argv[4] != "--":
        sys.stderr.write("usage: streammux.py PORTFILE READYFILE LOGFILE -- NAME PORTFILE OUTFILE CMD [ARGS...] [-- ...]\n")
        sys.exit(2)
    specs = parse_specs(sys.argv[5:])
    sys.exit(run_mux(sys.argv[1], sys.argv[2], sys.argv[3], specs))


if __name__ == "__main__":
    main()
