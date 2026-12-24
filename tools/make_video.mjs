// Record the three videos and the animated picture for the README:  node tools/make_video.mjs [promo|howto|phone]   (phone needs python3 phone/build.py first)
// Needs Chrome and ffmpeg. Everything seen is the real page; music and sounds are made here, so nothing needs a licence.
import { spawn, execFileSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const ROOT = path.join(path.dirname(new URL(import.meta.url).pathname), '..'), KIND = process.argv[2] || 'promo';
const TMP = fs.mkdtempSync(path.join(os.tmpdir(), 'aichess-video-')), PORT = { promo: 8871, howto: 8872, phone: 8873 }[KIND], PHONE = KIND == 'phone';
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

await cmd('Page.enable');
await cmd('Emulation.setDeviceMetricsOverride', PHONE ? { width: 400, height: 800, deviceScaleFactor: 0, mobile: true } : { width: 1280, height: 720, deviceScaleFactor: 1, mobile: false });
for (let i = 0; i < 40; i++) { try { await fetch(`http://localhost:${PORT}/`); break; } catch { await wait(250); } }
await cmd('Page.navigate', { url: `http://localhost:${PORT}/` });
await wait(1000);
if (PHONE) { for (let i = 0; i < 100 && !(await ev("!!document.querySelector('[data-practice]')")); i++) await wait(200); }
// a stage for title cards on top of the real page, a list of every sound, and faster demo games
await ev(`(() => {
  window.heard = []; const play = Fun.play; Fun.play = (n) => heard.push([n, Date.now() / 1000]);
  const real = window.fetch; window.fetch = async (u, o) => { const r = await real(u, o); if (!String(u).endsWith('demo.json')) return r;
    const j = await r.json(); for (const g of Object.values(j)) for (const f of g.frames) f.ms = Math.max(1500, f.ms * ${KIND == 'promo' ? .56 : .75}); return new Response(JSON.stringify(j)); };
  const c = document.createElement('style'); c.textContent = \`
    #demobar{display:none!important}#card{position:fixed;inset:0;z-index:99;background:radial-gradient(circle at 50% 35%,#3b3833,#1e1c1a);display:grid;place-content:center;justify-items:center;text-align:center;gap:18px;transition:opacity .45s;padding:40px}
    #card.off{opacity:0;pointer-events:none}#card h1{font-size:62px;line-height:1.1}#card h2{font-size:42px;max-width:21em;line-height:1.25}#card p{font-size:26px;color:#cfcac2;max-width:34em;line-height:1.45}#card b{color:#f0c04a}
    #card .num{background:#5d8f33;color:#fff;border-radius:50%;width:64px;height:64px;display:grid;place-items:center;font-size:32px;font-weight:800}
    #card code{font:24px ui-monospace,Menlo,monospace;background:#0009;padding:10px 18px;border-radius:8px;color:#a5d46f}
    #card .party{display:flex;gap:6px}#card .party svg{width:96px;height:96px;animation:hop .5s both cubic-bezier(.2,1.5,.4,1)}@keyframes hop{from{transform:translateY(70px);opacity:0}}
    #sub{position:fixed;left:50%;bottom:26px;translate:-50% 0;z-index:98;background:#15130ff2;color:#fff;font-size:24px;font-weight:600;border-radius:12px;padding:12px 24px;text-align:center;max-width:1000px;transition:opacity .3s}#sub:empty{opacity:0}
    .aim{outline:4px solid #f0c04a!important;outline-offset:4px;border-radius:7px}${PHONE ? '#card{padding:22px}#card h1{font-size:38px}#card h2{font-size:28px}#card p{font-size:19px}#card code{font-size:14px;padding:8px 10px}#card .party svg{width:52px;height:52px}#sub{font-size:16px;bottom:74px;width:340px;padding:10px 14px}' : ''}\`;
  document.head.append(c);
  const card = document.createElement('div'); card.id = 'card'; const sub = document.createElement('div'); sub.id = 'sub'; document.body.append(card, sub);
  window.party = () => '<div class="party">' + ['pawn', 'knight', 'bishop', 'rook', 'queen', 'king'].map((p, i) => icon(p).replace('<svg', '<svg style="animation-delay:' + i * .12 + 's"')).join('') + '</div>';
})()`);
const card = async (html, ms, sound) => { await ev(`$('card').innerHTML = ${JSON.stringify(html)}.replace('PARTY', party()); $('card').className = ''; $('sub').textContent = ''; ${sound ? `Fun.play('${sound}')` : ''}`); await wait(ms); };
const clear = () => ev("$('card').className = 'off'");
const say = (t) => ev(`$('sub').textContent = ${JSON.stringify(t)}`);
const click = async (sel, ms = 900) => { await ev(`document.querySelector(${JSON.stringify(sel)}).classList.add('aim')`); await wait(ms); await ev(`(() => { const x = document.querySelector(${JSON.stringify(sel)}); x.classList.remove('aim'); x.click(); })()`); await wait(400); };
const type = async (sel, text) => { for (let i = 1; i <= text.length; i++) { await ev(`$('${sel}').value = ${JSON.stringify(text.slice(0, i))}`); await wait(45); } };
const demo = async (kind, until, more = 0) => { await ev(`Demo.play('${kind}')`); await clear(); while (!(await ev(until))) await wait(120); await wait(more); };
const over = "!$('over').hidden";

await cmd('Page.startScreencast', { format: 'jpeg', quality: 88, everyNthFrame: 1 });
const t0 = Date.now() / 1000;
let gif = [0, 0];
if (KIND == 'promo') {
  await card('PARTY<h1>AI-chess</h1><p>The game that makes AI coding understandable</p>', 3600, 'move');
  await card('<h2>The white king has vanished.</h2><p>An AI searches for him by solving a coding problem, one chess move at a time.</p>', 3600, 'ask');
  await card('<h2>It asks. You decide.</h2><p>You need no coding experience.</p>', 2600, 'allow');
  gif[0] = Date.now() / 1000 - t0 + .6;
  await demo('comeback', over, 4200);
  gif[1] = Date.now() / 1000 - t0;
  await card('<h2>Sometimes the king stays hidden.</h2><p>Three repairs. Then it is stalemate, and nobody loses.</p>', 3000, 'fail');
  await ev("Demo.play('stalemate')");
  await ev("$('card').className = ''");
  for (let i = 0; i < 9; i++) { await ev("Demo.press('skip')"); }
  await clear();
  while (!(await ev(over))) await wait(150);
  await wait(3200);
  await card('<h2>Three ways in</h2><p><b>Play</b> with safe standard rules.<br><b>Watch</b> demos, or a computer play.<br><b>Create</b> your own: say what you want to build.</p>', 4600, 'move');
  await card('PARTY<h1>Find the king.</h1><p>Mac, Linux, Windows and Android. Free and open source.</p><code>github.com/tarakramr99-rgb/AI-chess</code>', 5200, 'win');
} else if (PHONE) {
  await card('PARTY<h1>AI-chess on Android</h1><p>The whole game in your pocket. No computer needed.</p>', 3400, 'move');
  await card('<span class="num">1</span><h2>Install</h2><p>Open the .apk file from the newest release and allow the installation.</p><code>github.com/tarakramr99-rgb/AI-chess</code>', 4600, 'move');
  await clear(); await wait(500); await say('Try it first without AI: free, and nothing leaves your phone.'); await wait(1800);
  await ev("document.querySelector('[data-practice]').scrollIntoView({ block: 'center', behavior: 'smooth' })"); await wait(900); await click('[data-practice]', 1100); await wait(1200);
  await say(''); await card('<span class="num">2</span><h2>Play</h2><p>Answer the pawns, judge each move, and decide what runs.</p>', 3000, 'ask');
  await demo('win', over, 3600);
  await card('<span class="num">3</span><h2>Real games</h2><p>Paste a key from Anthropic, OpenAI, Gemini or OpenRouter in Setup.</p>', 3400, 'allow');
  await ev("$('navsetup').click()"); await wait(900);
  await ev("document.querySelectorAll('#page p.dim').forEach((p) => (p.innerHTML = p.innerHTML.replace(/This page forgets.*?password manager\\./, 'The key is stored only in this app on this device.')))"); // as in the app
  await clear(); await say('Your key stays on your phone. It goes only to its own service.'); await wait(1200);
  await ev("document.querySelector('[data-key]')?.closest('details').scrollIntoView({ block: 'center', behavior: 'smooth' })"); await wait(3400); await say('');
  await card('<h2>Good to know</h2><p>What you type goes to the AI service you choose. <b>Privacy</b> in the game shows what leaves your phone.</p>', 4600, 'move');
  await card('PARTY<h1>Your move.</h1><p>Free and open source.</p>', 3600, 'win');
} else {
  await card('PARTY<h1>How to play AI-chess</h1><p>Install it, connect an AI, find the king</p>', 3600, 'move');
  await card('<span class="num">1</span><h2>Download</h2><p>Open the newest release on GitHub and take the file for your system.</p><code>github.com/tarakramr99-rgb/AI-chess/releases</code>', 5200, 'move');
  await card('<span class="num">2</span><h2>Mac</h2><p>Open the .dmg and drag AI-chess to Applications.<br>The first time, macOS says it cannot check the app.<br>Go to <b>System Settings &gt; Privacy &amp; Security</b> and click <b>Open Anyway</b>.</p>', 7000, 'move');
  await card('<span class="num">2</span><h2>Linux</h2><p>Install two helpers, unpack the file and start it.</p><code>sudo apt install python3 bubblewrap git</code><code>./start-linux.sh</code><p>Ubuntu 24.04 needs one more line: see the README.</p>', 6200, 'move');
  await card('<span class="num">2</span><h2>Windows</h2><p>Install WSL once, in PowerShell as administrator. In the Ubuntu window that opens, install the helpers. Then unpack the .zip and double-click <b>start-windows.bat</b>.</p><code>wsl --install</code><code>sudo apt install python3 bubblewrap</code>', 7600, 'move');
  await card('<span class="num">2</span><h2>Android</h2><p>Open the .apk file on your phone and allow the installation.<br>You need Android 8 or newer and your own API key.</p>', 6000, 'move');
  await card('<span class="num">3</span><h2>Connect an AI</h2><p>Do this once, in Setup.</p>', 2600, 'ask');
  await ev("$('navsetup').click()"); await wait(500); await clear();
  await say('Use Claude Code or Codex if you have them, paste an API key, or run a model on your own computer.'); await wait(5200);
  await ev("scrollTo({ top: 420, behavior: 'smooth' })"); await say('Each service bills you itself. Set a spending limit for API keys.'); await wait(4200);
  await card('<span class="num">4</span><h2>Start a game</h2>', 2000, 'move');
  await ev('start()'); await wait(500); await clear();
  await say('Play is the simplest: safe standard rules.'); await wait(2200);
  await type('name', 'Ann'); await wait(400);
  await say('Say how much you know, and the explanations will fit you.'); await wait(2800);
  await click('[data-who=pc]'); await say('Watch shows demo games. They need no AI.'); await wait(2600);
  await click('[data-who=make]'); await say('Create is for your own ideas and code.'); await wait(2000);
  await click('[data-go=own]'); await say('Say what you want. An AI prepares the goal, a checklist and the rules.'); await type('wish', 'A small to-do list for the terminal'); await wait(1800);
  // practice mode gives a fixed example, so show what a real AI suggested for this wish
  await ev(`(() => { const real = api; api = async (p, b) => p == '/api/plan' ? { ...(await real(p, b)), name: 'To-do list', goal: 'A small to-do list that adds, shows and ticks off tasks.', points: ['I can add a task with one command', 'I can see all my tasks, numbered', 'I can mark a task as done'], checks: ['python3 -m unittest test_todo'], notes: '', why: 'Small enough for one short game: one program, one test file.' } : real(p, b); })()`);
  await click('#plan', 700); await wait(900); await say('Change what you like, save it, and play. Or let a computer play it and join in.'); await wait(4600);
  await say('');
  await card('<span class="num">5</span><h2>Play</h2><p>A pawn asks what you want. Other pieces read, search, write and test.</p>', 3600, 'ask');
  await ev("$('card').dataset.x = 1");
  const tips = [['awaiting_answer', 'Answer in your own words, or pick an option.'], ['awaiting_rating', 'After every move: Clear, Explain it more simply, or Not what I wanted.'],
    ['awaiting_approval', 'Nothing runs without your OK.'], ['thinking', 'The final run: is the king there?'], ['checkmate', 'Now explain the program in your own words and get your Elo.']];
  await ev("Demo.play('win')"); await clear();
  for (let last = ''; !(await ev(over)); await wait(120)) { const st = await ev("$('caption').hidden ? '' : s?.status"); if (st != last) { last = st; await say(tips.find(([k]) => k == st)?.[1] || ''); } }
  await say(''); await wait(3600);
  await card('<h2>Learn from every game</h2><p>The teacher explains each move, shows the better line and answers your questions.</p>', 4200, 'allow');
  await card('<span class="num">6</span><h2>No king?</h2><p>A faint king shows where he should have been.<br>You get three repairs, and you can rewind to any move.</p>', 5000, 'fail');
  await card('PARTY<h1>Your move.</h1><p>Questions or ideas? Open an issue on GitHub.</p>', 4600, 'win');
}
const end = Date.now() / 1000;
await cmd('Page.stopScreencast');
// a still picture with a play button, for the README
await card(PHONE ? 'PARTY<h1>▶ On Android</h1><p>Install and play</p>' : KIND == 'promo' ? 'PARTY<h1>▶ Trailer</h1><p>1 minute, with sound</p>' : 'PARTY<h1>▶ How to play</h1><p>Install it, connect an AI, find the king</p>', 1500);
fs.writeFileSync(path.join(ROOT, 'docs', KIND + '.jpg'), Buffer.from((await cmd('Page.captureScreenshot', { format: 'jpeg', quality: 80 })).data, 'base64'));
const heard = (await ev('heard')).map(([n, t]) => [n, t - t0]);

// the sound track: a quiet little tune, and every sound of the game at its moment
const wav = await ev(`(async () => {
  const seconds = ${end - t0}, ctx = new OfflineAudioContext(1, Math.ceil(seconds * 32000), 32000); let now = 0;
  const fake = new Proxy(ctx, { get: (o, k) => k == 'currentTime' ? now : k == 'state' ? 'running' : typeof o[k] == 'function' ? o[k].bind(o) : o[k] });
  const F = ((window) => { ${fs.readFileSync(ROOT + '/web/fun.js', 'utf8')}; return Fun; })({ AudioContext: function () { return fake; } });
  for (const [n, t] of ${JSON.stringify(heard)}) { now = Math.max(0, t); F.play(n); }
  const beat = 60 / 104, music = ctx.createGain(); music.connect(ctx.destination); music.gain.setValueAtTime(.55, 0); music.gain.setValueAtTime(.55, Math.max(0, seconds - 2.5)); music.gain.linearRampToValueAtTime(0, seconds);
  const note = (f, t, len, vol, type) => { if (t + len > seconds) return; const o = ctx.createOscillator(), g = ctx.createGain(); o.type = type; o.frequency.value = f; g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(vol, t + .012); g.gain.exponentialRampToValueAtTime(.0005, t + len); o.connect(g).connect(music); o.start(t); o.stop(t + len); };
  const chords = [[262, 330, 392], [220, 262, 330], [175, 220, 262], [196, 247, 294]], tune = [2, 0, 1, 2, 1, 0, 2, 1];
  for (let b = 0; b * beat < seconds; b++) { const c = chords[(b >> 2) % 4], t = b * beat;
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
const out = path.join(ROOT, 'docs', KIND + '.mp4'), ff = (...a) => execFileSync('ffmpeg', ['-loglevel', 'error', '-y', ...a]);
ff('-f', 'concat', '-safe', '0', '-i', TMP + '/list.txt', '-f', 's16le', '-ar', '32000', '-ac', '1', '-i', TMP + '/sound.raw', '-vf', 'fps=24,format=yuv420p', '-c:v', 'libx264', '-preset', 'slow', '-crf', '27', '-c:a', 'aac', '-b:a', '96k', '-shortest', '-movflags', '+faststart', out);
if (KIND == 'promo') ff('-ss', gif[0].toFixed(2), '-to', gif[1].toFixed(2), '-i', out, '-vf', 'fps=6,scale=800:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=80[p];[b][p]paletteuse=dither=none:diff_mode=rectangle', path.join(ROOT, 'docs', 'demo.gif'));
await wait(500);
fs.rmSync(TMP, { recursive: true, force: true, maxRetries: 5 });
console.log(KIND, (end - t0).toFixed(1) + ' s,', heard.length, 'sounds,', (fs.statSync(out).size / 1e6).toFixed(1) + ' MB');
process.exit();
