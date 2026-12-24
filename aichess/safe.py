"""Work with the files of a game folder. A command may have left links there, or may still be changing it.

So no path is ever checked first and opened later: every folder on the way is opened by itself and links are refused
(O_NOFOLLOW). Nothing outside the game folder can be reached, whatever a program does at the same time."""
import contextlib
import os
import shutil
import stat
import subprocess
import sys

FOLDER = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
SKIP = {".git", "__pycache__", "node_modules", ".venv", "venv", ".tox", ".mypy_cache", ".pytest_cache", ".ruff_cache", ".DS_Store"}


def _parts(name):
    parts = os.path.normpath(name).split(os.sep)
    if not name or "\0" in name or os.path.isabs(name) or ".." in parts or parts == ["."]:
        raise ValueError("%s is outside the workspace" % (name or "that file"))
    return parts


@contextlib.contextmanager
def _at(ws, name, make=False):
    """The open folder that holds `name`, and the last part of the name. `make` creates folders and removes what stands in the way."""
    parts = _parts(name)
    fd = os.open(os.path.realpath(ws), FOLDER)
    try:
        for x in parts[:-1]:
            try:
                new = os.open(x, FOLDER, dir_fd=fd)
            except OSError:
                if not make:
                    raise ValueError("%s was not found, or is a link" % name)
                with contextlib.suppress(FileNotFoundError):
                    os.unlink(x, dir_fd=fd)
                os.mkdir(x, dir_fd=fd)
                new = os.open(x, FOLDER, dir_fd=fd)
            os.close(fd)
            fd = new
        yield fd, parts[-1]
    finally:
        os.close(fd)


def _normal(st):
    return stat.S_ISREG(st.st_mode) and st.st_nlink == 1


def opened(ws, name):
    """Open a normal file inside ws for reading bytes. Raises OSError or ValueError otherwise."""
    with _at(ws, name) as (fd, last):
        try:
            f = os.open(last, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        except FileNotFoundError:
            raise ValueError("%s was not found" % name)
    if not _normal(os.fstat(f)):
        os.close(f)
        raise ValueError("%s is not a normal file" % name)
    return os.fdopen(f, "rb")


def text(ws, name, limit=2_000_000):
    with opened(ws, name) as f:
        return f.read(limit).decode("utf-8", "replace")


class TooMuch(ValueError):
    pass


def data(ws, name, limit=110_000_000):
    """The whole file. A file that is too large is an error, never cut without a word."""
    with opened(ws, name) as f:
        out = f.read(limit + 1)
    if len(out) > limit:
        raise TooMuch("%s is larger than %d MB" % (name, limit // 1_000_000))
    return out


def mode(ws, name):
    with opened(ws, name) as f:
        return 0o755 if os.fstat(f.fileno()).st_mode & 0o100 else 0o644


MOST = 20_000  # files in a workspace


def names(ws, limit=5 * MOST, cut=False):
    """Normal files in the workspace and its folders, without caches and links. Too many is an error, unless `cut`."""
    out = []

    def walk(fd, before):
        for n in sorted(os.listdir(fd)):
            if n in SKIP:
                continue
            if len(out) >= limit:
                if cut:
                    return
                raise TooMuch("there are more than %d files" % limit)
            try:
                st = os.stat(n, dir_fd=fd, follow_symlinks=False)
                if stat.S_ISDIR(st.st_mode) and before.count("/") < 40:
                    sub = os.open(n, FOLDER, dir_fd=fd)
                    try:
                        walk(sub, before + n + "/")
                    finally:
                        os.close(sub)
                elif _normal(st):
                    out.append(before + n)
            except OSError:  # it changed or vanished meanwhile
                pass

    root = os.open(os.path.realpath(ws), FOLDER)
    try:
        walk(root, "")
    finally:
        os.close(root)
    return sorted(out, key=lambda x: (x.count("/"), x))


def _clear(fd, name):
    """Delete a folder and what is in it, never following a link."""
    sub = os.open(name, FOLDER, dir_fd=fd)
    try:
        for n in os.listdir(sub):
            if stat.S_ISDIR(os.stat(n, dir_fd=sub, follow_symlinks=False).st_mode):
                _clear(sub, n)
            else:
                os.unlink(n, dir_fd=sub)
    finally:
        os.close(sub)
    os.rmdir(name, dir_fd=fd)


def put(ws, name, content, mode=0o644, clear=False):
    """Write a file inside ws. Links and files that stand in the way are removed, never followed. `clear` also removes a folder."""
    with _at(ws, name, make=True) as (fd, last):
        with contextlib.suppress(FileNotFoundError):
            if stat.S_ISDIR(os.stat(last, dir_fd=fd, follow_symlinks=False).st_mode):
                if not clear:
                    raise ValueError("%s is a folder" % name)
                _clear(fd, last)
            else:
                os.unlink(last, dir_fd=fd)
        with os.fdopen(os.open(last, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode, dir_fd=fd), "wb") as f:
            f.write(content)


def unlock(ws):
    """Give back the right to read and change everything in ws, in case a command took it away. Only for when no command is running."""
    def fix(p, folder):
        st = os.lstat(p)
        if stat.S_ISLNK(st.st_mode):
            return
        if getattr(st, "st_flags", 0):
            os.chflags(p, 0)
        need = 0o700 if folder else 0o600
        if st.st_mode & need != need:
            os.chmod(p, stat.S_IMODE(st.st_mode) | need)

    ws = os.path.realpath(ws)
    if sys.platform == "darwin":
        subprocess.run(["/bin/chmod", "-R", "-P", "-N", ws], capture_output=True, timeout=60)
    fix(ws, True)
    for d, folders, files in os.walk(ws):  # from the top down, so that every folder is open before it is read
        for n in folders + files:
            with contextlib.suppress(OSError):
                fix(os.path.join(d, n), n in folders)


def remove(ws, name):
    with _at(ws, name) as (fd, last):
        os.unlink(last, dir_fd=fd)


def copy(ws, to):
    """Copy the normal files of a game folder to a new folder. Links, pipes and caches stay behind."""
    os.makedirs(to)
    for n in names(ws):
        try:
            f = opened(ws, n)
        except (OSError, ValueError):
            continue
        with f:
            os.makedirs(os.path.dirname(os.path.join(to, n)), exist_ok=True)
            with open(os.path.join(to, n), "xb") as g:
                shutil.copyfileobj(f, g)
            os.chmod(os.path.join(to, n), 0o755 if os.fstat(f.fileno()).st_mode & 0o100 else 0o644)
