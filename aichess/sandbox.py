"""Run commands in a locked folder: no internet, no writes outside, no reading of personal files.

Mac uses sandbox-exec, Linux (and Windows through WSL) uses bubblewrap. If neither works, nothing runs."""
import functools
import os
import shutil
import signal
import subprocess
import sys
import tempfile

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


def _mac(argv, folder):
    private = " ".join("(subpath %s)" % _q(p) for p in ("/Users", "/Volumes", "/private/tmp", "/private/var/folders", ROOT, DATA))
    profile = (
        "(version 1)(allow default)(deny network*)"
        # Without these two, `open` or `osascript` could start a program outside the locked folder.
        "(deny mach-lookup)(deny appleevent-send)"
        "(deny process-exec (literal \"/usr/bin/osascript\") (literal \"/usr/bin/open\") (literal \"/bin/launchctl\"))"
        "(deny file-write*)(deny file-read-data %s)"
        "(allow file-read* file-read-data file-write* (subpath %s))"
        "(allow file-write* (literal \"/dev/null\"))" % (private, _q(folder)))
    env = {"PATH": os.path.dirname(python()) + ":/usr/bin:/bin", "HOME": folder, "TMPDIR": folder, "LANG": "en_US.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
    return ["/usr/bin/sandbox-exec", "-p", profile] + argv, env


def _linux(argv, folder):
    cmd = [shutil.which("bwrap") or "bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
           "--ro-bind", "/usr", "/usr", "--ro-bind-try", "/etc/alternatives", "/etc/alternatives",
           "--ro-bind-try", "/etc/ld.so.cache", "/etc/ld.so.cache"]
    for d in ("/bin", "/lib", "/lib64", "/sbin"):
        if os.path.islink(d):
            cmd += ["--symlink", os.readlink(d), d]
        elif os.path.isdir(d):
            cmd += ["--ro-bind", d, d]
    cmd += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--bind", folder, "/work", "--chdir", "/work"]
    for k, v in (("PATH", "/usr/bin:/bin"), ("HOME", "/work"), ("TMPDIR", "/tmp"), ("LANG", "C.UTF-8"), ("PYTHONDONTWRITEBYTECODE", "1")):
        cmd += ["--setenv", k, v]
    return cmd + argv, {"PATH": "/usr/bin:/bin"}


def _wrap():
    return {"darwin": _mac, "linux": _linux}.get(sys.platform)


def _run(argv, folder, timeout):
    wrap = _wrap()
    if not wrap:
        raise NoSandbox("This system has no supported locked folder. On Windows, use WSL (see README.md).")
    folder = os.path.realpath(folder)
    # ulimit: no file larger than 100 MB, so a runaway program cannot fill the disk or the memory
    cmd, env = wrap(["/bin/bash", "-c", 'ulimit -f 204800; exec "$@"', "run"] + argv, folder)
    with tempfile.TemporaryFile() as out:
        p = subprocess.Popen(cmd, cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                             start_new_session=True)
        try:
            code = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            code = 124
        try:  # also ends anything left running in the background
            os.killpg(p.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        p.wait()
        size = out.seek(0, 2)
        out.seek(max(0, size - KEEP))
        text = out.read().decode("utf-8", "replace")
    return code, text + ("\n[timed out]" if code == 124 else "")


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


def run(argv, folder, timeout=30):
    """Return (exit_code, output). Exit code 124 means it timed out."""
    p = problem()
    if p:
        raise NoSandbox(p)
    return _run(argv, folder, timeout)
