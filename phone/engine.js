/* Runs the game engine (Python) in the background, so that the page stays quick. */
import { loadPyodide } from './py/pyodide.mjs';
let py, attempt, FS, count = 0, saving = Promise.resolve();
const runs = {}, active = new Set();

async function boot() {
  py = await loadPyodide({ indexURL: new URL('./py/', location.href).href, env: { HOME: '/tmp', AICHESS_DATA: '/keep/data', AICHESS_CONFIG: '/keep/settings.json', ...(location.hostname == 'ai-chess.invalid' ? {} : { AICHESS_FORGET: '1' }) } });
  FS = py.FS;
  FS.mkdirTree('/keep'); FS.mount(FS.filesystems.IDBFS, {}, '/keep');
  await new Promise((ok, no) => FS.syncfs(true, (e) => (e ? no(e) : ok())));
  const r = await fetch('./app.zip');
  if (!r.ok) throw Error('The game files are missing.');
  FS.mkdirTree('/app'); py.unpackArchive(await r.arrayBuffer(), 'zip', { extractDir: '/app' });
  attempt = py.runPython('import sys; sys.path.insert(0, "/app"); import engine; engine.attempt');
}
const ready = boot();
const save = () => (saving = saving.then(() => new Promise((ok) => FS.syncfs(false, (e) => { if (e) postMessage({ trouble: 'The game could not be saved on this device: ' + e }); ok(); }))));

async function http(n) {
  const stop = new AbortController(), t = setTimeout(() => stop.abort(), 180000);
  try {
    const r = await fetch(n.url, { method: n.body == null ? 'GET' : 'POST', headers: n.headers, body: n.body ?? undefined, signal: stop.signal, redirect: 'error', referrerPolicy: 'no-referrer', credentials: 'omit' });
    return { status: r.status, text: await r.text() };
  } catch (e) { return { error: stop.signal.aborted ? 'it took longer than 3 minutes' : 'no connection, or the service does not accept calls from an app' }; } finally { clearTimeout(t); }
}
const run = (n) => new Promise((ok) => { const id = ++count; runs[id] = ok; postMessage({ run: { ...n, id } }); });

async function job(request) {
  await ready;
  const job = new Date(Date.now() - new Date().getTimezoneOffset() * 6e4).toISOString().replace(/[-:]|\..*/g, '').replace('T', '-') + '-' + [...crypto.getRandomValues(new Uint8Array(2))].map((b) => b.toString(16).padStart(2, '0')).join('');
  for (const answers = []; ;) {
    const r = JSON.parse(attempt(JSON.stringify({ ...request, job, answers })));
    if (!r.need) { if (r.changed) save(); for (const x of r.todo || []) follow(x); return r; }
    if (r.view) postMessage({ view: r.view });
    answers.push(await (r.need.do == 'http' ? http(r.need) : run(r.need)));
  }
}
function follow(x) { // grades and reviews arrive when they are ready
  const key = [x.kind, x.id, x.n].join();
  if (active.has(key)) return;
  active.add(key); job({ later: x }).catch((e) => postMessage({ trouble: String(e) })).finally(() => active.delete(key));
}
onmessage = async ({ data }) => {
  if (data.ran) { runs[data.ran.id]?.(data.ran); delete runs[data.ran.id]; return; }
  try { const r = await job({ path: data.path, body: data.body }); postMessage({ id: data.id, ok: r.ok, error: r.error }); }
  catch (e) { postMessage({ id: data.id, error: 'The game engine had a problem: ' + String(e.message || e).slice(-400) }); }
};
