// Record the four short videos and the animated picture for the README:  node tools/make_video.mjs [promo|howto|create|phone|gif]   (phone needs python3 phone/build.py first)
// Needs Chrome and ffmpeg. Every screen is the real game, running live; a stage shows several at once. Music and sounds are made here, so nothing needs a licence.
import { spawn, execFileSync } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';

const ROOT = path.join(path.dirname(new URL(import.meta.url).pathname), '..'), KIND = process.argv[2] || 'promo', PHONE = KIND == 'phone';
const TMP = fs.mkdtempSync(path.join(os.tmpdir(), 'aichess-video-')), PORT = { promo: 8871, howto: 8872, phone: 8873, gif: 8874, create: 8875 }[KIND];
const CHROME = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const QR = fs.readFileSync(ROOT + '/docs/qr.svg', 'utf8').replace('<svg', '<svg class="qr"'); // the newest release

const STAGE = `<!doctype html><meta charset="utf-8"><style>
*{box-sizing:border-box;margin:0}body{width:1280px;height:720px;overflow:hidden;background:radial-gradient(circle at 50% 35%,#4a5b36,#1b1d15 75%);color:#fff;font-family:-apple-system,system-ui,"Segoe UI",Roboto,sans-serif}
.pane{position:absolute;overflow:clip;border-radius:16px;background:#262421;border:3px solid #f7c94899;box-shadow:0 18px 50px #000a;opacity:0;transform:scale(.55);pointer-events:none;transition:opacity .25s,transform .42s cubic-bezier(.2,1.5,.4,1),left .5s cubic-bezier(.2,.8,.2,1),top .5s cubic-bezier(.2,.8,.2,1),width .5s cubic-bezier(.2,.8,.2,1),height .5s cubic-bezier(.2,.8,.2,1)}
.pane.on{opacity:1;transform:none}.pane.full{border-color:#0000;border-radius:0;box-shadow:none}.pane.ph{border:8px solid #0c0b0a;border-radius:34px}
.pane .cam{position:absolute;left:0;top:0;transform-origin:0 0;transition:transform .7s cubic-bezier(.2,.8,.2,1)}.pane iframe{border:0;display:block}
.pane .tag{position:absolute;left:0;right:0;bottom:0;padding:44px 16px 12px;font-size:32px;line-height:1.1;font-weight:900;letter-spacing:-.5px;text-align:center;background:linear-gradient(#0000,#000e 60%)}.pane .tag:empty{display:none}.tag b,#cap b{color:#f7c948}
#cap{position:absolute;left:0;right:0;bottom:0;z-index:20;padding:90px 30px 26px;text-align:center;background:linear-gradient(#0000,#000e 55%)}#cap.none{opacity:0}#cap div{font-size:64px;line-height:1.05;font-weight:900;letter-spacing:-1.5px;-webkit-text-stroke:9px #17150f;paint-order:stroke fill}
#cap span{display:inline-block;margin:0 8px;animation:slam .32s both cubic-bezier(.2,1.6,.4,1)}#cap.top{bottom:auto;top:0;padding:18px 30px 60px;background:linear-gradient(#000e 45%,#0000)}
#card{position:absolute;inset:0;z-index:30;display:grid;place-content:center;justify-items:center;gap:18px;text-align:center;background:repeating-conic-gradient(from 0deg at 50% 44%,#35512255 0 12deg,#0000 0 24deg),radial-gradient(#4a5b36,#1b1d15);transition:opacity .25s}#card.off{opacity:0}
#card h1{font-size:112px;line-height:1;font-weight:900;letter-spacing:-4px;animation:slam .45s .5s both cubic-bezier(.2,1.6,.4,1)}#card h2{font-size:58px;font-weight:900;letter-spacing:-1px}#card p{font-size:32px;font-weight:700;color:#f7c948;animation:rise .4s .8s both}#card code{font:24px ui-monospace,Menlo,monospace}
.party{display:flex;gap:8px}.party svg{width:120px;height:120px;animation:hop .45s both cubic-bezier(.2,1.5,.4,1)}.qr{width:230px;height:230px;border-radius:14px}.row{display:flex;gap:44px;align-items:center}.row .qr{width:300px;height:300px}
.steps{display:grid;gap:14px;text-align:left}.steps div{background:#1c1a17;border-left:7px solid #81b64c;border-radius:12px;padding:14px 22px;font-size:25px;line-height:1.3;width:660px;animation:rise .35s both}.steps b{color:#f7c948}.steps div:nth-child(2){animation-delay:.25s}.steps div:nth-child(3){animation-delay:.5s}.steps div:nth-child(4){animation-delay:.75s}
.chips{position:absolute;left:0;right:0;top:22px;z-index:21;display:flex;justify-content:center;gap:14px}.chips b{font-size:32px;background:#fff;color:#22251b;border-radius:14px;padding:9px 22px;animation:slam .35s both cubic-bezier(.2,1.6,.4,1)}.chips b:last-child{background:#f7c948}
#card.still h1,#card.still p,#card.still svg{animation:none}
@keyframes slam{from{transform:scale(2.4) rotate(-5deg);opacity:0}}@keyframes rise{from{transform:translateY(26px);opacity:0}}@keyframes hop{from{transform:translateY(70px);opacity:0}}
</style><div id="defs"></div><div id="cap" class="none"></div><div id="chips"></div><div id="card"></div><script>
const $ = (i) => document.getElementById(i), heard = []; let loud = '';
const words = (t) => t.replace(/\\*(.+?)\\*/g, (_, w) => w.split(' ').map((x) => '^' + x).join(' ')).split(' ');
function cap(t, top) { const c = $('cap'); c.className = t ? (top ? 'top' : '') : 'none'; if (t) c.innerHTML = '<div>' + words(t).map((w, i) => '<span style="animation-delay:' + i * .07 + 's">' + (w[0] == '^' ? '<b>' + w.slice(1) + '</b>' : w) + '</span>').join('') + '</div>'; }
function chips(list) { $('chips').className = 'chips'; $('chips').innerHTML = list.map((x, i) => '<b style="animation-delay:' + i * .18 + 's">' + x + '</b>').join(''); }
function party() { return '<div class="party">' + ['pawn', 'knight', 'bishop', 'rook', 'queen', 'king'].map((p, i) => '<svg class="pc ' + p + '" style="animation-delay:' + i * .08 + 's"><use href="#' + p + '"/></svg>').join('') + '</div>'; }
function card(h, still) { $('card').className = h ? (still ? 'still' : '') : 'off'; if (h) $('card').innerHTML = h.replace('PARTY', party()); }
function pane(n, vw, vh, phone) { const p = document.createElement('div'); p.id = 'p_' + n; p.className = 'pane' + (phone ? ' ph' : ''); p.innerHTML = '<div class="cam"><iframe name="' + n + '" src="/" width="' + vw + '" height="' + vh + '"></iframe></div><div class="tag"></div>'; p.vw = vw; p.vh = vh; p.k = 1; document.body.insertBefore(p, $('cap')); }
function aim(p, w, h) { const b = w / p.vw; let x = 0, y = 0, k = b * p.k; // the camera: look at one part of the screen
  if (p.sel) { const e = p.querySelector('iframe').contentDocument.querySelector(p.sel); if (e) { const r = e.getBoundingClientRect(); x = w / 2 - (r.left + r.width / 2) * k; y = p.mid ? h * p.mid - (r.top + r.height / 2) * k : 14 - r.top * k; } }
  x = Math.min(0, Math.max(w - p.vw * k, x)); y = Math.min(0, Math.max(h - p.vh * k, y)); p.querySelector('.cam').style.transform = 'translate(' + x + 'px,' + y + 'px) scale(' + k + ')'; }
function put(n, x, y, w, h, tag, z) { const p = $('p_' + n), edge = p.classList.contains('ph') ? 16 : 6, first = !p.classList.contains('on'); if (first) p.style.transition = 'none'; Object.assign(p.style, { left: x + 'px', top: y + 'px', width: w + 'px', height: h + 'px', zIndex: z || 5 }); p.w = w - edge; p.h = h - edge;
  p.classList.toggle('full', w == 1280); if (first) { p.querySelector('.cam').style.transition = 'none'; aim(p, p.w, p.h); void p.offsetWidth; p.style.transition = p.querySelector('.cam').style.transition = ''; } else aim(p, p.w, p.h);
  p.querySelector('.tag').innerHTML = (tag || '').replace(/\\*(.+?)\\*/g, '<b>$1</b>'); p.classList.add('on'); }
function look(n, sel, k, mid) { const p = $('p_' + n); p.sel = sel; p.k = k || 1; p.mid = mid || 0; if (p.w) aim(p, p.w, p.h); }
function away(...n) { for (const p of n.length ? n.map((x) => $('p_' + x)) : document.querySelectorAll('.pane')) p.classList.remove('on'); }
</script>`;
// what every game screen on the stage gets: no demo bar, its sounds reported to the stage, and a way to jump to a moment
const INSIDE = `(() => { const c = document.createElement('style'); c.textContent = '#demobar${KIND == 'gif' ? '' : ',#caption'}{display:none!important}.looked,.aim{outline:4px solid #f0c04a!important;outline-offset:3px;border-radius:7px}html::-webkit-scrollbar{display:none}.link.aim{outline-offset:1px}.path{font-size:0!important}.path::after{content:"~/AI-chess/data";font-size:14px}'; document.head.append(c);
  Fun.play = (n) => { if (parent.eval('loud') == window.name) parent.eval('heard').push([n, Date.now() / 1000]); };
  window.zz = (ms) => new Promise((r) => setTimeout(r, ms));
  window.jump = async (kind, n) => { await Demo.play(kind); Demo.press('pause'); if (kind == 'create') await zz(1500); for (let i = 0; i < n; i++) { Demo.press('skip'); await zz(kind == 'create' ? 450 : 30); } };
  window.next = (n = 1) => { for (let i = 0; i < n; i++) Demo.press('skip'); };
  window.aimAt = (q) => { document.querySelectorAll('.aim').forEach((x) => x.classList.remove('aim')); document.querySelector(q)?.classList.add('aim'); };
  window.text = async (id, t) => { for (let i = 1; i <= t.length; i++) { $(id).value = t.slice(0, i); await zz(28); } }; })()`;

const game = spawn('python3', PHONE ? ['-m', 'http.server', PORT, '--bind', '127.0.0.1'] : ['play.py', '--mock', '--no-browser', '--port', PORT], { cwd: PHONE ? ROOT + '/dist/phone' : ROOT, stdio: 'ignore', env: { ...process.env, AICHESS_DATA: TMP + '/data', AICHESS_CONFIG: TMP + '/settings.json' } });
// The game refuses to be shown inside another page. Only here, for the recording, a small go-between on this computer allows it.
const stage = http.createServer((q, r) => {
  if (q.url == '/stage') { r.writeHead(200, { 'Content-Type': 'text/html' }); return r.end(STAGE); }
  const headers = { ...q.headers, host: '127.0.0.1:' + PORT }; if (headers.origin) headers.origin = 'http://127.0.0.1:' + PORT;
  q.pipe(http.request({ host: '127.0.0.1', port: PORT, path: q.url, method: q.method, headers }, (x) => { const h = { ...x.headers }; delete h['content-security-policy']; r.writeHead(x.statusCode, h); x.pipe(r); }).on('error', () => r.destroy()));
}).listen(PORT + 100, '127.0.0.1');
const chrome = spawn(CHROME, ['--headless=new', '--remote-debugging-port=0', '--user-data-dir=' + TMP + '/chrome', '--no-first-run', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
process.on('exit', () => { chrome.kill(); game.kill(); }); // also after an error
const port = await new Promise((r) => { let t = ''; chrome.stderr.on('data', (d) => { t += d; const m = t.match(/ws:\/\/[^:]+:(\d+)/); if (m) r(m[1]); }); });
const tab = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((x) => x.type == 'page');
const ws = new WebSocket(tab.webSocketDebuggerUrl), calls = {}, frames = [];
await new Promise((r) => (ws.onopen = r));
let id = 0;
const cmd = (method, params = {}) => new Promise((r) => { calls[++id] = r; ws.send(JSON.stringify({ id, method, params })); });
ws.onmessage = (e) => {
  const m = JSON.parse(e.data);
  if (m.id) return calls[m.id]?.(m.result);
  if (m.method != 'Page.screencastFrame') return;
  const f = `${TMP}/${String(frames.length).padStart(5, '0')}.jpg`;
  fs.writeFileSync(f, Buffer.from(m.params.data, 'base64')); frames.push([f, m.params.metadata.timestamp]);
  cmd('Page.screencastFrameAck', { sessionId: m.params.sessionId });
};
const ev = async (expression) => { const r = await cmd('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }); if (r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description + '\n' + expression.slice(0, 200)); return r.result.value; };
const on = (name, code) => ev(`document.querySelector('[name=${name}]').contentWindow.eval(${JSON.stringify(code)})`); // run this in one of the game screens
const js = (f, ...a) => ev(`${f}(${a.map((x) => JSON.stringify(x ?? null)).join()})`);
const until = async (name, code) => { for (let i = 0; i < 300; i++) { try { if (await on(name, code)) return; } catch { /* still loading */ } await wait(200); } throw Error(name + ' never got to ' + code); };

await cmd('Page.enable'); await cmd('Page.setBypassCSP', { enabled: true });
await cmd('Emulation.setDeviceMetricsOverride', { width: 1280, height: 720, deviceScaleFactor: 1, mobile: false });
for (let i = 0; i < 60; i++) { try { await fetch(`http://127.0.0.1:${PORT}/`); break; } catch { await wait(250); } }
await cmd('Page.navigate', { url: `http://127.0.0.1:${PORT + 100}/stage` }); await wait(600);

const pane = async (name, prepare, [vw, vh] = [1280, 720], phone = false) => { await js('pane', name, vw, vh, phone); await until(name, "typeof Fun == 'object' && typeof Demo == 'object' && document.readyState == 'complete' && !!document.querySelector('#page h1')"); await on(name, INSIDE); if (prepare) await on(name, prepare); };
const SMALL = [900, 530], MOBILE = [390, 780];
const captions = []; let t0 = Date.now() / 1000;
const now = () => Date.now() / 1000 - t0, at = (s) => wait(Math.max(0, (t0 + s) * 1000 - Date.now()));
let up = null;
const cap = async (t, top) => { if (up) captions.push([now() - up[1], up[0]]); up = t ? [t.replace(/\*/g, ''), now()] : null; await js('cap', t, top); };
const card = async (h, sound) => { await cap(''); await js('card', h); if (sound) await ev(`heard.push(['${sound}', Date.now() / 1000])`); };
const put = (...a) => js('put', ...a), away = (...a) => js('away', ...a), look = (...a) => js('look', ...a), full = (n, z) => put(n, 0, 0, 1280, 720, '', z), loud = (n) => ev(`loud = '${n}'; 0`);
const TL = [56, 22, 570, 336], TR = [654, 22, 570, 336], BM = [355, 372, 570, 336], BL = [56, 372, 570, 336], BR = [654, 372, 570, 336];
const ding = () => ev("heard.push(['move', Date.now() / 1000])");
const pop = async (n, where, tag) => { await put(n, ...where, tag); await ding(); };
const noOver = "$('over').style.display = 'none'";
// a finished practice game with a review and a lesson (practice mode: fixed answers, no AI)
const REVIEW = `(async () => { await start(); $('name').value = 'You'; document.querySelector('#new').click();
  for (let i = 0; i < 300 && !/mate$|^error$/.test(s?.status); i++) { if (s?.status && !busy) (s.status == 'awaiting_answer' ? (document.querySelector('.opts button').click(), document.querySelector('[data-ans]')) : document.querySelector(s.status == 'awaiting_approval' ? '[data-ok="1"]' : '[data-r=clear]'))?.click(); await zz(120); }
  show(await api('/api/recap', { id: s.id, text: 'It learns from the training passengers and guesses who survived.' }));
  for (let i = 0; i < 60 && !s.result?.review; i++) await zz(200);
  const x = await api('/api/teach', { id: s.id }); Object.assign(x.lesson, { best_line: [{ piece: 'pawn', what: 'Ask what matters most.', why: 'Now the goal is clear.' }, { piece: 'bishop', what: 'Read the first passengers.', why: 'You see which facts you have.' }, { piece: 'rook', what: 'Write one simple rule.', why: 'It is easy to check.' }], ideas: [{ name: 'Test early', simply: 'Taste the soup before you serve it.' }] }); closeOver(); show(x); $('turn').style.minHeight = '480px';
  for (let i = 0; i < 40 && !$('turn').querySelector('.line'); i++) { await zz(200); if (i == 10) { turnKey = ''; draw(); } }
  $('turn').querySelector('.line').previousElementSibling.scrollIntoView({ block: 'start' }); })()`;
const END = `<h1>YOUR MOVE.</h1><div class="row">${QR}</div><p>Free and open source</p>`;

/* ---------- what each video needs, made ready before the recording starts ---------- */
if (KIND == 'gif') await pane('a', "jump('comeback', 0)");
if (KIND == 'promo') {
  await Promise.all([pane('a', "jump('win', 0)"), pane('play', "jump('win', 1)", SMALL), pane('watch', "jump('comeback', 3)", SMALL), pane('make', "jump('create', 1)", SMALL),
    pane('grade', `jump('win', 8).then(() => { ${noOver}; Layout.open('list'); })`, SMALL), pane('past', "jump('create', 18)", SMALL), pane('models', "jump('create', 4)", SMALL),
    pane('phone', "jump('win', 3)", MOBILE, true)]);
  await pane('teach', REVIEW, SMALL);
  await on('grade', "$('turn').style.display = 'none'"); await look('grade', '#side .group', 1.4); await look('teach', '#turn', 1.5); await look('models', '[data-rs="player"]', 1.4, .5);
}
if (KIND == 'howto') {
  await Promise.all([pane('setup', "setup()"), pane('start', "start().then(() => { $('name').value = ''; })", SMALL), pane('a', "jump('win', 0)"), pane('fix', "jump('comeback', 5)", SMALL), pane('stale', "jump('stalemate', 11)", SMALL),
    pane('past', "jump('create', 18)", SMALL), pane('looks', "jump('win', 3)", SMALL), pane('stop', "jump('win', 2).then(() => { $('stopnow').hidden = false; aimAt('#stopnow'); })", SMALL), pane('hint', "jump('win', 4).then(() => Layout.open('list'))", SMALL)]);
  await pane('teach', REVIEW, SMALL);
  await look('teach', '#turn', 1.5); await on('hint', "$('turn').style.display = 'none'"); await look('hint', '#side .group', 1.4); await look('stop', '#top', 1.5); await on('setup', "scrollTo(0, document.querySelector('#page details').closest('.card, section, li').getBoundingClientRect().top + scrollY - 190)");
}
if (KIND == 'create') {
  await Promise.all([pane('idea', "own()", SMALL), pane('rules', "jump('create', 1)", SMALL), pane('models', "jump('create', 4)", SMALL), pane('a', "jump('create', 8)"), pane('plan', "jump('create', 6)", SMALL),
    pane('learn', "jump('create', 17)", SMALL), pane('past', "jump('create', 18)", SMALL), pane('done', "jump('create', 20).then(async () => { await zz(700); closeOver(); const b = [...$('turn').querySelectorAll('button')].find((x) => /Download the changes/.test(x.textContent)); b.classList.add('aim'); b.scrollIntoView({ block: 'center' }); })", SMALL)]);
  await look('models', '[data-rs="player"]', 1.4, .5); await look('rules', '[data-ask_first="rook"]', 1.3, .5); await look('done', '#turn', 1.4);
}
if (PHONE) {
  await pane('b', "jump('win', 0)", MOBILE, true); // the first one fills the store, so that the others start at once
  await Promise.all([pane('a', '', MOBILE, true), pane('c', "jump('win', 3).then(() => Layout.open('code'))", MOBILE, true), pane('d', "jump('win', 7)", MOBILE, true),
    pane('k', "setup().then(() => { const x = document.querySelector('[data-key]').closest('details'); x.open = true; x.scrollIntoView({ block: 'start' }); scrollBy(0, -90); document.querySelectorAll('#page p.dim').forEach((p) => (p.innerHTML = p.innerHTML.replace(/This page forgets.*?password manager\\./, 'The key is stored only in this app on this device.'))); })", MOBILE, true), // as in the app
    pane('l', "jump('win', 5).then(() => Layout.open('list'))", MOBILE, true)]);
}
const first = { gif: 'a', promo: 'a', howto: 'a', create: 'a', phone: 'b' }[KIND];
await ev(`$('defs').innerHTML = ${JSON.stringify(await on(first, "[...document.querySelectorAll('svg')].filter((x) => x.querySelector('symbol')).map((x) => x.outerHTML).join('')"))}`);
await ev(`(() => { const c = document.createElement('style'); c.textContent = ${JSON.stringify(await on(first, "[...document.styleSheets].flatMap((x) => [...x.cssRules]).map((r) => r.cssText).filter((t) => /^(:root|\\.pc|\\.king|svg\\.pc)/.test(t)).join('\\n')"))}; document.head.prepend(c); })()`);
await wait(800);

/* ---------- the videos ---------- */
await ev("$('card').innerHTML = ''; heard.length = 0; 0");
await cmd('Page.startScreencast', { format: 'jpeg', quality: 88, everyNthFrame: 1 });
t0 = Date.now() / 1000;
if (KIND == 'gif') {
  await full('a'); await js('card', '');
  for (const s of [1.2, 3.2, 5.2, 7.2, 9.2, 10.4, 12.4, 14.4, 16.4, 18.4, 19.6]) { await at(s); await on('a', 'next()'); }
  await at(23.5);
} else if (KIND == 'promo') { // 34 seconds, cut to the music: 120 beats a minute
  await card('PARTY<h1>AI-CHESS</h1><p>The coding game where you call the shots</p>');
  await at(3); await full('a'); await js('card', ''); await cap('THE KING IS *MISSING*');
  await at(4); await loud('a'); await on('a', 'next()');
  await at(6); await cap(''); await away(); await loud(''); await pop('play', TL, '*PLAY* IT');
  await at(7); await pop('watch', TR, '*WATCH* IT'); await at(8); await pop('make', BM, '*CREATE* YOUR OWN');
  await on('play', 'next()'); await at(9); await on('watch', 'next()'); await at(9.6); await on('play', 'next()'); await on('make', 'next()'); await at(10.6); await on('watch', 'next()');
  await at(12); await away('play', 'watch', 'make'); await look('a', '#turn', 1.45); await full('a'); await loud('a'); await cap('*ANSWER* THE PAWN'); await on('a', "aimAt('#turn [data-opt]')");
  await at(14); await look('a', '#side .group', 1.35); await on('a', 'next(2)'); await cap('WATCH IT *CODE*');
  await at(16); await on('a', 'next()'); await look('a', '#turn', 1.45); await on('a', "aimAt('#turn [data-ok=\"1\"]')"); await cap('*YOU* DECIDE');
  await at(18); await look('a', '', 1); await on('a', 'next(3)'); await cap('');
  await at(18.6); await on('a', 'next()'); await at(19.2); await cap('*CHECKMATE!*');
  await at(22); await cap(''); await away('a'); await loud(''); await pop('grade', TL, 'A *GRADE* FOR EVERY MOVE');
  await at(23); await pop('teach', TR, 'A *TEACHER* FOR EVERY GAME'); await at(24); await pop('models', BL, '*ANY* AI MODEL'); await at(25); await pop('past', BR, '*REVIEW* PAST GAMES');
  await at(28); await away(); await on('a', `closeOver(); jump('win', 3)`); await look('a', '', 1); await put('a', 90, 80, 850, 478); await at(28.4); await put('phone', 930, 50, 270, 530, '', 6); await ding(); await cap('PLAY *ANYWHERE*'); await js('chips', ['Mac', 'Windows', 'Linux', 'Android']);
  await at(31); await js('chips', []); await card(`PARTY<h1>YOUR MOVE.</h1><p>Free and open source</p><code>github.com/tarakramr99-rgb/AI-chess</code>`, 'win');
  await at(35);
} else if (KIND == 'howto') {
  await card('PARTY<h1>HOW TO PLAY</h1><p>In one minute</p>');
  await at(2.6); await card(`<h2>1. Get it</h2><div class="row">${QR}<div class="steps"><div><b>Mac:</b> open the .dmg. First start: Privacy &amp; Security &gt; Open Anyway</div><div><b>Windows, Linux:</b> do the short setup in the README, then open the start file</div><div><b>Android:</b> open the .apk</div></div></div>`, 'move');
  await at(9); await full('setup'); await js('card', ''); await cap('2. CONNECT YOUR *AI*');
  await at(10); await js('chips', ['Claude Code', 'Codex', 'API key', 'Your own model']);
  await at(14); await js('chips', []); await cap(''); await away(); await pop('start', [240, 60, 800, 472]); await cap('3. PRESS *START*'); await on('start', "text('name', 'Ann')"); await at(15.6); await on('start', "aimAt('#new')");
  await at(17); await away(); await full('a'); await loud('a'); await cap('CLIMB TO *100%* TO FIND THE KING'); await at(18); await look('a', '#board', 1.12, .42);
  await at(20.4); await on('a', 'next()'); await look('a', '#turn', 1.45); await cap('A PAWN ASKS. *YOU ANSWER.*'); await at(22); await on('a', "aimAt('#turn [data-opt]')");
  await at(23.4); await on('a', 'next()'); await look('a', '', 1); await at(24.4); await on('a', 'next()'); await look('a', '#side .group', 1.35); await cap('THE ROOK *WRITES CODE*');
  await at(26.6); await look('a', '#turn', 1.45); await on('a', "aimAt('#turn [data-r=clear]')"); await cap('IS IT CLEAR? *YOU JUDGE.*');
  await at(29.4); await on('a', 'next()'); await on('a', "aimAt('#turn [data-ok=\"1\"]')"); await cap('NOTHING RUNS WITHOUT *YOUR OK*');
  await at(32.4); await look('a', '', 1); await on('a', 'next(3)'); await cap('THE *FINAL RUN*...'); await at(33.8); await on('a', 'next()'); await at(34.4); await cap('*KING FOUND!*');
  await at(37); await cap(''); await away(); await loud('fix'); await put('fix', 24, 160, 606, 400, 'NO KING? *3 REPAIRS*'); await at(37.8); await on('fix', 'next()'); await at(39); await on('fix', 'next()'); await at(39.8); await on('fix', 'next()');
  await at(40.4); await loud('stale'); await put('stale', 650, 160, 606, 400, 'NONE LEFT? *STALEMATE*'); await at(41); await on('stale', 'next()');
  await at(43.6); await away(); await loud(''); await pop('hint', TL, 'EVERY MOVE GETS A *GRADE*'); await at(44.8); await pop('teach', TR, 'A *TEACHER* EXPLAINS IT'); await at(46); await pop('past', BM, '*REVIEW* IT ANY TIME');
  await at(49); await away(); await pop('stop', [24, 160, 606, 400], 'STUCK? *END OR RESTART*'); await at(50.2); await pop('looks', [650, 160, 606, 400], 'CHOOSE YOUR *LAYOUT*'); for (const [s, k] of [[51, 'a'], [52, 'c'], [53, 'b']]) { await at(s); await on('looks', `document.querySelector('[data-look=${k}]').click()`); }
  await at(54); await away(); await card('<h2>Good to know</h2><div class="steps"><div>AI services <b>bill you</b> themselves: set a limit</div><div>Never type <b>passwords</b> into a game</div><div>AI makes mistakes: <b>check</b> its code</div></div>', 'move');
  await at(59.4); await card(END, 'win');
  await at(62.4);
} else if (KIND == 'create') {
  await card('PARTY<h1>HOW TO CREATE</h1><p>Your code, your rules, your AI</p>');
  await at(2.8); await js('card', ''); await pop('idea', [240, 40, 800, 472]); await cap('1. SAY WHAT YOU *WANT*'); await look('idea', '#wish', 1.3, .4); await on('idea', "text('wish', 'The total is wrong when I buy more than one. Please fix it.')");
  await at(6.6); await cap(''); await away(); await pop('rules', TL, '*RULES* FOR EVERY PIECE'); await at(7.8); await pop('models', TR, '*ANY* MODEL, ANY ROLE'); await at(9); await pop('plan', BM, 'AN AI PLANS THE *GOAL*');
  await at(12.6); await away(); await full('a'); await cap('YOUR TESTS *FAIL*. GOOD START!'); await look('a', '#page', 1.15);
  await at(15.6); await loud('a'); await on('a', 'next()'); await look('a', '#turn', 1.45); await cap('2. *PLAY* YOUR PROJECT');
  await at(18.2); await on('a', 'next()'); await on('a', "aimAt('#turn [data-ok=\"1\"]')"); await cap('YOUR RULE: THE ROOK *ASKS FIRST*');
  await at(21.4); await on('a', 'next()'); await look('a', '#side .group', 1.35); await cap('GREEN IS *NEW CODE*');
  await at(23.8); await on('a', 'next(2)'); await cap('THE QUEEN *TESTS* IT');
  await at(26); await on('a', 'next()'); await look('a', '#turn', 1.45); await cap('GOAL REACHED? *YOU TICK IT*');
  await at(28.8); await look('a', '', 1); await on('a', 'next()'); await at(29.4); await cap('*FIXED!*');
  await at(32); await cap(''); await away(); await loud(''); await pop('done', TL, '*DOWNLOAD* THE CHANGES'); await at(33.2); await pop('past', TR, '*REVIEW* EVERY MOVE'); await at(34.4); await pop('learn', BM, 'THE ENGINE *LEARNS*');
  await at(38); await away(); await card(`<h2>Try it yourself</h2><div class="row">${QR}<div class="steps"><div>Press <b>Create</b> in the game</div><div>Use your own folder, or <b>examples/shopping-list</b></div><div>White works on a <b>copy</b>: your files stay safe</div></div></div>`, 'win');
  await at(43);
} else if (PHONE) {
  const one = [120, 22, 330, 676], two = [475, 22, 330, 676], three = [830, 22, 330, 676];
  await card('PARTY<h1>ON ANDROID</h1><p>The whole game in your pocket</p>');
  await at(2.8); await card(`<h2>1. Install</h2><div class="row">${QR}<div class="steps"><div><b>Scan</b> the code</div><div>Open the <b>.apk</b> file</div><div>Allow the installation</div></div></div>`, 'move');
  await at(7); await js('card', ''); await pop('a', one, '*TRY* IT FREE'); await on('a', "document.querySelector('[data-practice]').scrollIntoView({ block: 'center', behavior: 'smooth' }); aimAt('[data-practice]')");
  await at(8.4); await pop('b', two, '*ANSWER*'); await loud('b'); await on('b', 'next()'); await at(9); await on('b', "scrollTo({ top: 330, behavior: 'smooth' }); aimAt('#turn [data-opt]')");
  await at(9.8); await loud(''); await pop('c', three, 'SEE THE *CODE*');
  await at(13); await away(); await pop('l', one, 'EVERY MOVE *GRADED*'); await at(14.2); await pop('d', two, 'FIND THE *KING*'); await loud('d'); await at(15); await on('d', 'next()'); await at(16.2); await loud('');
  await pop('k', three, 'PASTE A *KEY*');
  await at(20); await away(); await card('<h2>Good to know</h2><div class="steps"><div>Practice is <b>free</b> and stays on your phone</div><div>Real games need your own <b>AI key</b></div><div>What you type goes to <b>that AI service</b></div></div>', 'move');
  await at(25); await card(END, 'win');
  await at(28);
}
await cap('');
const end = Date.now() / 1000;
await cmd('Page.stopScreencast');
// a still picture with a play button, for the README
if (KIND != 'gif') {
  await js('card', { promo: 'PARTY<h1>▶ Trailer</h1><p>35 seconds, with sound</p>', howto: 'PARTY<h1>▶ How to play</h1><p>1 minute</p>', create: 'PARTY<h1>▶ How to create</h1><p>45 seconds</p>', phone: 'PARTY<h1>▶ On Android</h1><p>30 seconds</p>' }[KIND], true); await wait(400);
  fs.writeFileSync(path.join(ROOT, 'docs', KIND + '.jpg'), Buffer.from((await cmd('Page.captureScreenshot', { format: 'jpeg', quality: 80 })).data, 'base64'));
}
const heard = (await ev('heard')).map(([n, t]) => [n, t - t0]);

// the sound track: the jingle, and every sound of the game at its moment
const wav = await ev(`(async () => {
  const seconds = ${end - t0}, ctx = new OfflineAudioContext(1, Math.ceil(seconds * 32000), 32000); let now = 0;
  const fake = new Proxy(ctx, { get: (o, k) => k == 'currentTime' ? now : k == 'state' ? 'running' : typeof o[k] == 'function' ? o[k].bind(o) : o[k] });
  const F = ((window) => { ${fs.readFileSync(ROOT + '/web/fun.js', 'utf8')}; return Fun; })({ AudioContext: function () { return fake; } });
  for (const [n, t] of ${JSON.stringify(heard)}) { now = Math.max(0, t); F.play(n); }
  const music = ctx.createGain(); music.connect(ctx.destination); music.gain.setValueAtTime(${KIND == 'promo' ? .8 : .5}, 0); music.gain.setValueAtTime(${KIND == 'promo' ? .8 : .5}, seconds - 1); music.gain.linearRampToValueAtTime(0, seconds);
  const note = (f, t, len, vol, type) => { if (t + len > seconds) return; const o = ctx.createOscillator(), g = ctx.createGain(); o.type = type; o.frequency.value = f; g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(vol, t + .012); g.gain.exponentialRampToValueAtTime(.0005, t + len); o.connect(g).connect(music); o.start(t); o.stop(t + len); };
  const hz = (n) => 440 * 2 ** ((n - 69) / 12), hiss = ctx.createBuffer(1, 32000, 32000), h = hiss.getChannelData(0); for (let i = 0; i < h.length; i++) h[i] = Math.random() * 2 - 1;
  const noise = (t, len, vol, f, type = 'highpass', to = f) => { if (t + len > seconds) return; const x = ctx.createBufferSource(), q = ctx.createBiquadFilter(), g = ctx.createGain(); x.buffer = hiss; x.loop = true; q.type = type; q.frequency.setValueAtTime(f, t); q.frequency.exponentialRampToValueAtTime(to, t + len); g.gain.setValueAtTime(to > f ? .001 : vol, t); g.gain.exponentialRampToValueAtTime(to > f ? vol : .001, t + len); x.connect(q).connect(g).connect(music); x.start(t); x.stop(t + len); };
  const kick = (t) => { if (t + .3 > seconds) return; const o = ctx.createOscillator(), g = ctx.createGain(); o.frequency.setValueAtTime(150, t); o.frequency.exponentialRampToValueAtTime(42, t + .13); g.gain.setValueAtTime(.55, t); g.gain.exponentialRampToValueAtTime(.001, t + .28); o.connect(g).connect(music); o.start(t); o.stop(t + .3); };
  const roots = [48, 55, 57, 53], third = [4, 4, 3, 4], hook = [[0, 76], [.5, 79], [1, 84], [2, 83], [2.5, 79], [3, 74], [4, 76], [4.5, 79], [5, 83], [6, 81], [7, 79], [8, 72], [8.5, 76], [9, 81], [10, 79], [10.5, 76], [11, 74], [12, 77], [12.5, 81], [13, 84], [14, 83], [14.5, 81], [15, 79]];
  const final = Math.floor((seconds - 2.2) / 2); // the last bar is one long chord
  for (let bar = 0; bar < final; bar++) { const T = bar * 2, k = bar % 4, r = roots[k], quiet = bar < 1 || bar % 12 == 11;
    for (const n of [r + 12, r + 12 + third[k], r + 19]) { note(hz(n), T, quiet ? 1.9 : .35, .045, 'triangle'); if (!quiet) for (const x of [.75, 1.5]) note(hz(n), T + x, .3, .04, 'triangle'); }
    for (let e = 0; e < 8; e++) if (!quiet) { note(hz(r - 12 + (e % 4 == 3 ? 12 : 0)), T + e * .25, .22, .15, 'triangle'); noise(T + e * .25, .05, e % 2 ? .07 : .035, 7000); }
    if (quiet) { kick(T); noise(T, 1.9, .12, 300, 'bandpass', 6000); } else { for (const x of [0, .5, 1, 1.5]) kick(T + x); for (const x of [.5, 1.5]) noise(T + x, .16, .2, 1400); }
  }
  for (let from = 2; from < final * 2; from += 8) for (const [b, n] of hook) { const t = from + b * .5; if (t >= final * 2 || Math.floor(t / 2) % 12 == 11) continue; note(hz(n), t, .42, .075, 'square'); note(hz(n + 12), t, .3, .03, 'sine'); }
  [60, 64, 67, 72, 76, 79].forEach((n, i) => note(hz(n), .15 + i * .1, 1.2, .08, 'triangle')); for (const n of [48, 60, 64, 67, 72]) note(hz(n), final * 2, 2, .1, 'triangle'); noise(final * 2, 1.4, .16, 3000);
  const d = (await ctx.startRendering()).getChannelData(0); let top = 0; for (const x of d) top = Math.max(top, Math.abs(x));
  const p = new Int16Array(d.length); for (let i = 0; i < d.length; i++) p[i] = d[i] / Math.max(1, top) * 32000;
  const u = new Uint8Array(p.buffer); let out = ''; for (let i = 0; i < u.length; i += 32768) out += String.fromCharCode(...u.subarray(i, i + 32768)); return btoa(out);
})()`);
fs.writeFileSync(TMP + '/sound.raw', Buffer.from(wav, 'base64'));
ws.close(); chrome.kill(); game.kill(); stage.close();
const used = frames.map(([f, t]) => [f, Math.max(0, t - t0)]);
fs.writeFileSync(TMP + '/list.txt', used.map(([f, t], i) => `file '${f}'\nduration ${Math.max(.001, (used[i + 1]?.[1] ?? end - t0) - (i ? t : 0)).toFixed(4)}`).join('\n') + `\nfile '${used.at(-1)[0]}'\n`);
const out = KIND == 'gif' ? TMP + '/gif.mp4' : path.join(ROOT, 'docs', KIND + '.mp4'), ff = (...a) => execFileSync('ffmpeg', ['-loglevel', 'error', '-y', ...a]);
ff('-f', 'concat', '-safe', '0', '-i', TMP + '/list.txt', '-f', 's16le', '-ar', '32000', '-ac', '1', '-i', TMP + '/sound.raw', '-vf', 'fps=30,format=yuv420p', '-c:v', 'libx264', '-preset', 'slow', '-crf', '26', '-af', `loudnorm=I=${KIND == 'promo' ? -15 : -18}:TP=-1.5`, '-c:a', 'aac', '-ar', '44100', '-b:a', '128k', '-shortest', '-movflags', '+faststart', out);
if (KIND == 'gif') ff('-ss', '0.4', '-i', out, '-vf', 'fps=6,scale=800:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=80[p];[b][p]paletteuse=dither=none:diff_mode=rectangle', path.join(ROOT, 'docs', 'demo.gif'));
const mb = (fs.statSync(KIND == 'gif' ? path.join(ROOT, 'docs', 'demo.gif') : out).size / 1e6).toFixed(1);
await wait(500);
fs.rmSync(TMP, { recursive: true, force: true, maxRetries: 5 });
for (const [s, t] of captions) { const need = .7 + .05 * t.length; if (s < need) console.log('TOO SHORT', s.toFixed(1), 'of', need.toFixed(1), t); }
console.log(KIND, (end - t0).toFixed(1) + ' s,', captions.length, 'captions,', heard.length, 'sounds,', frames.length, 'pictures,', mb + ' MB');
process.exit();
