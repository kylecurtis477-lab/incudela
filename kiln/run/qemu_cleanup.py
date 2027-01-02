#!/usr/bin/env python3
import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "..", ".."))
# Stage 42: test processes stop only the exact processes they started themselves.
import atexit, datetime, signal, subprocess

LOG = (_KILN_HOME + '/s42-qemu-pids.log')
_owned = []
_installed = False

def _log(action, proc, name):
    with open(LOG, "a") as f:
        f.write("%s %d %s %s\n" % (action, proc.pid, name, datetime.datetime.now().isoformat()))

class Owned:
    def __init__(self, proc, name, driver=False):
        self.proc = proc
        self.name = name
        self.driver = driver
        self.done = False

    def stop(self, graceful=False):
        if self.done:
            return
        old = {}
        try:
            for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
                old[sig] = signal.signal(sig, signal.SIG_IGN)
        except ValueError:
            pass  # not the main thread
        try:
            p = self.proc
            if self.driver:
                if p.poll() is None:
                    p.terminate()
                    try:
                        p.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        p.kill()
                        p.wait()
            else:
                if p.poll() is None:
                    _log("stop", p, self.name)
                    if graceful:
                        try:
                            p.wait(timeout=0.8)
                        except subprocess.TimeoutExpired:
                            p.kill()
                    else:
                        p.kill()
                p.wait()
                _log("exited", p, self.name)
            self.done = True
        finally:
            for sig, handler in old.items():
                signal.signal(sig, handler)

def cleanup():
    for o in reversed(list(_owned)):
        o.stop()

def _on_signal(signum, frame):
    raise SystemExit(128 + signum)

def _install():
    global _installed
    if not _installed:
        _installed = True
        atexit.register(cleanup)
        for sig in (signal.SIGTERM, signal.SIGHUP):
            try:
                signal.signal(sig, _on_signal)
            except ValueError:
                pass

def start_qemu(args, name, **kw):
    _install()
    # Avoid a lost child if a termination signal arrives between spawn and registration.
    previous = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM, signal.SIGHUP})
    try:
        def _unblock():
            signal.pthread_sigmask(signal.SIG_SETMASK, previous)
        p = subprocess.Popen(args, preexec_fn=_unblock, **kw)
        o = Owned(p, name)
        _owned.append(o)
        _log("start", p, name)
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, previous)
    return o

def run_driver(args, name=None, timeout=None, check=False, capture_output=False, **kw):
    _install()
    if capture_output:
        kw["stdout"] = subprocess.PIPE
        kw["stderr"] = subprocess.PIPE
    if name is None:
        name = args[2] if len(args) > 2 else "drive"
    previous = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM, signal.SIGHUP})
    try:
        def _unblock():
            signal.pthread_sigmask(signal.SIG_SETMASK, previous)
        p = subprocess.Popen(args, preexec_fn=_unblock, **kw)
        o = Owned(p, "driver-" + str(name), driver=True)
        _owned.append(o)
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, previous)
    try:
        out, err = p.communicate(timeout=timeout)
        result = subprocess.CompletedProcess(args, p.returncode, out, err)
        if check and p.returncode:
            raise subprocess.CalledProcessError(p.returncode, args, output=out, stderr=err)
        return result
    except subprocess.TimeoutExpired:
        o.stop()
        raise
    finally:
        try:
            o.stop()
        finally:
            for stream in (p.stdout, p.stderr):
                if stream is not None:
                    stream.close()
