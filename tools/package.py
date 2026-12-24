"""Build the files people download:  python3 tools/package.py VERSION [OUTPUT FOLDER]

Packs only what is committed in Git, so games, keys and other local files can never slip in. The .dmg needs a Mac."""
import io
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ONLINE = b"https://github.com/tarakramr99-rgb/AI-chess/raw/main/"
SKIP = (".github/", "tests/", "phone/", "docs/", "tools/", "collector/", "community/", ".gitignore", ".gitattributes")
LAUNCH = """#!/bin/bash
# Starts AI-chess without a Terminal window. Games are kept in your own Library folder.
cd "$(dirname "$0")/../Resources/game" || exit 1
export AICHESS_DATA="$HOME/Library/Application Support/AI-chess/data" PYTHONDONTWRITEBYTECODE=1
mkdir -p "$AICHESS_DATA"
if ! /usr/bin/python3 --version >/dev/null 2>&1; then
  xcode-select --install 2>/dev/null
  osascript -e 'display dialog "AI-chess needs Python, which Apple provides for free. Accept the installation window, wait until it is finished, then open AI-chess again." buttons {"OK"} default button 1 with title "AI-chess"'
  exit 1
fi
export PATH="$PATH:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin"
for d in "$HOME"/.nvm/versions/node/*/bin; do [ -d "$d" ] && PATH="$PATH:$d"; done
exec /usr/bin/python3 play.py --app >"$HOME/Library/Application Support/AI-chess/log.txt" 2>&1
"""


def committed():
    """The files of the last commit: name, content, may it be run."""
    raw = subprocess.run(["git", "-C", ROOT, "archive", "--format=tar", "HEAD"], check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(raw)) as t:
        for m in t.getmembers():
            if m.isfile() and not m.name.startswith(SKIP):
                data = t.extractfile(m).read()
                if m.name.endswith(".md"):  # the pictures and the longer texts are only online
                    data = re.sub(rb'(\]\(|src="|href=")(docs/|phone/|collector/|tests/|tools/|community/)', rb"\1" + ONLINE + rb"\2", data)
                yield m.name, data, bool(m.mode & 0o100)


def linux(files, version, out):
    with tarfile.open(os.path.join(out, "AI-chess-%s-linux.tar.gz" % version), "w:gz") as t:
        for name, data, run in files:
            if not name.endswith((".bat", ".command")):
                i = tarfile.TarInfo("AI-chess/" + name)
                i.size, i.mode = len(data), 0o755 if run else 0o644
                t.addfile(i, io.BytesIO(data))


def windows(files, version, out):
    with zipfile.ZipFile(os.path.join(out, "AI-chess-%s-windows.zip" % version), "w", zipfile.ZIP_DEFLATED) as z:
        for name, data, _ in files:
            if not name.endswith(".command"):
                z.writestr("AI-chess/" + name, data)


def mac(files, version, out):
    with tempfile.TemporaryDirectory() as t:
        app = os.path.join(t, "dmg", "AI-chess.app", "Contents")
        for name, data, run in files:
            if not name.endswith((".bat", ".command", ".sh")):
                p = os.path.join(app, "Resources", "game", name)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "wb") as f:
                    f.write(data)
        os.makedirs(os.path.join(app, "MacOS"))
        start = os.path.join(app, "MacOS", "AI-chess")
        with open(start, "w") as f:
            f.write(LAUNCH)
        os.chmod(start, 0o755)
        icons = os.path.join(t, "icon.iconset")
        os.mkdir(icons)
        big = os.path.join(ROOT, "phone", "icons", "icon-512.png")
        for s in (16, 32, 128, 256, 512):
            for scale, end in ((1, ""), (2, "@2x")):
                if s * scale <= 512:
                    subprocess.run(["sips", "-z", str(s * scale), str(s * scale), big, "--out", os.path.join(icons, "icon_%dx%d%s.png" % (s, s, end))], check=True, capture_output=True)
        subprocess.run(["iconutil", "-c", "icns", icons, "-o", os.path.join(app, "Resources", "icon.icns")], check=True)
        with open(os.path.join(app, "Info.plist"), "wb") as f:
            plistlib.dump({"CFBundleName": "AI-chess", "CFBundleIdentifier": "org.aichess.game", "CFBundleExecutable": "AI-chess", "CFBundleIconFile": "icon",
                           "CFBundlePackageType": "APPL", "CFBundleShortVersionString": version, "CFBundleVersion": version, "LSMinimumSystemVersion": "12.0",
                           "LSUIElement": True}, f)
        subprocess.run(["codesign", "--force", "--sign", "-", os.path.dirname(app)], check=True, capture_output=True)
        os.symlink("/Applications", os.path.join(t, "dmg", "Applications"))
        dmg = os.path.join(out, "AI-chess-%s-mac.dmg" % version)
        subprocess.run(["hdiutil", "create", "-quiet", "-ov", "-volname", "AI-chess", "-srcfolder", os.path.join(t, "dmg"), "-format", "UDZO", dmg], check=True)


if __name__ == "__main__":
    version, out = sys.argv[1], os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "dist"))
    os.makedirs(out, exist_ok=True)
    files = list(committed())
    linux(files, version, out)
    windows(files, version, out)
    if shutil.which("hdiutil"):
        mac(files, version, out)
    for n in sorted(os.listdir(out)):
        if version in n:
            print("%8.1f kB  %s" % (os.path.getsize(os.path.join(out, n)) / 1000, n))
