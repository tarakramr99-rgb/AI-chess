"""Open files from a game folder. A command could have left a link to a private file there, so links are refused."""
import os
import stat


def opened(ws, name):
    """Open a normal file inside ws for reading bytes. Raises OSError or ValueError otherwise."""
    root = os.path.realpath(ws)
    path = os.path.join(root, name)
    if os.path.realpath(path) != os.path.normpath(path) or not os.path.normpath(path).startswith(root + os.sep):
        raise ValueError("%s is a link or is outside the workspace" % name)
    f = os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb")
    st = os.fstat(f.fileno())
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
        f.close()
        raise ValueError("%s is not a normal file" % name)
    return f


def text(ws, name, limit=2_000_000):
    with opened(ws, name) as f:
        return f.read(limit).decode("utf-8", "replace")


def names(ws, limit=50):
    """Normal files directly in the workspace."""
    out = []
    for n in sorted(os.listdir(ws)):
        try:
            opened(ws, n).close()
            out.append(n)
        except (OSError, ValueError):
            pass
    return out[:limit]
