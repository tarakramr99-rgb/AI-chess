"""Run commands confined to one folder: no network, no writes outside, no reading /Users outside."""
import os
import signal
import subprocess


def _q(path):
    return '"' + os.path.realpath(path).replace("\\", "\\\\").replace('"', '\\"') + '"'


def run(argv, folder, timeout=30):
    """Return (exit_code, output). Exit code 124 means it timed out."""
    folder = os.path.realpath(folder)
    from .config import ROOT, DATA
    profile = (
        "(version 1)(allow default)(deny network*)"
        "(deny file-write*)(deny file-read-data (subpath \"/Users\") (subpath %s) (subpath %s))"
        "(allow file-read* file-read-data file-write* (subpath %s))"
        "(allow file-write* (literal \"/dev/null\"))" % (_q(ROOT), _q(DATA), _q(folder)))
    env = {"PATH": "/usr/bin:/bin", "HOME": folder, "TMPDIR": folder, "LANG": "en_US.UTF-8",
           "PYTHONDONTWRITEBYTECODE": "1"}
    p = subprocess.Popen(["/usr/bin/sandbox-exec", "-p", profile] + argv, cwd=folder, env=env,
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         start_new_session=True)
    try:
        out, _ = p.communicate(timeout=timeout)
        code = p.returncode
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        out, _ = p.communicate()
        code, out = 124, out + b"\n[timed out]"
    return code, out.decode("utf-8", "replace")
