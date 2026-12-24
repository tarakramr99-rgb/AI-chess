/* One fresh Python for one command. Lives in the locked page, see runner.html. */
let py;
const RUN = `
import base64, io, os, runpy, sys, traceback
def go(args, files):
    os.makedirs("/work", exist_ok=True); os.chdir("/work")
    for n, b in files.items():
        if os.path.dirname(n): os.makedirs(os.path.dirname(n), exist_ok=True)
        with open(n, "wb") as f: f.write(base64.b64decode(b))
    class Out(io.StringIO):
        def write(self, t):
            if self.tell() < 400000: super().write(t)
            return len(t)
    out, code = Out(), 0
    sys.stdout = sys.stderr = out
    try:
        sys.dont_write_bytecode = True
        if args[0] == "-c":
            sys.argv = ["-c"] + args[2:]; sys.path.insert(0, "/work")
            exec(compile(args[1], "<command>", "exec"), {"__name__": "__main__"})
        elif args[0] == "-m":
            sys.argv = args[1:]; sys.path.insert(0, "/work"); runpy.run_module(args[1], run_name="__main__", alter_sys=True)
        else:
            sys.argv = list(args); sys.path.insert(0, os.path.dirname(os.path.abspath(args[0]))); runpy.run_path(args[0], run_name="__main__")
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 0 if e.code is None else 1
        if isinstance(e.code, str): out.write(e.code + "\\n")
    except BaseException:
        code = 1; traceback.print_exc()
    changed, left = {}, set()
    for d, dirs, names in os.walk("/work"):
        dirs[:] = [x for x in dirs if x != "__pycache__"]
        for n in names:
            p = os.path.join(d, n); rel = os.path.relpath(p, "/work"); left.add(rel)
            if os.path.islink(p) or not os.path.isfile(p) or os.path.getsize(p) > 5000000: continue
            with open(p, "rb") as f: b = base64.b64encode(f.read()).decode()
            if files.get(rel) != b: changed[rel] = b
    return {"code": code & 255, "out": out.getvalue(), "files": changed, "gone": [n for n in files if n not in left]}
import json
lambda t: json.dumps(go(*json.loads(t)))
`;
onmessage = async ({ data }) => {
  if (data.boot) {
    try {
      const k = data.boot, real = self.fetch;
      self.fetch = async (u) => { u = String(u.url || u); return u.endsWith('.wasm') ? new Response(k.wasm, { headers: { 'content-type': 'application/wasm' } }) : u.endsWith('.zip') ? new Response(k.stdlib) : new Response(k.lock); };
      const [{ loadPyodide }, asm] = await Promise.all([import(k.main), import(k.asm)]);
      const p = await loadPyodide({ indexURL: 'https://python.invalid/', createPyodideModule: asm.default, lockFileContents: k.lock, jsglobals: {}, env: { HOME: '/work' } });
      self.fetch = real; py = p.runPython(RUN); postMessage({ up: true });
    } catch (e) { postMessage({ error: String(e.message || e) }); }
    return;
  }
  postMessage(JSON.parse(py(JSON.stringify([data.run.args, data.run.files]))));
};
