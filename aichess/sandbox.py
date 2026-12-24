"""Run commands in a locked folder: no internet, no writes outside, no reading of personal files.

Mac uses sandbox-exec, Linux (and Windows through WSL) uses bubblewrap. If neither works, nothing runs."""
import ctypes
import functools
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

from .config import DATA, ROOT

KEEP = 200_000  # characters of output kept


class NoSandbox(Exception):
    pass


@functools.lru_cache(maxsize=None)
def python():
    """The real Python. On a Mac /usr/bin/python3 only looks it up, which is slow or stuck inside the locked folder."""
    if sys.platform == "darwin":
        try:
            p = subprocess.run(["/usr/bin/python3", "-c", "import sys; print(sys.executable)"], capture_output=True, text=True, timeout=60)
            if p.returncode == 0 and os.path.isfile(p.stdout.strip()):
                return p.stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            pass
    return "/usr/bin/python3"


def _q(path):
    return '"' + os.path.realpath(path).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _way(*paths):
    """Every folder above these paths."""
    out = set()
    for p in paths:
        p = os.path.realpath(p)
        while p != "/":
            p = os.path.dirname(p)
            out.add(p)
    return sorted(out)


def _mac(argv, folder, reach, scratch):
    private = " ".join("(subpath %s)" % _q(p) for p in ("/Users", "/Volumes", "/private/tmp", "/private/var/folders", ROOT, DATA))
    profile = (
        "(version 1)(allow default)(deny network*)"
        # Without these two, `open` or `osascript` could start a program outside the locked folder.
        "(deny mach-lookup)(deny appleevent-send)"
        # Other programs stay invisible: their settings can hold keys. No signals to them either.
        "(deny process-info*)(allow process-info* (target self))(deny signal)(allow signal (target same-sandbox))"
        "(deny sysctl-read)(allow sysctl-read (sysctl-name-prefix \"hw.\") (sysctl-name-prefix \"kern.os\") (sysctl-name-prefix \"machdep.cpu.\")"
        " (sysctl-name \"kern.version\" \"kern.hv_support\" \"kern.argmax\" \"kern.hostname\" \"kern.maxfilesperproc\" \"kern.secure_kernel\" \"kern.bootargs\" \"kern.sysv.semmns\" \"vm.loadavg\"))"
        # setsid and setpgid: nothing may leave the group that is ended after the command
        "(deny syscall-unix (syscall-number 147 82))"
        "(deny process-exec (literal \"/usr/bin/osascript\") (literal \"/usr/bin/open\") (literal \"/bin/launchctl\"))"
        "(deny file-write*)(deny file-read* %s)"
        "%s"  # only the way to its own folders is visible, so it cannot even find out which files you have
        "%s(allow file-read* file-read-data file-write* (subpath %s) (subpath %s))"
        "(allow file-write* (literal \"/dev/null\") (literal \"/dev/stdout\") (literal \"/dev/stderr\") (regex #\"^/dev/fd/\"))"
        # your other Terminal windows: what you type there is private
        "(deny file-read-data file-write* file-ioctl (regex #\"^/dev/(tty|pty|cu)\"))" % (private, "".join("(allow file-read-metadata (literal %s))" % _q(p) for p in _way(folder, scratch, *reach["read"], *reach["path"])), "".join("(allow file-read* file-read-data (subpath %s))" % _q(p) for p in reach["read"]), _q(folder), _q(scratch)))
    programs = os.path.join(scratch, "bin")  # only Python itself: its own folder also holds a compiler that does not work in here
    os.makedirs(programs, exist_ok=True)
    for name in ("python3", "python"):
        if not os.path.lexists(os.path.join(programs, name)):
            os.symlink(python(), os.path.join(programs, name))
    env = {"PATH": ":".join(reach["path"] + [programs, "/usr/bin", "/bin"]), "USER": "player", "LOGNAME": "player", "HOME": scratch, "TMPDIR": scratch, "LANG": "en_US.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
    return ["/usr/bin/sandbox-exec", "-p", profile] + argv, env


def _linux(argv, folder, reach, scratch):
    cmd = [shutil.which("bwrap") or "bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
           "--ro-bind", "/usr", "/usr", "--ro-bind-try", "/etc/alternatives", "/etc/alternatives",
           "--ro-bind-try", "/etc/ld.so.cache", "/etc/ld.so.cache"]
    for d in ("/bin", "/lib", "/lib64", "/sbin"):
        if os.path.islink(d):
            cmd += ["--symlink", os.readlink(d), d]
        elif os.path.isdir(d):
            cmd += ["--ro-bind", d, d]
    cmd += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--bind", folder, "/work", "--chdir", "/work"]
    for p in reach["read"]:
        cmd += ["--ro-bind", p, p]
    for k, v in (("PATH", ":".join(reach["path"] + ["/usr/bin", "/bin"])), ("USER", "player"), ("LOGNAME", "player"), ("HOME", "/tmp"), ("TMPDIR", "/tmp"), ("LANG", "C.UTF-8"), ("PYTHONDONTWRITEBYTECODE", "1")):
        cmd += ["--setenv", k, v]
    return cmd + argv, {"PATH": "/usr/bin:/bin"}


def _wrap():
    return {"darwin": _mac, "linux": _linux}.get(sys.platform)


NOTHING = {"read": [], "path": []}


def _run(argv, folder, timeout, reach=None):
    wrap = _wrap()
    if not wrap:
        raise NoSandbox("This system has no supported locked folder. On Windows, use WSL (see README.md).")
    folder = os.path.realpath(folder)
    # ulimit: no file larger than 100 MB, so a runaway program cannot fill the disk or the memory
    # temporary files go to a folder of their own, so that they never end up among your files
    scratch = tempfile.mkdtemp(prefix="aichess-")
    try:
        return _start(wrap, argv, folder, timeout, reach or NOTHING, scratch)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


MEMORY, DISK = 4_000_000, 2_000_000_000  # KB of memory, bytes of files


def _ps(*args):
    try:
        return subprocess.run(["ps"] + list(args), capture_output=True, timeout=10).stdout.decode("utf-8", "replace").splitlines()
    except (OSError, subprocess.TimeoutExpired):
        return []


def _too_much(pid, *folders):
    """Why a running command must stop now, or an empty text."""
    ours, memory = {pid}, 0
    rows = sorted(tuple(map(int, l.split())) for l in _ps("-A", "-o", "pid=", "-o", "ppid=", "-o", "pgid=", "-o", "rss=") if len(l.split()) == 4)
    more = True
    while more:
        new = {p for p, parent, group, _ in rows if parent in ours or group == pid} - ours
        ours, more = ours | new, bool(new)
    memory = sum(r[3] for r in rows if r[0] in ours)
    if memory > MEMORY:
        return "stopped: it used too much memory"
    if len(ours) > 400:
        return "stopped: it started too many programs"
    used = 0
    for top in folders:
        for d, _, files in os.walk(top):
            for n in files:
                try:
                    used += os.lstat(os.path.join(d, n)).st_blocks * 512
                except OSError:
                    pass
    return "stopped: it filled the disk" if used > DISK else ""


def _sweep(scratch):
    """On a Mac, end programs that slipped out of the group. The system knows them: only they are locked in and may write to this scratch
    folder. On Linux, bubblewrap ends them all."""
    if sys.platform != "darwin":
        return
    scratch = os.path.realpath(scratch)
    for _ in range(20):  # again, in case one of them started another meanwhile
        left = [int(l) for l in _ps("-xo", "pid=") if l.strip().isdigit() and _locked_in(int(l), scratch)]
        if not left:
            return
        for pid in left:
            try:
                os.kill(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        time.sleep(.02)


@functools.lru_cache(maxsize=None)
def _check():
    return ctypes.CDLL("/usr/lib/libsandbox.1.dylib").sandbox_check


def _locked_in(pid, scratch):
    """Is this program inside the locked folder that belongs to `scratch`?"""
    ask, number, text = _check(), ctypes.c_int, ctypes.c_char_p
    if ask(number(pid), None, number(0)) != 1:
        return False
    pad = [ctypes.c_long(0)] * (5 if platform.machine() == "arm64" else 0)  # there, open-ended arguments are passed on the stack
    may_write = lambda p: ask(number(pid), text(b"file-write-data"), number(1 | 0x40000000), *pad, text(os.fsencode(p))) == 0
    return may_write(scratch) and not may_write(os.path.dirname(scratch))


def _listen(fd, kept, most=100_000_000):
    """Keep the end of what a command prints. After far too much, stop listening, which ends the command."""
    total = 0
    with os.fdopen(fd, "rb", 0) as f:
        while total < most:
            part = f.read(65536)
            if not part:
                return
            total += len(part)
            kept[:] = (bytes(kept) + part)[-KEEP:]


def _start(wrap, argv, folder, timeout, reach, scratch):
    listen, speak = os.pipe()  # not a file: writing to /dev/stderr would empty it
    kept = bytearray()
    ear = threading.Thread(target=_listen, args=(listen, kept), daemon=True)
    ear.start()
    try:
        cmd, env = wrap(["/bin/bash", "-c", 'ulimit -f 204800; exec "$@"', "run"] + argv, folder, reach, scratch)
        p = subprocess.Popen(cmd, cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=speak, stderr=subprocess.STDOUT,
                             start_new_session=True)
        os.close(speak)
        speak = None
        code, why, end = None, "", time.monotonic() + timeout
        while code is None:
            try:
                code = p.wait(timeout=max(0.01, min(1, end - time.monotonic())))
            except subprocess.TimeoutExpired:
                why = "timed out" if time.monotonic() >= end else _too_much(p.pid, folder, scratch)
                code = 124 if why else None
        try:  # also ends anything left running in the background
            os.killpg(p.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        p.wait()
        _sweep(scratch)
        ear.join(5)
        text = bytes(kept).decode("utf-8", "replace")
    finally:
        if speak is not None:
            os.close(speak)
    why = why or ("stopped by the system, for example because the memory was full" if code < 0 else "")
    return code, text + ("\n[%s]" % why if why else "")


@functools.lru_cache(maxsize=None)
def problem():
    """None if commands can be locked in here, otherwise what is wrong, in plain words."""
    if not _wrap():
        return "This system is not supported directly. On Windows, install WSL and start the game inside it."
    if sys.platform == "linux" and not shutil.which("bwrap"):
        return "Bubblewrap is missing. Install it, for example: sudo apt install bubblewrap"
    try:
        with tempfile.TemporaryDirectory() as t:
            code, out = _run([python(), "-c", "import sys; assert sys.version_info >= (3, 9); print('fine')"], t, 20)
            if code and sys.platform == "linux" and re.search(r"uid map|namespace|Permission denied|Operation not permitted|RTM_NEWADDR", out):
                return "Your system does not let bubblewrap build the locked folder. Ubuntu 24.04 needs one more step: see Ubuntu 24.04 in the README. (" + out.strip()[-200:] + ")"
            if code or "fine" not in out:
                return "Python 3.9 or newer did not run in the locked folder: " + out.strip()[-300:]
            with tempfile.NamedTemporaryFile(dir=os.path.dirname(DATA), prefix=".aichess-probe-") as f:
                f.write(b"private")
                f.flush()
                if _run(["/bin/cat", f.name], t, 20)[0] == 0:
                    return "The locked folder does not protect your files on this system."
    except OSError as e:
        return "The locked folder could not start: %s" % e
    return None


def run(argv, folder, timeout=30, reach=None):
    """Return (exit_code, output). Exit code 124 means it timed out. `reach` = {"read": folders, "path": folders with programs}."""
    p = problem()
    if p:
        raise NoSandbox(p)
    return _run(argv, folder, timeout, reach)
