// Record the four videos and the animated picture for the README:  node tools/make_video.mjs [promo|howto|phone|create|gif]   (phone needs python3 phone/build.py first)
// Needs Chrome and ffmpeg. Everything seen is the real page; music and sounds are made here, so nothing needs a licence.
import { spawn, execFileSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const ROOT = path.join(path.dirname(new URL(import.meta.url).pathname), '..'), KIND = process.argv[2] || 'promo';
const TMP = fs.mkdtempSync(path.join(os.tmpdir(), 'aichess-video-')), PORT = { promo: 8871, howto: 8872, phone: 8873, gif: 8874, create: 8875 }[KIND], PHONE = KIND == 'phone';
const CHROME = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const game = spawn('python3', PHONE ? ['-m', 'http.server', PORT, '--bind', '127.0.0.1'] : ['play.py', '--mock', '--no-browser', '--port', PORT], { cwd: PHONE ? ROOT + '/dist/phone' : ROOT, stdio: 'ignore', env: { ...process.env, AICHESS_DATA: TMP + '/data', AICHESS_CONFIG: TMP + '/settings.json' } });
const chrome = spawn(CHROME, ['--headless=new', ...(PHONE ? ['--force-device-scale-factor=2'] : []), '--remote-debugging-port=0', '--user-data-dir=' + TMP + '/chrome', '--no-first-run', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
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
const ev = async (expression) => { const r = await cmd('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }); if (r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description); return r.result.value; };

await cmd('Page.enable'); await cmd('Page.setBypassCSP', { enabled: true }); // for the pictures inside the trailer
await cmd('Emulation.setDeviceMetricsOverride', PHONE ? { width: 400, height: 800, deviceScaleFactor: 0, mobile: true } : { width: 1280, height: 720, deviceScaleFactor: 1, mobile: false });
for (let i = 0; i < 40; i++) { try { await fetch(`http://localhost:${PORT}/`); break; } catch { await wait(250); } }
await cmd('Page.navigate', { url: `http://localhost:${PORT}/` });
await wait(1000);
if (PHONE) { for (let i = 0; i < 100 && !(await ev("!!document.querySelector('[data-practice]')")); i++) await wait(200); }
for (let i = 0; i < 100 && !(await ev("typeof Fun == 'object' && typeof Demo == 'object' && !!document.querySelector('#page h1')")); i++) await wait(200);
// How long a text must stay: a moment to notice it, then about 13 letters a second. Every caption and card keeps to this.
const read = (html) => Math.min(20000, 1000 + 75 * html.replace(/<svg.*?<\/svg>/gs, '').replace(/<[^>]+>/g, ' ').replace(/PARTY/g, '').replace(/\s+/g, ' ').trim().length);
const TIPS = { awaiting_answer: 'Answer in your own words, or pick an option.', awaiting_rating: 'After every move: Clear, Explain it more simply, or Not what I wanted.',
  awaiting_approval: 'Nothing runs without your OK.', thinking: 'The final run: is the king there?', checkmate: 'Now explain the program in your own words and get your Elo.' };
// a stage for title cards on top of the real page, a list of every sound, and faster demo games
await ev(`(() => {
  window.heard = []; const play = Fun.play; Fun.play = (n) => window.mute || heard.push([n, Date.now() / 1000]);
  const real = window.fetch; window.fetch = async (u, o) => { const r = await real(u, o); if (!String(u).endsWith('demo.json')) return r;
    const j = await r.json(); const tips = ${JSON.stringify(KIND == 'howto' ? TIPS : {})};
    for (const g of Object.values(j)) { const told = {}; for (const f of g.frames) { if (!f.state || g.api) { f.ms = Math.max(3200, 1300 + 75 * f.say.length + (f.press ? 900 : 0)); continue; } const k = f.state.status, tip = f.state.moves.length && !told[k] && tips[k] || ''; if (tip) told[k] = 1; f.ms = Math.max(1500, f.ms * ${KIND == 'gif' ? .56 : .75}, ${KIND == 'gif' ? '300 + 42' : '900 + 70'} * (f.say.length + tip.length) + (f.press ? 500 : 0)); } } return new Response(JSON.stringify(j)); };
  const c = document.createElement('style'); c.textContent = \`
    #demobar{display:none!important}#caption.float{bottom:26px;font-size:20px;padding:12px 20px}.path{font-size:0!important}.path::after{content:'~/AI-chess/data';font-size:14px}#card{position:fixed;inset:0;z-index:99;background:radial-gradient(circle at 50% 35%,#3b3833,#1e1c1a);display:grid;place-content:center;justify-items:center;text-align:center;gap:18px;transition:opacity .45s;padding:40px}
    #card.off{opacity:0;pointer-events:none}#card h1{font-size:62px;line-height:1.1}#card h2{font-size:42px;max-width:21em;line-height:1.25}#card p{font-size:26px;color:#cfcac2;max-width:34em;line-height:1.45}#card b{color:#f0c04a}
    #card .num{background:#5d8f33;color:#fff;border-radius:50%;width:64px;height:64px;display:grid;place-items:center;font-size:32px;font-weight:800}
    #card code{font:24px ui-monospace,Menlo,monospace;background:#0009;padding:10px 18px;border-radius:8px;color:#a5d46f}
    #card .party{display:flex;gap:6px}#card .party svg{width:96px;height:96px;animation:hop .5s both cubic-bezier(.2,1.5,.4,1)}@keyframes hop{from{transform:translateY(70px);opacity:0}}
    #card .one{display:flex;align-items:center;gap:18px}#card .three{display:grid;grid-template-columns:repeat(3,390px);gap:16px;text-align:left}#card .three>div,#card .droid{background:#2b2825;border-radius:14px;padding:18px 20px}#card .three>div{border-top:5px solid #5d8f33}#card h3{font-size:28px;margin-bottom:8px}#card .three p,#card .droid p{font-size:20px;line-height:1.4;margin:8px 0 4px}html::-webkit-scrollbar{display:none}#card .three code{display:block;font-size:14px;padding:8px 10px;white-space:nowrap}#card .droid{display:flex;align-items:center;gap:22px;width:1202px;text-align:left;border-left:5px solid #f0c04a;padding:12px 20px}#card .droid h3{margin:0}#card .droid p{margin:0;max-width:none}
    .gbar .aim,#tabs .aim,#board.aim,#bar.aim{outline-offset:-4px!important}
    .quiet #caption{display:none!important}
    #card .qr{width:300px;height:300px;border-radius:16px}#card .party~.qr{width:260px;height:260px}#sub{position:fixed;left:50%;bottom:26px;translate:-50% 0;z-index:98;background:#15130ff2;color:#fff;font-size:24px;font-weight:600;border-radius:12px;padding:12px 24px;text-align:center;max-width:1000px;transition:opacity .3s}#sub:empty{opacity:0}
    .aim{outline:4px solid #f0c04a!important;outline-offset:4px;border-radius:7px}${PHONE ? '#card .qr,#card .party~.qr{width:230px;height:230px}#card{padding:22px}#card h1{font-size:38px}#card h2{font-size:28px}#card p{font-size:19px}#card code{font-size:14px;padding:8px 10px}#card .party svg{width:52px;height:52px}#sub{font-size:16px;bottom:74px;width:340px;padding:10px 14px}' : ''}\`;
  document.head.append(c);
  const card = document.createElement('div'); card.id = 'card'; const sub = document.createElement('div'); sub.id = 'sub'; document.body.append(card, sub);
  window.party = () => '<div class="party">' + ['pawn', 'knight', 'bishop', 'rook', 'queen', 'king'].map((p, i) => icon(p).replace('<svg', '<svg style="animation-delay:' + i * .12 + 's"')).join('') + '</div>';
})()`);
let caption = '', since = 0; const kept = [];
const say = async (t) => { // the last caption stays until it could be read
  if (caption) { await wait(Math.max(0, since + read(caption) - Date.now())); kept.push([(Date.now() - since) / 1000, read(caption) / 1000, caption]); }
  await ev(`$('sub').textContent = ${JSON.stringify(t)}`); caption = t; since = Date.now();
};
const card = async (html, ms, sound) => { await say(''); await ev(`$('card').innerHTML = ${JSON.stringify(html)}.replace('PARTY', party()); $('card').className = ''; $('sub').textContent = ''; ${sound ? `Fun.play('${sound}')` : ''}`); await wait(Math.max(ms, read(html))); };
const clear = () => ev("$('card').className = 'off'");
const settle = async () => { if (caption) await wait(Math.max(0, since + read(caption) - Date.now())); }; // the picture stays until its caption could be read
const click = async (sel, ms = 900) => { await settle(); await ev(`document.querySelector(${JSON.stringify(sel)}).classList.add('aim')`); await wait(ms); await ev(`(() => { const x = document.querySelector(${JSON.stringify(sel)}); x.classList.remove('aim'); x.click(); })()`); await wait(400); };
const type = async (sel, text) => { for (let i = 1; i <= text.length; i++) { await ev(`$('${sel}').value = ${JSON.stringify(text.slice(0, i))}`); await wait(45); } };
const demo = async (kind, until, more = 0) => { await ev(`Demo.play('${kind}')`); await clear(); while (!(await ev(until))) await wait(120); await wait(more); };
const QR = fs.readFileSync(ROOT + '/docs/qr.svg', 'utf8').replace('<svg', '<svg class="qr"'); // the newest release
// A walk around the real screen: each part is framed while its caption is up.
const show = async (sel, text, act = '') => { await say(''); await ev(`document.querySelectorAll('.aim').forEach((x) => x.classList.remove('aim')); ${act}; document.querySelector(${JSON.stringify(sel)})?.classList.add('aim'); 0`); await say(text); };
const tour = async () => {
  const tab = (p, q = `[data-pane=${p}]`) => PHONE ? `Layout.open('${p}'); scrollTo(0, 0)` : `Layout.open('${p}')`;
  await ev("document.body.classList.add('quiet')"); await hold('win', 3); await clear(); await wait(700);
  await show('#board', 'The board is the progress: 0% at the bottom, 100% and the king at the top.');
  await show('#bar', 'The bar is the score you share with the AI.');
  await show('#turn', 'Here you answer, judge a move and decide what runs.', PHONE ? "scrollTo({ top: 420, behavior: 'smooth' })" : '');
  await show('#turn select', 'You can also choose which piece moves next.');
  const at = (p) => PHONE ? `#tabs [data-tab*=${p}]` : `[data-pane=${p}]`;
  await show(at('code'), 'Code: what the AI has written. New lines are green.', tab('code'));
  await show(PHONE ? '[data-pane=term]' : at('term'), 'Terminal: what has really run.', tab('term'));
  await show(at('list'), 'Moves: every step with its grade. Tap one to look back.', tab('list'));
  await show(PHONE ? '[data-pane=eng]' : at('eng'), 'Engine: how the game is going, and hints for the next move.', tab('eng'));
  await show('#looks', 'Choose the layout you like.', PHONE ? "Layout.tab('play'); scrollTo(0, 0)" : ''); await wait(300);
  for (const k of ['a', 'c', 'b']) { await ev(`document.querySelector('[data-look=${k}]').click(); $('looks').classList.add('aim')`); await wait(1300); }
  if (!PHONE) { await show('.split.v', 'Drag a border to make a panel bigger. The arrow folds it.'); await ev("(async () => { const x = document.querySelector('.split.v'), y = 400; let v = x.getBoundingClientRect().left; const go = (n, c) => { const e = new PointerEvent(n, { bubbles: true, clientX: c, clientY: y, pointerId: 1 }); x.dispatchEvent(e); }; x.setPointerCapture = () => {}; go('pointerdown', v); for (let i = 0; i < 24; i++) { v += i < 12 ? -12 : 12; go('pointermove', v); await new Promise((r) => setTimeout(r, 50)); } go('pointerup', v); x.dispatchEvent(new MouseEvent('dblclick', { bubbles: true })); })()"); }
  await show('#sound', 'Sound on or off.');
  await show('#stopnow', PHONE ? 'Stuck? Tap End to stop or restart at once, even if the AI hangs.' : 'Stuck? End or restart works at once, even if the AI hangs.', "$('stopnow').hidden = false");
  await show('#top nav [data-go=rules]', 'How to play: the rules with pictures.', "Layout.open('code'); Demo.stop(); rules()"); await ev("scrollTo({ top: 520, behavior: 'smooth' })"); await wait(900);
  await show('#top nav [data-go=privacy]', 'Privacy: what stays with you, and what goes to the AI service.', 'scrollTo(0, 0); privacy()');
  await show('#navsetup', 'Setup: your AI, your keys, your folder, and whether you share games.', "scrollTo(0, 0); $('navsetup').click()"); await wait(500);
  await say(''); await ev("document.querySelectorAll('.aim').forEach((x) => x.classList.remove('aim')); document.body.classList.remove('quiet')");
};
const over = "!$('over').hidden";
const hold = (kind, n) => ev(`(async () => { window.mute = true; await Demo.play('${kind}'); Demo.press('pause'); for (let i = 0; i < ${n}; i++) Demo.press('skip'); window.mute = false; })()`);
if (KIND == 'promo' || KIND == 'howto') {
  // a finished practice game with a review and a lesson (practice mode: fixed answers, no AI)
  await ev(`(async () => { window.mute = true; await start(); $('name').value = 'You'; document.querySelector('#new').click(); })()`);
  for (let i = 0; i < 200; i++) {
    const st = await ev('s?.status'); if (/mate$|^error$/.test(st)) break;
    if (st && !(await ev('busy'))) await ev(st == 'awaiting_answer' ? "document.querySelector('.opts button').click(); document.querySelector('[data-ans]').click()" : `document.querySelector('${st == 'awaiting_approval' ? '[data-ok="1"]' : '[data-r=clear]'}')?.click()`);
    await wait(120);
  }
  await ev("api('/api/recap', { id: s.id, text: 'It learns from the training passengers and guesses who survived.' }).then(show)");
  for (let i = 0; i < 60 && !(await ev('!!s.result?.review')); i++) await wait(200);
  await ev("api('/api/teach', { id: s.id }).then((x) => { window.done = x; Object.assign(x.lesson, { best_line: [{ piece: 'pawn', what: 'Ask what matters most.', why: 'Now the goal is clear.' }, { piece: 'bishop', what: 'Read the first passengers.', why: 'You see which facts you have.' }, { piece: 'rook', what: 'Write one simple rule.', why: 'It is easy to check.' }, { piece: 'queen', what: 'Run it once.', why: 'You find mistakes early.' }, { piece: 'king', what: 'Final run.', why: 'Every check passes.' }], ideas: [{ name: 'Test early', simply: 'Taste the soup before you serve it.' }] }); show(x); })");
  await ev("$('page').hidden = false; delete localStorage.game; delete localStorage.name; start().then(() => { heard.length = 0; window.mute = false; })"); await wait(300);
}
if (KIND == 'promo') { // the big words, the camera, the cuts, and what the scenes need
  await ev(`(() => { document.querySelectorAll('#looks').forEach((x) => (x.style.visibility = 'hidden'));
    const c = document.createElement('style'); c.textContent = \`body{overflow:hidden}#top{position:relative;z-index:50}.elo2{display:grid;justify-items:center;margin-top:-150px}.elo2 strong{font-size:190px;line-height:1;font-weight:900;color:#fff}.elo2 span{font-size:36px;font-weight:800;color:#f7c948}#caption{display:none!important}#game,#page{transition:transform .9s cubic-bezier(.2,.8,.2,1);transform-origin:0 0}
    #big{position:fixed;inset:auto 0 0;z-index:101;padding:120px 40px 34px;text-align:center;background:linear-gradient(#0000,#000d 55%);pointer-events:none}#big.none{opacity:0}
    #big div{font-size:92px;line-height:1;font-weight:900;letter-spacing:-2px;color:#fff;-webkit-text-stroke:10px #17150f;paint-order:stroke fill}#big span{display:inline-block;margin:0 12px;animation:slam .38s both cubic-bezier(.2,1.6,.4,1)}#big .hot{color:#f7c948;transform-origin:50% 80%}#big p{font-size:30px;font-weight:700;color:#fff;margin-top:14px;animation:rise .4s .55s both}
    @keyframes slam{from{transform:scale(2.6) rotate(-6deg);opacity:0}}@keyframes rise{from{transform:translateY(24px);opacity:0}}
    #title{position:fixed;inset:0;z-index:100;display:grid;place-content:center;justify-items:center;gap:16px;text-align:center;background:repeating-conic-gradient(from 0deg at 50% 44%,#35512255 0 12deg,#0000 0 24deg),radial-gradient(#4a5b36,#1b1d15)}#title:empty{display:none}#title h1{font-size:128px;font-weight:900;letter-spacing:-4px;line-height:1;color:#fff;animation:slam .5s .9s both cubic-bezier(.2,1.6,.4,1)}#title p{font-size:34px;font-weight:700;color:#f7c948;animation:rise .5s 1.5s both}#title code{font:26px ui-monospace,Menlo,monospace;color:#fff;animation:rise .5s 2s both}
    #title .party{display:flex;gap:8px}#title .party svg{width:130px;height:130px;animation:hop .5s both cubic-bezier(.2,1.5,.4,1)}.both{position:relative;width:1000px;height:560px;margin-top:-110px}.both img{position:absolute;border-radius:14px;box-shadow:0 20px 60px #000a;animation:rise .5s both}.both .pc{left:0;top:40px;width:780px;border:10px solid #111}.both .ph{right:30px;top:20px;height:500px;border:9px solid #111;border-radius:30px;animation-delay:.25s}
    .ais{display:flex;flex-wrap:wrap;justify-content:center;gap:18px;width:900px;margin-top:-190px}.ais b{font-size:44px;background:#fff;color:#22251b;border-radius:16px;padding:14px 30px;animation:slam .4s both cubic-bezier(.2,1.6,.4,1)}.ais b:nth-child(2){animation-delay:.25s}.ais b:nth-child(3){animation-delay:.5s}.ais b:nth-child(4){animation-delay:.75s}.ais b:nth-child(5){animation-delay:1s;background:#f7c948}\`; document.head.append(c);
    for (const id of ['big', 'title']) { const x = document.createElement('div'); x.id = id; document.body.append(x); }
    window.big = (t, s) => { const B = $('big'); B.className = t ? '' : 'none'; if (t) B.innerHTML = '<div>' + t.replace(/\\*(.+?)\\*/g, (_, w) => w.split(' ').map((x) => '^' + x).join(' ')).split(' ').map((w, i) => '<span class="' + (w[0] == '^' ? 'hot' : '') + '" style="animation-delay:' + (.2 + i * .13) + 's">' + w.replace('^', '') + '</span>').join('') + '</div>' + (s ? '<p>' + s + '</p>' : ''); };
    window.title = (h) => { $('title').innerHTML = h.replace('PARTY', party()); };
    window.zoom = (q, k, y) => { for (const id of ['game', 'page']) { const G = $(id); if (G.hidden) continue; if (!q || k == 1) { G.style.transform = ''; continue; }
      const old = G.style.transform; G.style.transition = 'none'; G.style.transform = 'none'; const r = document.querySelector(q).getBoundingClientRect(), g = G.getBoundingClientRect(); G.style.transform = old; void G.offsetWidth; G.style.transition = '';
      const cx = r.left + r.width / 2, cy = r.top + r.height / 2; let x = innerWidth / 2 - g.left - (cx - g.left) * k, yy = y ? innerHeight * y - g.top - (cy - g.top) * k : 66 - g.top - (r.top - g.top) * k; x = Math.max(innerWidth - g.left - (innerWidth - g.left) * k, Math.min(0, x)); G.style.transform = 'translate(' + x + 'px,' + Math.min(0, yy) + 'px) scale(' + k + ')'; } };
  })()`);
  // the same game on a computer and on a phone, for one scene
  await ev("window.shots = []; (async () => { await Demo.play('win'); Demo.press('pause'); for (let i = 0; i < 3; i++) Demo.press('skip'); $('demobar').style.visibility = 'hidden'; })()"); await wait(1800);
  const snap = async (w, h, mobile) => { await cmd('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile }); await wait(500); const d = (await cmd('Page.captureScreenshot', { format: 'jpeg', quality: 90 })).data; await ev(`shots.push('data:image/jpeg;base64,${d}')`); };
  await ev("$('card').className = 'off'"); await wait(600);
  await snap(1280, 720, false); await snap(390, 780, true); await cmd('Emulation.setDeviceMetricsOverride', { width: 1280, height: 720, deviceScaleFactor: 1, mobile: false });
  await ev("Demo.stop(); $('card').className = 'off'; heard.length = 0; window.mute = false"); await wait(400);
}

await cmd('Page.startScreencast', { format: 'jpeg', quality: 88, everyNthFrame: 1 });
const t0 = Date.now() / 1000;
let gif = [0, 0];
const dips = []; // the trailer is dark for a moment at every cut, while the next scene is being set up; ffmpeg draws this, so it is always smooth
if (KIND == 'gif') {
  gif[0] = .6; await demo('comeback', over, 4200); gif[1] = Date.now() / 1000 - t0;
} else if (KIND == 'promo') {
  // Cut to the music: 120 beats a minute, so a new scene starts on a bar of two seconds.
  const at = (s) => wait(Math.max(0, (t0 + s) * 1000 - Date.now()));
  const big = (text, small = '') => ev(`big(${JSON.stringify(text)}, ${JSON.stringify(small)})`), zoom = (sel, k, y = .4) => ev(`zoom(${JSON.stringify(sel)}, ${k}, ${y})`);
  const cut = async (s, make) => { await at(s); await make(); await wait(60); dips.push([s, Date.now() / 1000 - t0]); };
  const skip = (n = 1) => ev(`for (let i = 0; i < ${n}; i++) Demo.press('skip')`);
  await ev("title('PARTY<h1>AI-CHESS</h1><p>The coding game where you call the shots</p>')");
  await cut(4, async () => { await hold('win', 0); await ev("title('')"); await big('THE KING IS *MISSING*'); });
  await cut(8, async () => { await skip(); await zoom('#turn', 1.4, 0); await big('*ANSWER* THE PAWN', 'Say what you want in your own words'); });
  await at(10.5); await ev("document.querySelector('#turn [data-opt]').classList.add('aim')");
  await cut(12, async () => { await skip(); await zoom('#side .group', 1.35, .4); await big('WATCH IT *CODE*', 'Every move explained simply'); });
  await at(13); await skip();
  await cut(16, async () => { await skip(); await zoom('#turn', 1.5, 0); await big('*YOU* DECIDE', 'Nothing runs without your OK'); });
  await at(18.5); await ev("document.querySelector('#turn [data-ok=\"1\"]').classList.add('aim')");
  await cut(20, async () => { await hold('comeback', 5); await zoom('', 1); await skip(); await ev("Fun.play('fail')"); await big('NO KING? *FIX IT!*', 'Three repairs to turn it around'); });
  await cut(24, async () => { await big(''); await hold('comeback', 10); await zoom('#game', 1); await skip(); });
  await at(25); await big('*CHECKMATE!*');
  await cut(28, async () => { await hold('win', 8); await ev("$('over').style.display = 'none'; Layout.open('list')"); await zoom('#side .group', 1.35, .35); await big('CHECK YOUR *SCORE*', 'Every move gets a grade'); });
  await cut(32, async () => { await ev(`title('<div class="elo2"><strong id="up">600</strong><span>YOUR ELO</span></div>'); { const a = Date.now(), f = () => { const k = Math.min(1, (Date.now() - a) / 1100); $('up') && ($('up').textContent = Math.round(600 + 48 * k)); if (k < 1) requestAnimationFrame(f); }; f(); }`); await big('*GROW* YOUR ELO', 'The better you understand, the higher it goes'); });
  await cut(36, async () => { await ev("title(''); Demo.stop(); show(window.done); $('turn').style.minHeight = '600px'; $('turn').querySelector('.line').previousElementSibling.scrollIntoView({ block: 'start' })"); await zoom('#turn', 1.3, 0); await big('*LEARN* TO GROW', 'A teacher for every game'); });
  await cut(40, async () => { await ev("$('turn').style.minHeight = ''; own()"); await wait(120); await ev("$('wish').scrollIntoView({ block: 'center' })"); await zoom('#wish', 1.5, .35); await big('BUILD YOUR *OWN*', 'Say what you want to make'); });
  await type('wish', 'A small to-do list for the terminal');
  await cut(44, async () => { await zoom('', 1); await ev("title('<div class=\"both\"><img class=\"pc\" src=\"' + shots[0] + '\"><img class=\"ph\" src=\"' + shots[1] + '\"></div>')"); await big('PLAY *ANYWHERE*', 'Mac, Windows, Linux and Android'); });
  await cut(48, async () => { await big(''); await ev("title('<div class=\"ais\"><b>Claude</b><b>GPT</b><b>Gemini</b><b>Codex</b><b>Your own model</b></div>')"); await big('BRING YOUR *AI*', 'Or practise free, without any AI'); });
  await cut(52, async () => { await big(''); await ev("title('PARTY<h1>YOUR MOVE.</h1><p>Free and open source</p><code>github.com/tarakramr99-rgb/AI-chess</code>'); Fun.play('win')"); });
  await at(58);
} else if (PHONE) {
  await card('PARTY<h1>AI-chess on Android</h1><p>The whole game in your pocket. No computer needed.</p>', 3400, 'move');
  await card('<span class="num">1</span><h2>Install</h2><p>Scan the code, open the .apk file and allow the installation.</p>' + QR, 6000, 'move');
  await clear(); await wait(500); await say('Try it first without AI: free, and nothing leaves your phone.'); await wait(1800);
  await ev("document.querySelector('[data-practice]').scrollIntoView({ block: 'center', behavior: 'smooth' })"); await wait(900); await click('[data-practice]', 1100); await wait(1200);
  await say(''); await card('<span class="num">2</span><h2>The game screen</h2><p>A short look at every part.</p>', 2500, 'move');
  await tour();
  await card('<span class="num">3</span><h2>Play</h2><p>Answer the pawns, judge each move, and decide what runs.</p>', 3000, 'ask');
  await demo('win', over, 3600);
  await card('<span class="num">4</span><h2>Real games</h2><p>Paste a key from Anthropic, OpenAI, Gemini or OpenRouter in Setup.</p>', 3400, 'allow');
  await ev("$('navsetup').click()"); await wait(900);
  await ev("document.querySelectorAll('#page p.dim').forEach((p) => (p.innerHTML = p.innerHTML.replace(/This page forgets.*?password manager\\./, 'The key is stored only in this app on this device.')))"); // as in the app
  await clear(); await say('Your key stays on your phone. It goes only to its own service.'); await wait(1200);
  await ev("document.querySelector('[data-key]')?.closest('details').scrollIntoView({ block: 'center', behavior: 'smooth' })"); await wait(3400); await say('');
  await card('<h2>Good to know</h2><p>What you type goes to the AI service you choose. <b>Privacy</b> in the game shows what leaves your phone.</p>', 4600, 'move');
  await card('PARTY<h1>Your move.</h1><p>Scan to get the game</p>' + QR, 5500, 'win');
} else if (KIND == 'create') {
  await card('PARTY<h1>Create your own</h1><p>Your idea or your code, your rules, your models. This is a real game, played by Claude Haiku.</p>', 4600, 'move');
  await ev("Demo.play('create')"); await clear();
  const last = await ev("(async () => (await (await fetch('./demo.json')).json()).create.frames.at(-1).say)()");
  while (await ev("$('caption').textContent") != last) await wait(200);
  await wait(read(last) + 1500);
  await card('<h2>Try it yourself</h2><p>Choose <b>Create</b> in the game. The folder <b>examples/shopping-list</b> has a tiny program with one mistake.</p>', 5000, 'ask');
  await card('PARTY<h1>Your move.</h1><p>Scan to get the game</p>' + QR, 5500, 'win');
} else {
  await card('PARTY<h1>How to play AI-chess</h1><p>Install it, connect an AI, find the king</p>', 3600, 'move');
  await card('<span class="num">1</span><h2>Download</h2><p>Scan the code, then take the file for your system.</p>' + QR, 7000, 'move');
  await card(`<div class="one"><span class="num">2</span><h2>Install</h2></div><div class="three">
    <div><h3>Mac</h3><p>Open the .dmg and drag AI-chess to Applications.</p><p>First start: <b>System Settings &gt; Privacy &amp; Security &gt; Open Anyway</b></p></div>
    <div><h3>Windows</h3><p>In PowerShell as administrator:</p><code>wsl --install</code><p>In the Ubuntu window:</p><code>sudo apt install python3 bubblewrap</code><p>Unpack the .zip, open <b>start-windows.bat</b></p></div>
    <div><h3>Linux</h3><p>Install the helpers:</p><code>sudo apt install python3 bubblewrap git</code><p>Unpack the file and start it:</p><code>./start-linux.sh</code><p>Ubuntu 24.04: one more line, see the README</p></div></div>
    <div class="droid"><h3>Android</h3><p>Open the .apk on your phone and allow the installation. You need Android 8 or newer.</p></div>`, 9000, 'move');
  await card('<span class="num">3</span><h2>Connect an AI</h2><p>Do this once, in Setup.</p>', 2600, 'ask');
  await ev("$('navsetup').click()"); await wait(500); await clear();
  await say('Use Claude Code or Codex if you have them, paste an API key, or run a model on your own computer.'); await wait(5200);
  await settle(); await ev("scrollTo({ top: 420, behavior: 'smooth' })"); await say('Each service bills you itself. Set a spending limit for API keys.'); await wait(4200);
  await card('<span class="num">4</span><h2>Start a game</h2>', 2000, 'move');
  await ev('start()'); await wait(500); await clear();
  await say('Play is the simplest: safe standard rules.'); await wait(2200);
  await type('name', 'Ann'); await wait(400);
  await say('Say how much you know, and the explanations will fit you.'); await wait(2800);
  await click('[data-who=pc]'); await say('Watch shows demo games. They need no AI.'); await wait(2600);
  await click('[data-who=make]'); await say('Create is for your own ideas and code. A demo there shows every step.'); await wait(2000);
  await click('[data-go=own]'); await say('Say what you want. An AI prepares the goal, a checklist and the rules.'); await type('wish', 'A small to-do list for the terminal'); await wait(1800);
  // practice mode gives a fixed example, so show what a real AI suggested for this wish
  await ev(`(() => { const real = api; api = async (p, b) => p == '/api/plan' ? { ...(await real(p, b)), name: 'To-do list', goal: 'A small to-do list that adds, shows and ticks off tasks.', points: ['I can add a task with one command', 'I can see all my tasks, numbered', 'I can mark a task as done'], checks: ['python3 -m unittest test_todo'], notes: '', why: 'Small enough for one short game: one program, one test file.' } : real(p, b); })()`);
  await click('#plan', 700); await wait(900); await say('Change what you like, save it, and play. Or let a computer play it and join in.'); await wait(4600);
  await say('');
  await card('<span class="num">5</span><h2>The game screen</h2><p>A short look at every part.</p>', 2500, 'move');
  await tour();
  await card('<span class="num">6</span><h2>Play</h2><p>A pawn asks what you want. Other pieces read, search, write and test.</p>', 3600, 'ask');
  await ev("$('card').dataset.x = 1");
  await ev("Demo.play('win')"); await clear();
  const told = new Set();
  for (let last = ''; !(await ev(over)); await wait(120)) { const st = await ev("$('caption').hidden ? '' : s?.status"); if (st != last) { last = st; const tip = told.has(st) || !(await ev('s?.moves.length')) ? '' : TIPS[st]; if (tip) told.add(st); if (tip || caption) await say(tip || ''); } }
  await say(''); await wait(3600);
  await card('<span class="num">7</span><h2>Learn from every game</h2><p>After the game, a teacher goes through it with you.</p>', 3000, 'allow');
  const look = (q) => ev(`$('turn').querySelector('${q}').scrollIntoView({ block: 'start', behavior: 'smooth' })`);
  await ev("document.body.classList.add('quiet'); Demo.stop(); closeOver(); show(window.done); $('turn').style.minHeight = '520px'"); await look('.less'); await clear();
  await say('It explains why each move was good or not.'); await wait(400);
  await say('It shows the better line.'); await ev("$('turn').querySelector('.line').previousElementSibling.scrollIntoView({ block: 'start', behavior: 'smooth' })");
  await say('Then a small question to check yourself.'); await ev("[...$('turn').querySelectorAll('[data-quiz]')].at(-1).scrollIntoView({ block: 'center', behavior: 'smooth' })"); await wait(1400); await click('[data-quiz="1"]', 700); await wait(900);
  await say('');
  await card('<span class="num">8</span><h2>No king?</h2><p>Sometimes the final run fails. That is part of the game.</p>', 3000, 'fail');
  await ev("$('turn').style.minHeight = ''"); await hold('comeback', 5); await clear(); await say('The final run: is the king there?'); await wait(600);
  await say('Not yet. The faint king shows where he should have been.'); await ev("Demo.press('skip'); Fun.play('fail')"); await wait(600);
  await say('You have three repairs. First, White looks for the mistake.'); await ev("Demo.press('skip')");
  await say('Then it repairs the program.'); await ev("Demo.press('skip')"); await wait(1500);
  await say('A new final run, and the king is found.'); await ev("Demo.press('skip'); Demo.press('skip')"); await wait(1200); await ev("$('over').style.display = 'none'; Demo.press('skip')"); await wait(1500); await say('');
  await hold('stalemate', 11); await ev("$('over').style.display = ''; Demo.press('skip')"); await say('No repairs left? Stalemate. Nobody loses.'); await wait(1200);
  await say('You can go back to any move and try another way.'); await wait(600); await say('');
  await card('<h2>Good to know</h2><p>Each AI service bills you itself: set a spending limit there.<br>What you type goes to that service, so leave out passwords.<br>AI makes mistakes: read and test its code before you use it.</p>', 6000, 'move');
  await card('PARTY<h1>Your move.</h1><p>Scan to get the game</p>' + QR, 6000, 'win');
}
const end = Date.now() / 1000;
await cmd('Page.stopScreencast');
// a still picture with a play button, for the README
await card(PHONE ? 'PARTY<h1>▶ On Android</h1><p>Install and play</p>' : KIND == 'create' ? 'PARTY<h1>▶ Create your own</h1><p>Your code, your rules, your models</p>' : KIND == 'promo' ? 'PARTY<h1>▶ Trailer</h1><p>1 minute, with sound</p>' : 'PARTY<h1>▶ How to play</h1><p>Install it, connect an AI, find the king</p>', 1500);
if (KIND != 'gif') fs.writeFileSync(path.join(ROOT, 'docs', KIND + '.jpg'), Buffer.from((await cmd('Page.captureScreenshot', { format: 'jpeg', quality: 80 })).data, 'base64'));
const heard = (await ev('heard')).map(([n, t]) => [n, t - t0]);

// the sound track: a quiet little tune, and every sound of the game at its moment
const wav = await ev(`(async () => {
  const seconds = ${end - t0}, ctx = new OfflineAudioContext(1, Math.ceil(seconds * 32000), 32000); let now = 0;
  const fake = new Proxy(ctx, { get: (o, k) => k == 'currentTime' ? now : k == 'state' ? 'running' : typeof o[k] == 'function' ? o[k].bind(o) : o[k] });
  const F = ((window) => { ${fs.readFileSync(ROOT + '/web/fun.js', 'utf8')}; return Fun; })({ AudioContext: function () { return fake; } });
  for (const [n, t] of ${JSON.stringify(heard)}) { now = Math.max(0, t); F.play(n); }
  const beat = ${KIND == 'promo'} ? .5 : 60 / 104, music = ctx.createGain(); music.connect(ctx.destination); music.gain.setValueAtTime(.55, 0); music.gain.setValueAtTime(.55, Math.max(0, seconds - 2.5)); music.gain.linearRampToValueAtTime(0, seconds);
  const note = (f, t, len, vol, type) => { if (t + len > seconds) return; const o = ctx.createOscillator(), g = ctx.createGain(); o.type = type; o.frequency.value = f; g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(vol, t + .012); g.gain.exponentialRampToValueAtTime(.0005, t + len); o.connect(g).connect(music); o.start(t); o.stop(t + len); };
  const chords = [[262, 330, 392], [220, 262, 330], [175, 220, 262], [196, 247, 294]], tune = [2, 0, 1, 2, 1, 0, 2, 1];
  if (${KIND == 'promo'}) { // the jingle: drums, bass, chords and a tune that sticks
    music.gain.cancelScheduledValues(0); music.gain.setValueAtTime(.8, 0); music.gain.setValueAtTime(.8, seconds - 1.2); music.gain.linearRampToValueAtTime(0, seconds);
    const hz = (n) => 440 * 2 ** ((n - 69) / 12), hiss = ctx.createBuffer(1, 32000, 32000), h = hiss.getChannelData(0); for (let i = 0; i < h.length; i++) h[i] = Math.random() * 2 - 1;
    const noise = (t, len, vol, f, type = 'highpass', to = f) => { if (t + len > seconds) return; const x = ctx.createBufferSource(), q = ctx.createBiquadFilter(), g = ctx.createGain(); x.buffer = hiss; x.loop = true; q.type = type; q.frequency.setValueAtTime(f, t); q.frequency.exponentialRampToValueAtTime(to, t + len); g.gain.setValueAtTime(to > f ? .001 : vol, t); g.gain.exponentialRampToValueAtTime(to > f ? vol : .001, t + len); x.connect(q).connect(g).connect(music); x.start(t); x.stop(t + len); };
    const kick = (t) => { if (t + .3 > seconds) return; const o = ctx.createOscillator(), g = ctx.createGain(); o.frequency.setValueAtTime(150, t); o.frequency.exponentialRampToValueAtTime(42, t + .13); g.gain.setValueAtTime(.55, t); g.gain.exponentialRampToValueAtTime(.001, t + .28); o.connect(g).connect(music); o.start(t); o.stop(t + .3); };
    const roots = [48, 55, 57, 53], third = [4, 4, 3, 4], hook = [[0, 76], [.5, 79], [1, 84], [2, 83], [2.5, 79], [3, 74], [4, 76], [4.5, 79], [5, 83], [6, 81], [7, 79], [8, 72], [8.5, 76], [9, 81], [10, 79], [10.5, 76], [11, 74], [12, 77], [12.5, 81], [13, 84], [14, 83], [14.5, 81], [15, 79]];
    for (let bar = 0; bar * 2 < seconds; bar++) { const T = bar * 2, k = bar % 4, r = roots[k], quiet = bar < 2 || bar == 10 || bar == 11, last = bar >= 28;
      if (last) { if (bar == 28) for (const n of [48, 60, 64, 67, 72]) note(hz(n), T, 1.9, .1, 'triangle'); continue; }
      for (const n of [r + 12, r + 12 + third[k], r + 19]) { note(hz(n), T, quiet ? 1.9 : .35, .045, 'triangle'); if (!quiet) for (const x of [.75, 1.5]) note(hz(n), T + x, .3, .04, 'triangle'); }
      for (let e = 0; e < 8; e++) { if (!quiet) { note(hz(r - 12 + (e % 4 == 3 ? 12 : 0)), T + e * .25, .22, .15, 'triangle'); noise(T + e * .25, .05, e % 2 ? .07 : .035, 7000); } }
      if (!quiet) { for (const x of [0, .5, 1, 1.5]) kick(T + x); for (const x of [.5, 1.5]) noise(T + x, .16, .2, 1400); } else kick(T);
    }
    for (let from = 4; from < 56; from += 8) for (const [b, n] of hook) { const t = from + b * .5; if (t >= 20 && t < 24 || t >= 56) continue; note(hz(n), t, .42, .075, 'square'); note(hz(n + 12), t, .3, .03, 'sine'); }
    [60, 64, 67, 72, 76, 79].forEach((n, i) => note(hz(n), .2 + i * .12, 1.2, .08, 'triangle'));
    for (const t of [2, 22, 50]) noise(t, 2, .14, 300, 'bandpass', 6000);
    for (const t of [4, 24, 52]) noise(t, 1.4, .16, 3000);
  } else for (let b = 0; b * beat < seconds; b++) { const c = chords[(b >> 2) % 4], t = b * beat;
    if (b % 4 == 0) note(c[0] / 2, t, beat * 3.6, .13, 'triangle');
    note(c[b % 3] * 2, t, .5, .05, 'triangle'); note(c[(b + 1) % 3] * 2, t + beat / 2, .4, .035, 'triangle');
    if (b % 32 > 15 && b % 2 == 0) note(c[tune[(b >> 1) % 8]] * 4, t, .8, .028, 'sine'); }
  const d = (await ctx.startRendering()).getChannelData(0); let top = 0; for (const x of d) top = Math.max(top, Math.abs(x));
  const p = new Int16Array(d.length); for (let i = 0; i < d.length; i++) p[i] = d[i] / Math.max(1, top) * 32000;
  const u = new Uint8Array(p.buffer); let out = ''; for (let i = 0; i < u.length; i += 32768) out += String.fromCharCode(...u.subarray(i, i + 32768)); return btoa(out);
})()`);
fs.writeFileSync(TMP + '/sound.raw', Buffer.from(wav, 'base64'));
ws.close(); chrome.kill(); game.kill();
const used = frames.map(([f, t]) => [f, Math.max(0, t - t0)]);
fs.writeFileSync(TMP + '/list.txt', used.map(([f, t], i) => `file '${f}'\nduration ${Math.max(.001, (used[i + 1]?.[1] ?? end - t0) - (i ? t : 0)).toFixed(4)}`).join('\n') + `\nfile '${used.at(-1)[0]}'\n`);
const dark = dips.flatMap(([a, b]) => [[a - .14, a - .1, .3], [a - .1, a - .06, .6], [a - .06, a - .02, .85], [a - .02, b, 1], [b, b + .04, .85], [b + .04, b + .08, .6], [b + .08, b + .12, .3]]).map(([a, b, v]) => `,drawbox=c=0x17150f@${v}:t=fill:enable='gte(t,${a.toFixed(3)})*lt(t,${b.toFixed(3)})'`).join('');
const out = KIND == 'gif' ? TMP + '/gif.mp4' : path.join(ROOT, 'docs', KIND + '.mp4'), ff = (...a) => execFileSync('ffmpeg', ['-loglevel', 'error', '-y', ...a]);
ff('-f', 'concat', '-safe', '0', '-i', TMP + '/list.txt', '-f', 's16le', '-ar', '32000', '-ac', '1', '-i', TMP + '/sound.raw', '-vf', `fps=${KIND == 'promo' ? 30 : 24}${dark},format=yuv420p`, '-c:v', 'libx264', '-preset', 'slow', '-crf', KIND == 'howto' ? '33' : KIND == 'phone' ? '29' : '27', ...(KIND == 'promo' ? ['-af', 'loudnorm=I=-15:TP=-1.5'] : []), '-c:a', 'aac', '-ar', '44100', '-b:a', '128k', '-shortest', '-movflags', '+faststart', out);
if (KIND == 'gif') ff('-ss', gif[0].toFixed(2), '-to', gif[1].toFixed(2), '-i', out, '-vf', 'fps=6,scale=800:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=80[p];[b][p]paletteuse=dither=none:diff_mode=rectangle', path.join(ROOT, 'docs', 'demo.gif'));
const mb = (fs.statSync(KIND == 'gif' ? path.join(ROOT, 'docs', 'demo.gif') : out).size / 1e6).toFixed(1);
await wait(500);
fs.rmSync(TMP, { recursive: true, force: true, maxRetries: 5 });
for (const [a, b, c] of kept) if (a < b - .05) console.log('TOO SHORT', a.toFixed(1), 'of', b.toFixed(1), c);
if (kept.length) console.log(kept.length, 'captions, each shown for', Math.min(...kept.map((x) => x[0])).toFixed(1), 'to', Math.max(...kept.map((x) => x[0])).toFixed(1), 's');
if (dips.length) console.log('longest cut', Math.max(...dips.map(([a, b]) => b - a)).toFixed(2), 's');
console.log(KIND, (end - t0).toFixed(1) + ' s,', heard.length, 'sounds,', mb + ' MB');
process.exit();
