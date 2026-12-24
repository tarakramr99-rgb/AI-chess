// Plays a practice game in the phone version and tries to break out of its locked page:
//   python3 phone/build.py && node tests/phone.mjs            (needs Chrome; set CHROME to its path if it is not found)
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';

const ROOT = path.resolve(process.argv[2] || new URL('../dist/phone', import.meta.url).pathname) + '/'; // the built folder
const TYPES = { html: 'text/html', js: 'text/javascript', mjs: 'text/javascript', css: 'text/css', json: 'application/json', wasm: 'application/wasm', svg: 'image/svg+xml', png: 'image/png' };
const CHROME = process.env.CHROME || ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome', '/usr/bin/chromium'].find((p) => fs.existsSync(p));
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
setTimeout(() => { console.log('Too slow'); process.exit(1); }, 150000);

// the real locked page, plus an attacker inside it
const ATTACK = `<script>
const src = \`(async () => { const o = {};
try { const r = indexedDB.open("/keep"); o.storage = await new Promise((a) => { r.onsuccess = () => a("OPEN"); r.onerror = () => a("refused"); }); } catch (e) { o.storage = "refused"; }
for (const u of ["https://example.com/", "http://localhost:PORT/app.zip"]) try { await fetch(u, { mode: "no-cors" }); o[u] = "OPEN"; } catch (e) { o[u] = "refused"; }
try { importScripts("http://localhost:PORT/fun.js"); o.script = "OPEN"; } catch (e) { o.script = "refused"; }
try { const w = new WebSocket("ws://localhost:PORT/"); o.socket = await new Promise((a) => { w.onopen = () => a("OPEN"); w.onerror = () => a("refused"); }); } catch (e) { o.socket = "refused"; }
postMessage(o); })()\`;
let up = "refused"; try { parent.document.title; up = "OPEN"; } catch (e) {}
new Worker(URL.createObjectURL(new Blob([src]))).onmessage = (e) => parent.postMessage({ probe: { ...e.data, up } }, '*');
</script>`;
// a stand-in for an AI service: first it refuses the key, then it answers with anything that fits the form
let mode = 'refuse', calls_ = [], hung = [];
const fill = (s) => s.enum ? s.enum[0] : s.type == 'object' ? Object.fromEntries(Object.entries(s.properties).map(([k, v]) => [k, fill(v)])) : s.type == 'array' ? [fill(s.items)] : s.type == 'string' ? 'Text' : s.type == 'boolean' ? true : 1;
const service = async (q, r) => {
  const head = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*, authorization', 'Content-Type': 'application/json' };
  if (q.method == 'OPTIONS') { r.writeHead(204, head); return r.end(); }
  let t = ''; for await (const x of q) t += x;
  if (q.method == 'GET') { r.writeHead(200, head); return r.end(JSON.stringify({ data: [{ id: 'small-model' }, { id: 'big-model' }, { id: 'text-embedding-1' }] })); }
  calls_.push(q.headers.authorization); const f = JSON.parse(t).response_format;
  if (mode == 'refuse') { r.writeHead(401, head); return r.end('{"error": {"message": "Incorrect key"}}'); }
  if (mode == 'hang') { r.writeHead(200, head); return hung.push(r); }
  if (mode == 'broken') return q.socket.destroy();
  r.writeHead(200, head); r.end(JSON.stringify({ choices: [{ message: { content: JSON.stringify(fill(f.json_schema.schema)) } }], usage: { prompt_tokens: 9, completion_tokens: 9 } }));
};
let slow = 4000; // the first start is as slow as on a phone
const server = http.createServer(async (q, r) => {
  if (q.url.startsWith('/v1/')) return service(q, r);
  const n = q.url.split('?')[0].slice(1) || 'index.html', probe = n == 'probe.html', f = path.join(ROOT, probe ? 'runner.html' : n);
  if (!f.startsWith(ROOT) || !fs.existsSync(f)) { r.writeHead(404); return r.end(); }
  if (n == 'app.zip' && slow) { const ms = slow; slow = 0; await wait(ms); }
  r.writeHead(200, { 'Content-Type': TYPES[f.split('.').pop()] || 'application/octet-stream' });
  r.end(probe ? fs.readFileSync(f, 'utf8') + ATTACK.replaceAll('PORT', server.address().port) : fs.readFileSync(f));
}).listen(0, '127.0.0.1');
await wait(100);
const url = `http://localhost:${server.address().port}/`;

const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'aichess-'));
const chrome = spawn(CHROME, ['--headless=new', '--remote-debugging-port=0', '--user-data-dir=' + dir, '--no-first-run', '--no-sandbox', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const port = await new Promise((r) => { let t = ''; chrome.stderr.on('data', (d) => { t += d; const m = t.match(/DevTools listening on ws:\/\/[^:]+:(\d+)/); if (m) r(m[1]); }); });
const tab = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((x) => x.type == 'page');
const ws = new WebSocket(tab.webSocketDebuggerUrl), calls = {}, errors = [];
await new Promise((r) => (ws.onopen = r));
let id = 0;
ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) calls[m.id](m.result); else if (m.method == 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails.exception?.description); };
const cmd = (method, params = {}) => new Promise((r) => { calls[++id] = r; ws.send(JSON.stringify({ id, method, params })); });
const ev = async (expression) => { const r = await cmd('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }); if (r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description); return r.result.value; };
const until = async (x) => { for (let i = 0; i < 150; i++) { if (await ev(x)) return; await wait(200); } throw Error("Waited too long for " + x + ": " + (await ev("document.body.innerText.slice(0, 1500)"))); };

let bad = 0;
const check = (name, ok, more = '') => { console.log(ok ? 'ok    ' : 'FAILED', name, more); bad += !ok; };
await cmd('Runtime.enable');
await cmd('Emulation.setDeviceMetricsOverride', { width: 390, height: 800, deviceScaleFactor: 1, mobile: true });
await cmd('Page.navigate', { url });
const opened = Date.now(); await until("typeof Demo == 'object' && !!document.querySelector('[data-practice]')");
check('the menu is there before the engine', Date.now() - opened < 2500 && await ev("!!$('wake')"), Date.now() - opened + ' ms');
await ev("document.querySelector('[data-who=pc]').click(); document.querySelector('[data-demo=win]').click()"); await until("s?.demo");
check('a demo plays while the engine loads, with its buttons at the top', await ev("!!$('wake') && $('demobar').getBoundingClientRect().bottom < 60 && $('demobar').getBoundingClientRect().right <= $('sound').getBoundingClientRect().left && document.documentElement.scrollWidth <= innerWidth"));
await ev("document.querySelector('[data-demo=pause]').click()"); const paused = await ev("document.querySelector('[data-demo=pause]').textContent");
await ev("document.querySelector('[data-demo=exit]').click()"); await until("!$('page').hidden");
check('Exit leads back to the list of demos', paused == 'Continue' && await ev("$('demobar').hidden && !document.querySelector('[data-for=pc]').hidden"));
await ev("document.querySelector('[data-who=me]').click(); $('name').value = 'Ann'"); await until("!$('wake')");
check('the menu stays as it was when the engine is ready', await ev("$('name').value") == 'Ann');
await ev("api('/api/practice', { on: true })");
await ev('start()');
await ev("$('prob').value = 'digits'; $('new').click()");
await until("s && s.status == 'awaiting_answer'");
for (let i = 0; i < 300; i++) {
  const st = await ev('s.status');
  if (/mate$|^error$/.test(st)) break;
  if (!(await ev('busy'))) await ev(st == 'awaiting_answer' ? "document.querySelector('.opts button').click(); document.querySelector('[data-ans]').click()" : `document.querySelector('${st == 'awaiting_approval' ? '[data-ok="1"]' : '[data-r=clear]'}')?.click()`);
  await wait(150);
}
const moves = await ev("s.moves.map((m) => m.piece + ' ' + m.exit).join(', ')");
check('a practice game ends', /mate$/.test(await ev('s.status')), moves);
await ev("api('/api/recap', { id: s.id, text: 'It guesses from sex and age.' }).then(show)");
await ev("api('/api/teach', { id: s.id }).then(() => api('/api/teach', { id: s.id, question: 'Why?', move: 1 })).then(show)");
check('the teacher gives a lesson and answers', await ev('!!s.lesson && s.asked.length == 1'), await ev("$('err').textContent"));
check('programs run on the phone', /king [01]$/.test(moves), await ev('s.moves.at(-1).output'));
check('the page has no wide content', await ev('document.documentElement.scrollWidth <= innerWidth'));
await ev("api('/api/setup/connection', { id: 'openai', key: 'test-key-123456' })");
const known = "api('/api/setup').then((x) => x.connections.find((c) => c.id == 'openai').has_key)", had = await ev(known);
await wait(1500); // the game is saved shortly after the last change
await cmd('Page.navigate', { url });
await until("typeof s != 'undefined' && !!s?.result"); // you are where you were
await ev("$('home').click()");
await until("!!document.querySelector('#cont')");
await ev("document.querySelector('#cont').click()");
await until('!!s?.result');
check('the page forgets keys when it is closed', had === true && (await ev(known)) === false);
await ev('history.back()');
await until("!!document.querySelector('#cont')");
check('the game is still there after a restart', true);
const before = await ev("api('/api/setup').then((x) => x.games)"), after = await ev("api('/api/clean', { keep: '' }).then(() => api('/api/setup')).then((x) => x.games)");
check('finished games can be deleted', before == 1 && after == 0, before + ' ' + after);
const probe = await ev(`new Promise((ok) => { const f = document.createElement('iframe'); f.setAttribute('sandbox', 'allow-scripts');
  addEventListener('message', (e) => { if (e.data.probe) ok(e.data.probe); }); f.src = './probe.html'; document.body.append(f); setTimeout(() => ok(null), 9000); })`);
check('the locked page is really tested', !!probe && Object.keys(probe).length == 6);
check('nothing gets out of the locked page', !!probe && Object.values(probe).every((v) => v == 'refused'), JSON.stringify(probe));
// a real game with that service: a refused key, a lost connection, and then the same game goes on
await ev("api('/api/practice', { on: false })");
await ev(`api('/api/setup/connection', { id: 'other', url: '${url}v1', key: ' "wrong-key-123456" ' })`);
await ev("api('/api/setup').then((x) => api('/api/setup/roles', { roles: Object.fromEntries(Object.keys(x.roles).map((k) => [k, { connection: 'other', model: 'm' }])) }))");
check('the menu shows the models of the service', (await ev("api('/api/setup/models', { id: 'other' }).then((x) => x.models.join())")) == 'small-model,big-model');
await ev('start()');
await ev("$('new').click()");
check('a notice comes before the first real game', await ev("!!document.querySelector('dialog[open]')") && !calls_.length);
await ev("document.querySelector('dialog .go').click()");
await until("typeof s != 'undefined' && s?.status == 'error'");
check('a refused key is explained', /paste a new key/.test(await ev("$('turn').innerText")) && calls_[0] == 'Bearer wrong-key-123456', await ev("$('turn').innerText.split('\\n').slice(0, 3).join(' | ')"));
mode = 'broken'; await ev("document.querySelector('[data-p=\"/api/retry\"]').click()"); await wait(800); await until("s?.status == 'error' && !busy");
check('a lost connection is explained', /can't be reached/.test(await ev("$('turn').innerText")));
mode = 'fine'; await ev("document.querySelector('#turn [data-go=setup]').click()"); await until("!!document.querySelector('[data-key=other]')");
await ev(`api('/api/setup/connection', { id: 'other', key: 'right-key-123456' })`);
await ev('history.back()'); await until("s?.status == 'error'"); await ev("document.querySelector('[data-p=\"/api/retry\"]').click()");
await until("s?.moves?.length > 0 && s.status != 'thinking'");
const bar = [];
for (const width of [340, 360, 393, 412]) {
  await cmd('Emulation.setDeviceMetricsOverride', { width, height: 800, deviceScaleFactor: 1, mobile: true }); await wait(150);
  bar.push(await ev("!$('stopnow').hidden && $('navsetup').getBoundingClientRect().right <= document.documentElement.clientWidth && document.documentElement.scrollWidth <= innerWidth && innerWidth <= " + width));
}
check('every button at the top fits next to End', bar.every(Boolean), bar.join());
await cmd('Emulation.setTouchEmulationEnabled', { enabled: true });
await ev("document.querySelector('[data-opt]').click()"); await wait(700);
const sent = await ev("(() => { const r = document.querySelector('[data-ans]').getBoundingClientRect(); return [document.activeElement.tagName, r.top > 0 && r.bottom < innerHeight - 60].join() })()");
check('choosing an answer shows Send and opens no keyboard', sent == 'BUTTON,true', sent);
await cmd('Emulation.setTouchEmulationEnabled', { enabled: false });
check('the same game goes on with the new key', calls_.at(-1) == 'Bearer right-key-123456', await ev("s.moves[0].piece + ' ' + s.status"));
mode = 'hang'; await ev("window.old = s.id; $('note').value = 'x'; document.querySelector('[data-ans]').click()"); await wait(700);
await ev("$('stopnow').click()"); await ev("document.querySelector('dialog button[value=\"/api/end\"]').click()"); await until("s?.status == 'ended'");
check('a game can be ended while the AI hangs', await ev('s.id == old && !busy'));
mode = 'fine'; await ev("document.querySelector('[data-restart]').click()"); await until("s?.id != old && s?.moves?.length > 0 && s.status != 'thinking'"); hung.forEach((x) => x.end('{}')); await wait(800);
check('and started again, and the old answer changes nothing', await ev("api('/api/state?id=' + old).then((x) => x.status == 'ended' && s.id != old && !$('err').textContent)"), await ev("$('err').textContent"));
check('the page never gets a key back', !/(wrong|right)-key/.test(await ev("Promise.all([api('/api/setup'), api('/api/home')]).then((x) => JSON.stringify([x, s]))")));
check('no page errors', !errors.length, errors.join('; '));
ws.close(); chrome.kill(); server.close();
await wait(300);
fs.rmSync(dir, { recursive: true, force: true, maxRetries: 5 });
process.exit(bad ? 1 : 0);
