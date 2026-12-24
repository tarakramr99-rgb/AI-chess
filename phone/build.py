"""Build the phone version as a folder of plain files: python3 phone/build.py [OUTPUT]   (default dist/phone)

Pyodide (Python for web pages, MPL-2.0) is downloaded once and checked against the fingerprint below."""
import base64
import hashlib
import io
import json
import os
import shutil
import sys
import tarfile
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PYODIDE = "314.0.8"
SHA512 = "74Wq1kXOC+CCEzAfxuRAO701nAcCMLjf8NrwvWpu8S41dVMXwXmLQ05dYB+F4e46AdnGo0oq7YHSVUpHsoarLQ=="
PY = ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json")


def pyodide():
    cache = os.path.join(ROOT, "dist", "pyodide-%s.tgz" % PYODIDE)
    if not os.path.exists(cache):
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        with urllib.request.urlopen("https://registry.npmjs.org/pyodide/-/pyodide-%s.tgz" % PYODIDE, timeout=120) as r, open(cache, "wb") as f:
            shutil.copyfileobj(r, f)
    with open(cache, "rb") as f:
        raw = f.read()
    if base64.b64encode(hashlib.sha512(raw).digest()).decode() != SHA512:
        raise SystemExit("The Pyodide download has the wrong fingerprint: " + cache)
    with tarfile.open(fileobj=io.BytesIO(raw)) as t:
        return {n: t.extractfile("package/" + n).read() for n in PY}


def app_zip():
    """The game engine and the problems."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(os.path.join(HERE, "engine.py"), "engine.py")
        for f in ("share.py", "collector.json"):
            z.write(os.path.join(ROOT, f), f)
        for top in ("aichess", "problems"):
            for d, dirs, files in os.walk(os.path.join(ROOT, top)):
                dirs[:] = sorted(x for x in dirs if x != "__pycache__")
                for n in sorted(files):
                    if n not in ("prepare.py", ".DS_Store"):
                        p = os.path.join(d, n)
                        z.write(p, os.path.relpath(p, ROOT))
    return out.getvalue()


def main(out):
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(os.path.join(out, "py"))
    files = {"py/" + n: b for n, b in pyodide().items()}
    files["app.zip"] = app_zip()
    for n in ("style.css", "app.js", "fun.js", "demo.js", "demo.json", "icon.svg"):
        with open(os.path.join(ROOT, "web", n), "rb") as f:
            files[n] = f.read()
    for n in ("engine.js", "runner.js", "runner.html", "phone.js"):
        with open(os.path.join(HERE, n), "rb") as f:
            files[n] = f.read()
    for n in os.listdir(os.path.join(HERE, "icons")):
        with open(os.path.join(HERE, "icons", n), "rb") as f:
            files[n] = f.read()
    with open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8") as f:
        page = f.read()
    csp = ("default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
           "connect-src 'self' https:; frame-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'")
    for a, b in (('href="/', 'href="./'), ('src="/', 'src="./'), ("<title>", '<meta http-equiv="Content-Security-Policy" content="%s">\n<title>' % csp),
                 ("</head>", '<link rel="manifest" href="./manifest.json">\n<link rel="apple-touch-icon" href="./icon-180.png">\n'
                             '<meta name="apple-mobile-web-app-capable" content="yes">\n<meta name="theme-color" content="#262421">\n</head>'),
                 ('<script src="./app.js">', '<script src="./phone.js"></script>\n<script src="./app.js">')):
        assert a in page, a
        page = page.replace(a, b)
    files["index.html"] = page.encode()
    files["manifest.json"] = json.dumps({"name": "AI-chess", "short_name": "AI-chess", "start_url": "./", "display": "standalone", "background_color": "#302e2b",
                                         "theme_color": "#262421", "icons": [{"src": "icon-%d.png" % s, "sizes": "%dx%d" % (s, s), "type": "image/png"} for s in (192, 512)]}).encode()
    version = hashlib.sha256(b"".join(files[n] for n in sorted(files))).hexdigest()[:12]
    with open(os.path.join(HERE, "sw.js"), encoding="utf-8") as f:
        files["sw.js"] = f.read().replace("VERSION", version).replace("FILE_LIST", json.dumps(["./"] + sorted(files))).encode()
    for n, b in files.items():
        with open(os.path.join(out, n), "wb") as f:
            f.write(b)
    print("Built %s: %d files, %.1f MB, version %s" % (out, len(files), sum(map(len, files.values())) / 1e6, version))


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "dist", "phone")))
