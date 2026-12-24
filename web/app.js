'use strict';
const $ = (i) => document.getElementById(i);
const esc = (t) => String(t ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const icon = (p) => `<svg class="pc ${p}" aria-hidden="true"><use href="#${p}"/></svg>`;
const DOES = { pawn: 'asks you', knight: 'searches the files', bishop: 'reads a file', rook: 'writes code', queen: 'wants to run a command', king: 'final run' };
const ABOUT = { pawn: 'asks you a question', knight: 'searches files', bishop: 'reads a file', rook: 'writes the program', queen: 'runs a command, if you allow it', king: 'is found when the program passes every check' };
const MARK = { best: '★', good: '✓', inaccuracy: '?!', mistake: '?', blunder: '??' };
const RATED = { clear: 'clear', unclear: 'unclear', not_wanted: 'not wanted' };
const plain = (p) => p.replace(/^model:/, '');
let s = null, home = null, sel = null, files = null, fileName = '', filesKey = '', turnKey = '', hintAt = -1, busy = false, timer, set = null, who = 'me';

async function api(path, body) {
  const r = await fetch(path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {});
  const j = await r.json();
  if (!r.ok) throw Error(j.error);
  return j;
}
const fail = (e) => { $('err').textContent = e ? e.message || e : ''; if (e) scrollTo(0, 0); };
async function send(path, body = {}) {
  if (busy) return;
  busy = true; fail('');
  document.querySelectorAll('#turn button').forEach((b) => (b.disabled = true));
  try { sel = null; const n = await api(path, { id: s?.id, ...body }); turnKey = ''; show(n); } catch (e) { fail(e); turnKey = ''; if (s) show(s); }
  busy = false;
}

/* ---------- start, rules and setup pages ---------- */
function page(html, where = '') {
  clearTimeout(timer); s = null; $('game').hidden = true; $('page').hidden = false; $('page').innerHTML = html; $('where').textContent = where; fail(''); scrollTo(0, 0);
}
const pieceList = () => `<div class="pieces">${Object.keys(ABOUT).map((p) => `${icon(p)}<div><strong>${p[0].toUpperCase() + p.slice(1)}</strong> ${ABOUT[p]}</div>`).join('')}</div>`;
async function start() {
  home = await api('/api/home');
  const st = home.setup, ready = st.practice || st.ready;
  page(`<div class="two"><div><h1>Find the missing king</h1><p class="lead">An AI solves a real coding problem in front of you, one chess move at a time. You answer its questions, judge its moves and decide what runs. The king is found when the program works.</p>
  <div class="card">${ready ? '' : `<p class="bad"><strong>One more thing before a real game:</strong> finish the setup.</p><div class="row"><button class="go" data-go="setup">Open setup</button></div>`}
  <label>Who plays?</label><div class="seg"><button data-who="me" class="${who == 'me' ? 'on' : ''}">I play</button><button data-who="pc" class="${who == 'pc' ? 'on' : ''}">Computer plays</button></div>
  <div id="fme" ${who == 'me' ? '' : 'hidden'}><label>Your name<input id="name" maxlength="30" autocomplete="nickname" value="${esc(localStorage.name || '')}"></label>
  <label>Coding experience (sets how things are explained)<select id="level"><option value="beginner">New to coding</option><option value="some">Some experience</option><option value="expert">Experienced</option></select></label></div>
  <div id="fpc" ${who == 'pc' ? '' : 'hidden'}><label>Model in your seat<select id="model">${home.seats.map((m) => `<option>${esc(m)}</option>`).join('')}</select></label></div>
  <label>Problem<select id="prob">${home.problems.map((p) => `<option value="${esc(p.id)}">${esc(p.title)} (level ${p.elo})</option>`).join('')}</select></label>
  <details style="margin-top:10px"><summary class="dim">What exactly must the program do?</summary><p class="dim">${esc(home.problems[0]?.statement)}</p></details>
  <div class="row"><button class="go" id="new" ${ready ? '' : 'disabled'}>Start game</button>${localStorage.game ? '<button id="cont">Continue last game</button>' : ''}</div>
  <p class="dim" style="margin-top:10px">${st.practice ? 'Practice mode: scripted pieces, no AI.' : 'Real games use your own AI account or computer.'}</p></div></div>
  <div class="stack"><div class="card"><h2>Your search party</h2>${pieceList()}</div>
  <div class="card"><h2>Leaderboard</h2>${home.board.length ? `<table><tr><th>Player</th><th class="num">Elo</th><th class="num">Rated games</th></tr>${home.board.map((r) => `<tr><td>${esc(plain(r.player))}${r.player.startsWith('model:') ? ' <span class="dim">computer</span>' : ''}</td><td class="num">${r.elo}${r.games < home.provisional ? '?' : ''}</td><td class="num">${r.games}</td></tr>`).join('')}</table><p class="dim">? = provisional, fewer than ${home.provisional} rated games.</p>` : '<p class="dim" style="margin-top:6px">No rated games yet. People and computers share one scale.</p>'}</div></div></div>`);
}
function rules() {
  page(`<h1>How to play</h1><p class="lead">White is an AI. You play Black, but you have no pieces: your moves are your answers and decisions.</p><div class="two"><div class="card"><h2>One game</h2><ol>
  <li>A pawn asks what you want. Answer in your own words.</li><li>White moves a piece. You see what it did, the code and the terminal.</li>
  <li>Say if it was <strong>clear</strong>, ask for a simpler explanation, or say it is <strong>not what you wanted</strong>. Then the piece is captured.</li>
  <li>The queen and the king wait for your OK before anything runs.</li><li>If the final run fails, White has three repair moves. After that it is stalemate. Nobody loses.</li>
  <li>At the end, explain the program in your own words to get your Elo.</li></ol></div>
  <div class="card"><h2>The score</h2><p>The bar beside the board is shared: high means you are both close to a working program that you understand.</p><p style="margin-top:8px"><strong>Mate in 3</strong> means at least three more moves are needed.</p><p style="margin-top:8px">The fog lifts as the work progresses. Asking for help never lowers your Elo. Hints cost a little.</p></div></div>`, 'How to play');
}
const dot = (n, ok) => `<b class="${ok ? 'done' : ''}">${ok ? '✓' : n}</b>`;
async function setup(note = '') {
  set = await api('/api/setup');
  const used = [...new Set(Object.entries(set.roles).filter(([k]) => k != 'judge').map(([, r]) => r.connection))], c = set.connections, sh = set.sharing;
  const conn = (x) => {
    const body = x.kind == 'claude-code'
      ? (set.claude ? '<p class="ok">Claude Code is installed.</p>' : `<p class="bad">Claude Code is not installed.</p><p>Follow <a href="https://code.claude.com/docs/en/setup" target="_blank" rel="noopener">Anthropic's instructions</a>, then run <span class="cmd">claude</span> once in a terminal and sign in.</p>`) + '<p class="dim">Uses your own Claude account and its limits. AI-chess never sees your password.</p>'
      : `${x.url_editable ? `<label>Address<input data-url="${x.id}" value="${esc(x.url)}" placeholder="https://example.com/v1"></label>` : ''}<label>API key${x.needs_key ? '' : ' (usually not needed)'}<input type="password" autocomplete="off" data-key="${x.id}" placeholder="${x.has_key ? 'Saved. Type to replace it.' : 'Paste your key'}"></label>
        ${x.id == 'ollama' ? '<p class="dim">Start Ollama and download a model first. Small models often struggle with this game.</p>' : x.id == 'lmstudio' ? '<p class="dim">In LM Studio, load a model and start the local server.</p>' : '<p class="dim">Calls are billed by that service. The key is stored only on this computer, in a file only you can read.</p>'}<div class="row"><button data-save="${x.id}">Save</button></div>`;
    return `<details class="card" ${used.includes(x.id) && !x.ready ? 'open' : ''}><summary><strong>${esc(x.name)}</strong> <span class="${x.ready ? 'ok' : 'dim'}">${x.ready ? (x.needs_key || x.kind == 'claude-code' ? 'ready' : 'ready when that app is running') : 'not set up'}${used.includes(x.id) ? ', in use' : ''}</span></summary><div style="margin-top:8px">${body}</div></details>`;
  };
  const fix = set.system == 'mac' ? 'Open Terminal, run the line below and accept the installation.<span class="cmd">xcode-select --install</span>' : 'On Ubuntu or Debian, run the line below, then restart the game.<span class="cmd">sudo apt install python3 bubblewrap</span>';
  page(`<h1>Setup</h1><p class="lead">${set.ready ? 'Everything is ready. You can start a real game.' : 'Work through the steps with a number. A tick means done.'}</p>${note ? `<p class="ok" role="status" style="margin-bottom:12px">${esc(note)}</p>` : ''}<div class="stack">
  <div class="card step">${dot(1, !set.locked)}<div><h2>A safe place to run code</h2>${set.locked ? `<p class="bad">${esc(set.locked)}</p><p>${fix}</p>` : '<p>Commands run in a locked folder without internet, away from your personal files.</p>'}</div></div>
  <div class="card step">${dot(2, used.every((u) => c.find((x) => x.id == u).ready))}<div><h2>Connect an AI</h2><p>You need one of these. The recommended game uses Claude.</p><div class="stack" style="margin-top:10px;gap:8px">${c.map(conn).join('')}</div></div></div>
  <div class="card step">${dot(3, true)}<div><h2>Choose who plays each part</h2><p>The recommended line-up is already chosen. Any other line-up works too, but its games are unrated, so that Elo stays fair.</p>
  <div style="margin-top:10px">${Object.entries(set.role_names).map(([r, n]) => `<div class="role"><span>${esc(n)}</span><select aria-label="Connection for ${esc(n)}" data-rc="${r}">${c.map((x) => `<option value="${x.id}" ${set.roles[r].connection == x.id ? 'selected' : ''}>${esc(x.name)}</option>`).join('')}</select><input aria-label="Model for ${esc(n)}" data-rm="${r}" list="claudes" value="${esc(set.roles[r].model)}"></div>`).join('')}</div><datalist id="claudes">${set.seats.map((m) => `<option>${m}</option>`).join('')}</datalist>
  <div class="row"><button class="go" id="saveroles">Save line-up</button><button id="testroles">Test all connections</button><button id="recommended">Use the recommended line-up</button></div><p class="dim" id="tested" role="status"></p></div></div>
  <div class="card step">${dot(4, sh.asked || !sh.available)}<div><h2>Help improve the game (optional)</h2>${sharing(sh)}</div></div></div>`, 'Setup');
}
function sharing(h) {
  if (!h.available) return '<p>Automatic sharing is not connected yet. You can still download a finished game and send it yourself.</p>';
  return `<p>May AI-chess send your finished games to the project, to improve its questions, explanations and rules?</p><ul><li><strong>Sent:</strong> everything you type in a game, White's moves, the code and its output, your ratings and score, and a random player code.</li><li><strong>Not sent:</strong> your name, API keys, other files, or practice games.</li><li>Games are kept for up to one year. You can stop and delete them here at any time.</li><li>Do not type personal details in a game.</li></ul>
  <div class="row"><button data-share="1" ${h.on ? 'class="go"' : ''}>${h.on ? 'Sharing is on' : 'Yes, share my games'}</button><button data-share="0" ${h.asked && !h.on ? 'class="go"' : ''}>${h.asked && !h.on ? 'Sharing is off' : 'No, keep them here'}</button>${h.sent ? `<button class="no" id="delshared">Delete my ${h.sent} shared games</button>` : ''}</div>
  <p class="dim">${h.waiting ? `${h.waiting} waiting to be sent. ` : ''}${h.error ? `Last problem: ${esc(h.error)} ` : ''}<a href="${esc(h.contact)}" target="_blank" rel="noopener">Questions?</a></p>`;
}
const lineup = () => Object.fromEntries(Object.keys(set.roles).map((r) => [r, { connection: document.querySelector(`[data-rc=${r}]`).value, model: document.querySelector(`[data-rm=${r}]`).value }]));
async function testAll() {
  const seen = new Set(), out = $('tested');
  for (const r of Object.values(lineup())) {
    const k = r.connection + ' / ' + r.model;
    if (seen.has(k)) continue;
    seen.add(k); out.textContent = 'Testing ' + k + '…';
    try { await api('/api/setup/test', { id: r.connection, model: r.model }); } catch (e) { out.innerHTML = `<span class="bad">${esc(k)}: ${esc(e.message)}</span>`; return; }
  }
  out.innerHTML = '<span class="ok">All connections work.</span>';
}

/* ---------- board ---------- */
let els = {};
function layout(moves) {
  const back = ['rook', 'knight', 'bishop', 'queen', null, 'bishop', 'knight', 'rook'], c = [], turns = {};
  back.forEach((p, x) => { if (p) c.push({ id: p + x, p, x, y: 0, a: 1 }); c.push({ id: 'pawn' + x, p: 'pawn', x, y: 1, a: 1 }); });
  let last = null;
  for (const m of moves) {
    if (m.piece == 'king') { last = null; continue; }
    let free = c.filter((q) => q.p == m.piece && q.a);
    if (!free.length) { // the supply is unlimited for now, so a new piece comes in at the edge
      const y = [0, 1, 2].find((v) => [...Array(8).keys()].some((x) => !c.some((o) => o.a && o.x == x && o.y == v))) ?? 0;
      const x = [...Array(8).keys()].find((v) => !c.some((o) => o.a && o.x == v && o.y == y)) ?? 0;
      free = [{ id: m.piece + 'r' + m.n, p: m.piece, x, y, a: 1 }]; c.push(free[0]);
    }
    const i = (turns[m.piece] = (turns[m.piece] ?? (m.piece == 'pawn' ? 3 : -1)) + 1) % free.length, q = free[i], from = [q.x, q.y];
    const taken = (x, y) => c.some((o) => o.a && o != q && o.x == x && o.y == y), ok = (x, y) => x >= 0 && x < 8 && y >= 0 && y < 7 && !taken(x, y);
    const jump = { knight: [[1, 2], [-1, 2], [2, 1], [-2, 1], [1, -2], [-1, -2]], pawn: [[0, 2], [0, 1]] }[m.piece];
    const dirs = { bishop: [[1, 1], [-1, 1]], rook: [[0, 1], [1, 0], [-1, 0]], queen: [[0, 1], [1, 1], [-1, 1]] }[m.piece];
    let to = null;
    if (jump) to = jump.find(([dx, dy]) => ok(q.x + dx, q.y + dy) && !(m.piece == 'pawn' && (dy == 2 && q.y != 1 || taken(q.x, q.y + 1))));
    else for (const [dx, dy] of dirs) { let n = 0; while (n < 4 && ok(q.x + dx * (n + 1), q.y + dy * (n + 1))) n++; if (n && (!to || Math.abs(dy * n) > Math.abs(to[1]))) to = [dx * n, dy * n]; }
    if (!to && !jump) { // boxed in at the start: jump over the own pawns, the board is a picture of the search
      const free2 = []; for (let y = 2; y < 6; y++) for (let x = 0; x < 8; x++) if (ok(x, y)) free2.push([x, y]);
      const t = free2.find(([x, y]) => m.piece == 'bishop' ? Math.abs(x - q.x) == y - q.y : x == q.x); if (t) to = [t[0] - q.x, t[1] - q.y];
    }
    if (to) { q.x += to[0]; q.y += to[1]; }
    last = { q, from, m }; if (m.captured) q.a = 0;
  }
  return { c, last };
}
function board() {
  const upto = sel ?? s.moves.length, moves = s.moves.slice(0, upto), { c, last } = layout(moves), B = $('board'), at = (x, y) => `translate(${x * 100}%,${(7 - y) * 100}%)`;
  if (!B.children.length) {
    let h = '';
    for (let i = 0; i < 8; i++) h += `<span class="co" style="left:${i * 12.5 + 10.6}%;bottom:0;color:${i % 2 ? 'var(--dark)' : 'var(--light)'}">${'abcdefgh'[i]}</span><span class="co" style="left:.6%;top:${i * 12.5 + .3}%;color:${i % 2 ? 'var(--light)' : 'var(--dark)'}">${8 - i}</span>`;
    h += '<i class="hl" id="h1"></i><i class="hl" id="h2"></i>';
    for (let y = 4; y < 8; y++) h += `<i class="fog" data-y="${y}" style="width:100%;top:${(7 - y) * 12.5}%"></i>`;
    B.innerHTML = h + `<div id="q" style="transform:${at(4, 7)}">?</div>`; els = {};
  }
  const won = s.status == 'checkmate' && upto == s.moves.length, prog = won ? 4 : moves.at(-1)?.progress ?? moves.at(-2)?.progress ?? 0;
  B.querySelectorAll('.fog').forEach((f) => f.classList.toggle('off', f.dataset.y - 4 < prog));
  const ids = new Set(c.map((q) => q.id));
  for (const id in els) if (!ids.has(id)) { els[id].remove(); delete els[id]; }
  for (const q of c) {
    let e = els[q.id];
    if (!e) { e = els[q.id] = document.createElement('div'); e.className = 'p'; B.append(e); }
    e.style.transform = at(q.x, q.y);
    const now = last && last.q == q, g = now && last.m.advice?.quality;
    e.className = 'p' + (q.a ? '' : ' gone') + (now ? ' now' : '');
    const html = icon(q.p) + (g ? `<span class="badge ${g}">${MARK[g]}</span>` : '');
    if (e.dataset.h != html) { e.innerHTML = html; e.dataset.h = html; }
  }
  $('h1').hidden = $('h2').hidden = !last;
  if (last) { $('h1').style.transform = at(...last.from); $('h2').style.transform = at(last.q.x, last.q.y); }
  $('q').hidden = won; $('k')?.remove();
  if (won) { const k = document.createElement('div'); k.id = 'k'; k.style.setProperty('--at', at(4, 7)); k.style.transform = at(4, 7); k.innerHTML = icon('king'); B.append(k); }
  B.setAttribute('aria-label', won ? 'Board: the king is found' : `Board after ${upto} moves, the king is still hidden`);
  const ev = moves.length ? [...moves].reverse().find((m) => m.eval != null)?.eval ?? 0 : 0;
  $('fill').style.height = 50 + ev * 5 + '%'; $('ev').textContent = won ? '#' : Math.abs(ev).toFixed(1); $('ev').className = ev < 0 ? 'neg' : ''; $('bar').setAttribute('aria-label', `Shared score ${ev}`);
}

/* ---------- code and terminal ---------- */
const KW = /^(?:def|return|if|elif|else|for|while|in|not|and|or|import|from|as|with|class|try|except|finally|raise|None|True|False|lambda|is|pass|break|continue|yield|assert|global|del)$/;
function paint(text, py) {
  if (!py) return text.split('\n').map(esc);
  const html = text.replace(/("""[\s\S]*?(?:"""|$)|'''[\s\S]*?(?:'''|$)|"(?:\\.|[^"\\\n])*"?|'(?:\\.|[^'\\\n])*'?)|(#[^\n]*)|([A-Za-z_]\w*)|(\d[\d.]*)|([&<>])/g, (all, str, com, word, num, ch) => {
    const wrap = (k) => all.split('\n').map((l) => `<span class="${k}">${esc(l)}</span>`).join('\n');
    return str ? wrap('s') : com ? wrap('c') : word ? (KW.test(word) ? wrap('kw') : word) : num ? wrap('n') : esc(ch);
  });
  return html.split('\n');
}
const picked = () => (sel ? s.moves[sel - 1] : s.moves.at(-1));
async function loadFiles() {
  const m = picked(), key = [s.id, sel ?? s.moves.length, m?.exit, m?.rating, s.status].join();
  if (key == filesKey) return;
  filesKey = key;
  try { files = (await api(`/api/files?id=${s.id}${sel != null ? '&move=' + sel : ''}`)).files; } catch { return; }
  if (key != filesKey) return;
  const want = m?.args?.file, py = files.find((f) => f.name.endsWith('.py'));
  if (want && files.some((f) => f.name == want)) fileName = want; else if (m && ['queen', 'king'].includes(m.piece) && py) fileName = py.name;
  if (!files.some((f) => f.name == fileName)) fileName = files[0]?.name || '';
  code();
}
function code() {
  const f = files?.find((x) => x.name == fileName), m = picked(), C = $('code');
  $('files').innerHTML = (files || []).map((x) => `<button role="tab" aria-selected="${x == f}" class="${x == f ? 'on' : ''}" data-file="${esc(x.name)}">${esc(x.name)}</button>`).join('');
  if (!f) { C.innerHTML = ''; return; }
  const mark = {};
  if (m?.piece == 'rook') f.changed.forEach((n) => (mark[n] = 'ch'));
  if (m?.piece == 'bishop' && m.args.file == f.name) for (let i = 0; i < Math.min(60, m.args.count); i++) mark[Math.max(1, m.args.start) + i] = 'rd';
  if (m?.piece == 'knight') for (const h of (m.output || '').matchAll(/^([^:\n]+):(\d+): /gm)) if (h[1] == f.name) mark[h[2]] = 'rd';
  const all = paint(f.text, f.name.endsWith('.py')), first = Math.min(...Object.keys(mark).map(Number));
  C.innerHTML = all.slice(0, 1500).map((l, i) => `<div class="l ${mark[i + 1] || ''}" data-n="${i + 1}"><span>${l || ' '}</span></div>`).join('') + (all.length > 1500 ? '<p class="dim">Only the first 1,500 lines are shown.</p>' : '');
  C.scrollTop = isFinite(first) ? Math.max(0, C.children[first - 1]?.offsetTop - C.offsetTop - 40) : 0;
}
const typed = (m) => ({ queen: () => '$ ' + m.args.command, king: () => '$ run solution.py and check everything', rook: () => (m.args.old ? 'edit ' : 'write ') + m.args.file, bishop: () => `read ${m.args.file}, from line ${m.args.start}`, knight: () => `search ${m.args.file} for ${m.args.pattern}`, pawn: () => 'ask: ' + m.args.question })[m.piece]();
function term() {
  const T = $('term'), end = T.scrollHeight - T.scrollTop - T.clientHeight < 40;
  const h = s.moves.map((m) => {
    let out = m.piece == 'pawn' ? (m.answer ? '> ' + m.answer : '') : m.output || (m.exit == null ? 'waiting for you' : '');
    out = esc(out.length > 2500 ? out.slice(0, 2500) + '\n… more in the transcript' : out).replace(/^(PASS)/gm, '<span class="ok">$1</span>').replace(/^(FAIL)/gm, '<span class="bad">$1</span>');
    return `<button class="t ${sel == m.n ? 'on' : ''}" data-sel="${m.n}"><span class="x">${m.n} ${m.piece}</span> <span class="in">${esc(typed(m))}</span>${out ? '\n' + out : ''}${m.exit != null && m.piece != 'pawn' ? `\n<span class="${m.exit ? 'bad' : 'x'}">exit ${m.exit}</span>` : ''}</button>`;
  }).join('') || '<span class="x">Nothing has run yet.</span>';
  if (T.dataset.h != h) { T.innerHTML = h; T.dataset.h = h; if (end) T.scrollTop = T.scrollHeight; }
}

/* ---------- side panel ---------- */
function moves() {
  $('moves').innerHTML = s.moves.map((m) => `<button class="mv ${sel == m.n ? 'on' : ''}" data-sel="${m.n}" title="${esc(m.explanation)}"><b class="dim">${m.n}</b>${icon(m.piece)}<span>${m.captured ? '<b class="bad">captured</b> ' : ''}${esc(m.piece == 'pawn' ? m.args.question : m.explanation)}</span>${m.advice?.quality ? `<b class="tag ${m.advice.quality}">${m.advice.quality}</b>` : '<i></i>'}</button>`).join('') || '<p class="dim" style="padding:12px">White is about to open.</p>';
}
function engine() {
  const m = sel ? s.moves[sel - 1] : [...s.moves].reverse().find((x) => x.advice), a = m?.advice, e = s.moves.map((x) => x.eval).filter((x) => x != null), over = !!s.result;
  const pts = [0, ...e].map((v, i, l) => `${(i / Math.max(1, l.length - 1)) * 200},${23 - v * 2.2}`).join(' ');
  const hint = !sel && hintAt == s.moves.length;
  $('engine').innerHTML = `${e.length ? `<svg class="graph" viewBox="0 0 200 46" preserveAspectRatio="none" role="img" aria-label="Score after each move"><path d="M0 23h200" stroke="#55514a"/><polyline points="${pts}" fill="none" stroke="#a5d46f" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>` : ''}
  ${a ? `<p>${a.quality ? `<b class="tag ${a.quality}">${a.quality}</b> ` : ''}Move ${m.n}: ${esc(a.comment)}</p>` : '<p class="dim">The engine grades each finished move.</p>'}
  ${hint && a ? `<ol>${a.best_moves.map((b) => `<li><strong>${esc(b.piece)}</strong>: ${esc(b.idea)} <span class="dim">${esc(b.why)}</span></li>`).join('')}</ol>` : a && !over && !sel && s.judge == 'human' ? '<button id="hint">Show the best next moves</button> <span class="dim">costs a little Elo</span>' : ''}`;
}
const note = (l, r = 2) => `<label>${l}<textarea id="note" rows="${r}"></textarea></label>`, mic = '<button data-mic>Dictate</button>';
const more = () => `<p><a href="/api/transcript?id=${s.id}" target="_blank">Transcript</a>${s.result && s.backend == 'live' ? ` · <a href="/api/export?id=${s.id}" download="ai-chess-${s.id}.json">Download this game to share</a><br><span class="dim">Your name is left out, but everything you typed is included.</span>` : ''}</p>`;
function review(r) {
  const P = r.parts, pc = (x) => Math.round(x * 100) + '%', me = s.judge == 'human';
  if (P) return `<h3>${me ? 'Your review' : 'Review of the computer player'}</h3><p>${esc(r.review)}</p><p>Understanding ${pc(P.understanding)}, steering ${pc(P.decisions)}. ${r.elo_after ? `<strong>Elo ${r.elo_before} → ${r.elo_after}</strong>` : 'This game was unrated.'}</p>`;
  if (s.recap != null && !r.review_error) return '<p class="dim dots">The engine is reviewing the game</p>';
  if (!me) return r.review_error ? `<p class="bad">${esc(r.review_error)}</p>` : '<p class="dim dots">The computer is explaining the program</p>';
  return `${r.review_error ? `<p class="bad">The review failed: ${esc(r.review_error)}</p>` : ''}<p class="ask">Last question: how does the finished program work?</p>${note('In your own words', 4)}<div class="row"><button class="go" data-recap>Send and get my Elo</button><button data-skip>Skip (unrated)</button>${mic}</div>`;
}
function turn() {
  const T = $('turn'), m = s.moves.at(-1), st = s.status, r = s.result, v = sel && s.moves[sel - 1];
  const key = [s.id, st, s.moves.length, m?.reexplained, r?.review, r?.review_error, s.recap, s.stopped, sel, s.error].join();
  if (key == turnKey) return;
  turnKey = key;
  const head = (x, t) => `<h2>${icon(x.piece)}${t}</h2>`;
  T.className = sel ? 'think' : { thinking: 'think', stalemate: 'lost', error: 'lost', checkmate: 'won' }[st] || '';
  if (v) {
    const can = s.judge == 'human' ? st != 'thinking' : s.stopped || r;
    T.innerHTML = `${head(v, `Move ${v.n}: ${v.piece}`)}<p>${esc(v.explanation)}</p>${v.answer ? `<p><strong>Answer:</strong> ${esc(v.answer)}</p>` : ''}${v.comment ? `<p><strong>Note:</strong> ${esc(v.comment)}</p>` : ''}${v.rating && v.piece != 'king' ? `<p class="dim">Rated ${RATED[v.rating]}${v.captured ? `. Captured: ${esc(v.captured)}` : ''}</p>` : ''}
      <div class="row"><button class="go" data-sel="0">Back to now</button>${can && (v.rating || v.piece == 'king') && !(r && v == m) ? `<button data-rw="${v.n}">${s.judge == 'human' ? 'Rewind to here' : 'Take over from here'}</button>` : ''}</div>`;
    return;
  }
  if (s.judge != 'human' && !r) {
    T.innerHTML = s.stopped ? '<h2>Stopped</h2><p>Continue, or choose a move in the list to take over from there.</p><div class="row"><button class="go" data-p="/api/retry">Continue</button></div>'
      : st == 'error' ? `<h2>The game paused</h2><p>${esc(s.error)}</p><div class="row"><button class="go" data-p="/api/retry">Try again</button></div>`
      : `<h2 class="dots">${st == 'thinking' ? 'White is thinking' : esc(plain(s.player)) + ' is deciding'}</h2>${m ? `<p>Move ${m.n}, ${m.piece}: ${esc(m.piece == 'pawn' ? m.args.question : m.explanation)}</p>` : ''}<div class="row"><button data-p="/api/stop">Stop the game</button></div>`;
  } else if (st == 'thinking') T.innerHTML = '<h2 class="dots">White is thinking</h2><p class="dim">This usually takes 10 to 30 seconds.</p>';
  else if (st == 'error') T.innerHTML = `<h2>The game paused</h2><p>${esc(s.error)}</p><div class="row"><button class="go" data-p="/api/retry">Try again</button><button data-go="setup">Check the setup</button></div>`;
  else if (st == 'awaiting_answer') T.innerHTML = `${head(m, 'A pawn asks you')}<p class="ask">${esc(m.args.question)}</p><p>${esc(m.explanation)}</p><p class="dim">${esc(m.args.why_it_matters)}</p><div class="opts">${m.args.options.map((o) => `<button data-opt="${esc(o)}">${esc(o)}</button>`).join('')}</div>${note('Your answer')}<div class="row"><button class="go" data-ans>Send answer</button><button data-conf>I don't understand the question</button>${mic}</div>`;
  else if (st == 'awaiting_approval') T.innerHTML = `${head(m, m.piece == 'king' ? 'Ready for the final run?' : 'The queen asks to run a command')}<p>${esc(m.explanation)}</p>${m.piece == 'queen' ? `<span class="cmd">${esc(m.args.command)}</span>` : ''}<p class="dim">Expected: ${esc(m.expected)}</p>${note('Note to White (optional)')}<div class="row"><button class="go" data-ok="1">${m.piece == 'king' ? 'Go for checkmate' : 'Run it'}</button><button class="no" data-ok="">${m.piece == 'king' ? 'Not yet' : "Don't run it"}</button>${mic}</div>`;
  else if (st == 'awaiting_rating') T.innerHTML = `${head(m, `The ${m.piece} ${m.piece == 'queen' ? 'ran a command' : DOES[m.piece]}`)}<p>${esc(m.explanation)}</p><p class="dim">Why now: ${esc(m.why)}</p>${note('Tell White something (optional)')}<label>Next piece<select id="next"><option value="">White chooses</option>${s.legal.map((p) => `<option value="${p}">${p}: ${DOES[p]}</option>`).join('')}</select></label><div class="row"><button class="go" data-r="clear">Clear, go on</button><button data-r="unclear">Explain it more simply</button><button class="no" data-r="not_wanted">Not what I wanted</button>${mic}</div>`;
  else T.innerHTML = `${head({ piece: 'king' }, st == 'checkmate' ? 'Checkmate: the king is found' : 'Stalemate: no repairs left')}<p>${st == 'checkmate' ? 'The program runs and passes every check.' : 'The last run still failed. You can go back and try another line.'} Clear moves: ${Math.round(r.clarity * 100)}%. Steps: ${r.steps}.</p>${r.rewind_to != null ? `<p>The position was healthiest after move ${r.rewind_to}.</p><div class="row"><button data-rw="${r.rewind_to}">Rewind to move ${r.rewind_to}</button></div>` : ''}${review(r)}${home?.setup.sharing.available && !home.setup.sharing.asked && r.parts ? sharing(home.setup.sharing) : ''}${more()}`;
}
function players() {
  const me = s.judge == 'human', over = !!s.result, lost = s.captures;
  $('black').innerHTML = `<span class="av">${icon('pawn')}</span>${esc(plain(s.player))} <span class="dim">${s.result?.elo_after ?? s.elo}${me ? '' : ', computer'}</span>${s.clock != null && !over ? `<span class="clock">${s.clock} repair${s.clock == 1 ? '' : 's'} left</span>` : `<span class="tray" title="Captured pieces">${lost.slice(-10).map((c) => icon(c.piece)).join('')}</span>`}`;
  $('white').innerHTML = `<span class="av">${icon('knight')}</span>White <span class="dim">${esc(s.models?.player || 'scripted')}</span><span style="margin-left:auto">${over ? (s.status == 'checkmate' ? 'Checkmate' : 'Stalemate') : `<span class="dim">at best</span> mate in ${s.mate_in}`}</span>`;
}
function show(n) {
  if (s?.id != n.id) { $('board').innerHTML = ''; sel = null; filesKey = turnKey = ''; fileName = ''; }
  s = n; localStorage.game = s.id; $('page').hidden = true; $('game').hidden = false; $('game').dataset.tab ||= 'play'; $('where').textContent = s.title;
  draw(); poll();
}
function draw() { players(); board(); turn(); moves(); engine(); term(); loadFiles(); }
function poll() {
  clearTimeout(timer);
  const m = s.moves.at(-1), fast = s.status == 'thinking' || (m && m.exit != null && !m.advice) || (s.recap != null && s.result && !s.result.review && !s.result.review_error) || (s.judge != 'human' && !s.stopped && !s.result?.review);
  timer = setTimeout(async () => {
    if (!s) return;
    const id = s.id;
    try { if (!busy) { const n = await api('/api/state?id=' + id); if (s?.id == id && !busy) { show(n); return; } } } catch { fail('Lost contact with the app. Is it still running?'); }
    if (s) poll();
  }, fast ? 1000 : 5000);
}

/* ---------- clicks ---------- */
async function click(b) {
  const d = b.dataset, val = () => $('note')?.value || '';
  if (d.go) return { setup, rules }[d.go]();
  if (d.who) { who = d.who; document.querySelectorAll('[data-who]').forEach((x) => x.classList.toggle('on', x == b)); $('fme').hidden = who != 'me'; $('fpc').hidden = who == 'me'; return; }
  if (d.tab) { $('game').dataset.tab = d.tab; document.querySelectorAll('#tabs button').forEach((x) => x.classList.toggle('on', x == b)); if (d.tab == 'code') code(); return; }
  if (d.file) { fileName = d.file; return code(); }
  if (d.sel) { sel = +d.sel || null; if (sel == s.moves.length && !s.result) sel = null; return draw(); }
  if (d.opt != null) { $('note').value = d.opt; document.querySelectorAll('.opts button').forEach((x) => x.classList.toggle('on', x == b)); return $('note').focus(); }
  if ('ans' in d) return val().trim() ? send('/api/answer', { answer: val() }) : fail('Choose an option or type an answer.');
  if ('conf' in d) return send('/api/confused', { comment: val() });
  if (d.ok != null) return send('/api/approve', { ok: !!d.ok, comment: val() });
  if (d.r) return send('/api/rate', { rating: d.r, comment: val(), next_piece: $('next').value });
  if (d.rw) return send('/api/rewind', { move: +d.rw, player: localStorage.name || '' });
  if (d.p) return send(d.p);
  if ('recap' in d) return val().trim() ? send('/api/recap', { text: val() }) : fail('Write a sentence or two first.');
  if ('skip' in d) return send('/api/recap', { text: '' });
  if ('mic' in d) return dictate(b);
  if (d.save) { const u = document.querySelector(`[data-url=${d.save}]`), k = document.querySelector(`[data-key=${d.save}]`); await api('/api/setup/connection', { id: d.save, ...(u ? { url: u.value } : {}), ...(k.value ? { key: k.value } : {}) }); return setup('Saved.'); }
  if (d.share != null) { const h = (await api('/api/setup/sharing', { on: d.share == '1' })).sharing; if (s) { home.setup.sharing = h; turnKey = ''; return turn(); } return setup('Your choice is saved.'); }
  switch (b.id) {
    case 'home': return start();
    case 'new': if (who == 'me') localStorage.name = $('name').value; return send('/api/new', { model: who == 'pc' ? $('model').value : null, player: $('name').value, level: $('level').value, problem: $('prob').value });
    case 'cont': return show(await api('/api/state?id=' + localStorage.game));
    case 'hint': hintAt = s.moves.length; return send('/api/hint');
    case 'saveroles': await api('/api/setup/roles', { roles: lineup() }); return setup('The line-up is saved.');
    case 'recommended': await api('/api/setup/recommended', {}); return setup('The recommended line-up is back.');
    case 'testroles': return testAll();
    case 'delshared': await api('/api/setup/delete-shared', {}); return setup('Your shared games are deleted.');
  }
}
function dictate(b) {
  const R = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!R) return fail('This browser has no dictation. Your computer may have its own: on a Mac, press the microphone key.');
  const r = new R(); b.textContent = 'Listening…';
  r.onresult = (v) => { const n = $('note'); if (n) n.value = (n.value + ' ' + v.results[0][0].transcript).trim(); };
  r.onerror = (v) => fail('Dictation failed: ' + v.error); r.onend = () => (b.textContent = 'Dictate'); r.start();
}
document.addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) click(b).catch(fail); });
start().catch(fail);
