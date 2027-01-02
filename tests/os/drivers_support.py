#!/usr/bin/env python3
# tests/os/drivers_support.py: timing, continuous diagnostics, and log retention for tests/os/drivers.sh.
# Host freezes use the same rule as tests/os/frozen.sh: a polling gap of at least 5 s excludes all but 1 s.
# No command is retried automatically.
import ctypes
import datetime
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

LOGS = {
    "serial.log": "drivers.log",
    "kbd.out": "drivers-kbd.out",
    "udp.out": "drivers-udp.out",
    "qemu.out": "drivers-qemu.out",
    "timeline.out": "drivers-timeline.out",
    "kbd-events.out": "drivers-kbd-events.out",
    "udp-events.out": "drivers-udp-events.out",
    "main.out": "drivers-main.out",
    "supervisor.out": "drivers-supervisor.out",
    "run.out": "drivers-run.out",
    "before.sha": "drivers-before.out",
}


def stamp():
    wall = datetime.datetime.now().astimezone().isoformat(timespec="milliseconds")
    return "%s mono=%.3f" % (wall, time.monotonic())


def event(directory, name, message):
    data = ("%s %s\n" % (stamp(), message)).encode("utf-8", "replace")
    fd = os.open(str(Path(directory) / name), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        os.write(fd, data)
    finally:
        os.close(fd)


class Clock:
    def __init__(self, name, directory=None, events="timeline.out", wall=None, mono=None):
        self.name = name
        self.directory = directory
        self.events = events
        self.wall = wall or time.time
        self.mono = mono or time.monotonic
        self.prev_wall = self.wall()
        self.prev_mono = self.mono()
        self.active = 0.0
        self.frozen = 0.0

    def tick(self):
        wall, mono = self.wall(), self.mono()
        gap = wall - self.prev_wall
        monotonic_gap = max(0.0, mono - self.prev_mono)
        self.prev_wall, self.prev_mono = wall, mono
        if gap < 0:
            # A backward wall-clock adjustment must not extend a wait.
            gap = monotonic_gap
        if gap >= 5.0:
            frozen = gap - 1.0
            self.frozen += frozen
            self.active += 1.0
            if self.directory is not None:
                event(self.directory, self.events,
                      "%s: box frozen %.3fs, not counted (polling gap %.3fs)" % (self.name, frozen, gap))
        else:
            self.active += gap
        return self.active


def read_log(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return b""


def wait_for(path, predicate, label, directory, events, interval=0.1, limit=110,
             clock=None, sleep=None, required=False):
    # required preserves the original shell-prompt wait: a read error is an error.
    def present():
        if required:
            with open(path, "rb") as f:
                data = f.read()
        else:
            data = read_log(path)
        return predicate(data)

    sleep = sleep or time.sleep
    clock = clock or Clock(label, directory, events)
    event(directory, events, "waiting for %s (%g s)" % (label, limit))
    while True:
        if clock.tick() < limit:
            if present():
                event(directory, events, "found %s after %.3fs counted, %.3fs frozen" %
                      (label, clock.active, clock.frozen))
                return True
            if clock.tick() < limit:
                sleep(interval)
                continue
        # The marker may have arrived since the preceding read. Check once more,
        # unless this interval itself included a freeze that extends the deadline.
        if clock.tick() < limit:
            continue
        if present():
            event(directory, events, "found %s on final check after %.3fs counted, %.3fs frozen" %
                  (label, clock.active, clock.frozen))
            return True
        if clock.tick() < limit:
            continue
        event(directory, events, "timed out waiting for %s; final check did not find it (%.3fs counted, %.3fs frozen)" %
              (label, clock.active, clock.frozen))
        return False

def marker(data):
    return lambda log: data in log


def after_hello(data):
    parts = data.split(b"hello: args = 'usb'", 1)
    return len(parts) == 2 and b"sh$ " in parts[1]


class TimestampStream:
    # Tracebacks and other diagnostic writes are timestamped and flushed immediately.
    def __init__(self, directory, name, stream=None):
        self.directory = directory
        self.name = name
        self.stream = stream
        self.pending = ""

    def emit(self, line):
        event(self.directory, self.name, "stderr: " + line)
        if self.stream is not None:
            self.stream.write(stamp() + " stderr: " + line + chr(10))
            self.stream.flush()

    def write(self, text):
        self.pending += text
        while "\n" in self.pending:
            line, self.pending = self.pending.split("\n", 1)
            self.emit(line)
        return len(text)

    def flush(self):
        if self.pending:
            line, self.pending = self.pending, ""
            self.emit(line)

    def isatty(self):
        return False


class Helper:
    def __init__(self, log, kind):
        self.directory = str(Path(log).parent)
        self.events = kind + "-events.out"
        sys.stdout.reconfigure(line_buffering=True, write_through=True)
        sys.stderr = TimestampStream(self.directory, self.events, sys.stderr)

    def log(self, message):
        event(self.directory, self.events, message)

    def say(self, message):
        print(message, flush=True)
        self.log(message)

    def wait(self, path, predicate, label, interval, required=False):
        return wait_for(path, predicate, label, self.directory, self.events,
                        interval=interval, required=required)


def udp_snapshot(directory, ports, label):
    wanted = set(int(p) for p in ports if str(p).isdigit())
    entries = []
    for table in ("/proc/net/udp", "/proc/net/udp6"):
        try:
            lines = Path(table).read_text().splitlines()[1:]
        except OSError:
            continue
        for line in lines:
            fields = line.split()
            try:
                port = int(fields[1].rsplit(":", 1)[1], 16)
                if port in wanted:
                    entries.append((port, fields[1], fields[9]))
            except (IndexError, ValueError):
                continue
    inodes = {e[2] for e in entries}
    owners = {i: [] for i in inodes}
    if inodes:
        for proc in Path("/proc").iterdir():
            if not proc.name.isdigit():
                continue
            try:
                fds = list((proc / "fd").iterdir())
            except OSError:
                continue
            for fd in fds:
                try:
                    target = os.readlink(fd)
                    if target.startswith("socket:[") and target[8:-1] in inodes:
                        name = (proc / "comm").read_text().strip()
                        owners[target[8:-1]].append("%s(%s)" % (proc.name, name))
                except OSError:
                    pass
    event(directory, "main.out", "%s UDP ports: e1000=%s virtio-net=%s" %
          (label, ports[0] if ports else "?", ports[1] if len(ports) > 1 else "?"))
    for port, local, inode in entries:
        event(directory, "main.out", "UDP %d local=%s inode=%s owners=%s" %
              (port, local, inode, ",".join(sorted(set(owners[inode]))) or "unknown"))
    present = {e[0] for e in entries}
    for port in sorted(wanted - present):
        event(directory, "main.out", "UDP %d has no readable bound socket" % port)


class Tail:
    def __init__(self, directory, name, label):
        self.directory = Path(directory)
        self.path = self.directory / name
        self.label = label
        self.offset = 0
        self.pending = b""

    def poll(self, final=False):
        try:
            with open(self.path, "rb") as f:
                f.seek(self.offset)
                data = f.read()
        except OSError:
            data = b""
        self.offset += len(data)
        self.pending += data
        while b"\n" in self.pending:
            line, self.pending = self.pending.split(b"\n", 1)
            event(self.directory, "timeline.out",
                  "%s: %s" % (self.label, line.rstrip(b"\r").decode("utf-8", "replace")))
        if final and self.pending:
            event(self.directory, "timeline.out",
                  "%s [partial]: %s" % (self.label, self.pending.decode("utf-8", "replace")))
            self.pending = b""


def parent_death(sig):
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl(1, int(sig), 0, 0, 0)
    except Exception:
        pass


def supervise(directory, limit, command, clock=None, interval=0.1):
    received = []

    def on_signal(sig, frame):
        received.append(sig)

    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, on_signal)

    clock = clock or Clock("qemu", directory, "timeline.out")
    tails = [Tail(directory, "serial.log", "serial"),
             Tail(directory, "qemu.out", "qemu")]
    parent = os.getppid()

    def child_setup():
        parent_death(signal.SIGTERM)
        for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(sig, signal.SIG_DFL)
        if os.getppid() != supervisor:
            os.kill(os.getpid(), signal.SIGTERM)

    supervisor = os.getpid()
    with open(Path(directory) / "qemu.out", "ab", buffering=0) as output:
        try:
            child = subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT,
                                     preexec_fn=child_setup)
        except OSError as e:
            event(directory, "timeline.out", "could not start QEMU: %s" % e)
            output.write(("could not start QEMU: %s\n" % e).encode())
            code = 127 if isinstance(e, FileNotFoundError) else 126
            for t in tails:
                t.poll(final=True)
            return code

        event(directory, "timeline.out", "QEMU started pid=%d limit=%gs" % (child.pid, limit))
        timed_out = False
        stopping = False
        stop_at = None
        killed = False
        ports = []
        for arg in command:
            if arg.startswith("user,") and "hostfwd=udp:127.0.0.1:" in arg:
                ports.append(arg.split("hostfwd=udp:127.0.0.1:", 1)[1].split("-", 1)[0])
        snapshot_done = False
        while True:
            for t in tails:
                t.poll()
            code = child.poll()
            if code is not None:
                break
            active = clock.tick()
            if ports and not snapshot_done and active >= 2:
                udp_snapshot(directory, ports, "during QEMU run")
                snapshot_done = True
                active = clock.tick()
            if os.getppid() != parent and not received:
                received.append(signal.SIGTERM)
                event(directory, "timeline.out", "driver test parent exited")
            if not stopping:
                if received:
                    stopping = True
                    event(directory, "timeline.out", "stopping QEMU after signal %d" % received[0])
                elif active >= limit:
                    stopping = True
                    timed_out = True
                    if ports:
                        udp_snapshot(directory, ports, "QEMU limit")
                    event(directory, "timeline.out",
                          "QEMU reached %gs counted limit; stopping (%.3fs frozen)" % (limit, clock.frozen))
                if stopping:
                    child.terminate()
                    stop_at = time.monotonic()
            elif not killed and time.monotonic() - stop_at >= 5:
                event(directory, "timeline.out", "QEMU did not exit after SIGTERM; sending SIGKILL")
                child.kill()
                killed = True
            time.sleep(interval)

        for t in tails:
            t.poll(final=True)
        event(directory, "timeline.out", "QEMU exited status=%d timed_out=%s counted=%.3fs frozen=%.3fs" %
              (code, timed_out, clock.active, clock.frozen))
        if timed_out:
            return 124
        return code if code >= 0 else 128 - code


def command_output(args):
    try:
        return subprocess.check_output(args, text=True, stderr=subprocess.DEVNULL, timeout=5).strip()
    except Exception:
        return "unknown"


def initialize(directory):
    d = Path(directory)
    for name in LOGS:
        if name != "before.sha":
            (d / name).touch()
    event(d, "run.out", "start commit=%s CUDC_FLAGS=%s FORGEC_FLAGS=%s pid=%s" %
          (command_output(["git", "--no-optional-locks", "rev-parse", "HEAD"]),
           os.environ.get("CUDC_FLAGS", ""), os.environ.get("FORGEC_FLAGS", ""), os.getppid()))


def sync_files(directory):
    for p in Path(directory).iterdir():
        if p.is_file() and not p.is_symlink():
            with open(p, "rb") as f:
                os.fsync(f.fileno())


def finish(directory, success, rc, statuses):
    d = Path(directory)
    event(d, "run.out", "end result=%s shell_status=%s %s" %
          ("PASS" if success else "FAIL or early exit", rc, statuses))
    out = Path("build/os")
    sync_files(d)

    # Keep a stable latest copy; unique failure directories are never overwritten.
    for name, latest in LOGS.items():
        target = out / latest
        source = d / name
        if source.is_file():
            shutil.copy2(source, target)
        else:
            # Do not leave output from an earlier run looking like output from this run.
            target.write_bytes(b"")

    udp = read_log(d / "udp.out")
    (out / "drivers-udp.txt").write_bytes(
        b"".join(line for line in udp.splitlines(keepends=True) if line.startswith(b"host:")))

    if success:
        shutil.rmtree(d)
        return

    failed = out / d.name.replace("drivers-run-", "drivers-fail-", 1)
    d.rename(failed)
    d = failed
    external = Path(os.getcwd() + "-notes") / "drivers-failures" / d.name
    try:
        external.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(d, external)
        sync_files(external)
        print("[drivers: failed run logs kept in %s and %s]" % (d, external), file=sys.stderr, flush=True)
    except OSError as e:
        # The build/os copy remains; do not hide the external copy failure.
        print("[drivers: failed run logs kept in %s; external copy failed: %s]" % (d, e),
              file=sys.stderr, flush=True)
        raise


def main():
    cmd = sys.argv[1]
    if cmd == "init":
        initialize(sys.argv[2])
        return 0
    if cmd == "event":
        event(sys.argv[2], "main.out", " ".join(sys.argv[3:]))
        return 0
    if cmd == "udp":
        udp_snapshot(sys.argv[2], sys.argv[4:], sys.argv[3])
        return 0
    if cmd == "run":
        directory, limit = sys.argv[2], float(sys.argv[3])
        assert sys.argv[4] == "--"
        return supervise(directory, limit, sys.argv[5:])
    if cmd == "finish":
        finish(sys.argv[2], sys.argv[3] == "1", sys.argv[4], " ".join(sys.argv[5:]))
        return 0
    raise SystemExit("unknown command: " + cmd)


if __name__ == "__main__":
    sys.exit(main())
