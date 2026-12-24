'use strict';
const $ = (i) => document.getElementById(i);
const esc = (t) => String(t ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const icon = (p) => `<svg class="pc ${p}" aria-hidden="true"><use href="#${p}"/></svg>`;
const DOES = { pawn: 'asks you', knight: 'searches the files', bishop: 'reads a file', rook: 'writes code', queen: 'wants to run a command', king: 'final run' };
const ABOUT = { pawn: 'asks you a question', knight: 'searches files', bishop: 'reads a file', rook: 'writes the program', queen: 'runs a command, if you allow it', king: 'is found when the program passes every check' };
const MARK = { best: '★', good: '✓', inaccuracy: '?!', mistake: '?', blunder: '??' };
const RATED = { clear: 'clear', unclear: 'unclear', not_wanted: 'not wanted' };
const plain = (p) => p.replace(/^model:/, '');
let s = null, more_files = [], extra = '', home = null, sel = null, files = null, fileName = '', filesKey = '', turnKey = '', hintAt = -1, adv = null, busy = false, visit = 0, sentAt = -1, timer, set = null, who = 'me';

const LATE = Error('This page came too late: you already went somewhere else.');
async function api(path, body) {
  const recorded = Demo.canned(path); if (recorded) return structuredClone(recorded);
  if (window.PHONE) return Phone(path, body);
  const r = await fetch(path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {});
  const j = await r.json();
  if (!r.ok) throw Error(j.error);
  return j;
}
const fail = (e) => { if (e == LATE) return; $('err').textContent = e ? e.message || e : ''; if (e) scrollTo(0, 0); };
async function send(path, body = {}) {
  if (s?.demo) return fail('This is a demo. Choose "Play it myself" to start a real game.');
  if (busy) return sentAt == visit ? null : fail('The AI is still working on your last click. Try again in a moment.');
  busy = true; sentAt = visit; fail('');
  const by = forced; // ended by force meanwhile: whatever still comes back is ignored
  const typed = Object.fromEntries([...document.querySelectorAll('#turn textarea')].map((e) => [e.id, e.value]));
  document.querySelectorAll('#turn button').forEach((b) => (b.disabled = true));
  try { sel = null; const n = await api(path, { id: s?.id, ...body }); if (by != forced) return; if (sentAt == visit) { turnKey = ''; show(n); } }
  catch (e) { if (by != forced) return; if (sentAt == visit) { turnKey = ''; if (s) show(s); for (const k in typed) if ($(k)) $(k).value = typed[k]; } fail(e); }
  busy = false;
}

/* ---------- start, rules and setup pages ---------- */
/* Every page and game has a place in the browser's history, so Back and Forward work as on any website.
   Pages with a lot of typing are kept as they were. */
const KEEP = ['own', 'next', 'saved', 'advanced'];
let place = null, kept = {};
async function get(path) { // an answer to an earlier click is ignored once you are on another page
  const at = visit, x = await api(path);
  if (at != visit) throw LATE;
  return x;
}
async function get0(path, body) { const at = visit, x = await api(path, body); if (at != visit) throw LATE; return x; }
function goTo(name, arg = null) {
  const key = name + (name == 'game' || name == 'demo' ? arg : '');
  if (place?.key == key) { place.arg = arg; history.replaceState(place, ''); return; }
  leave();
  const depth = place ? place.depth + 1 : 0;
  place = { name, arg, key, depth };
  for (const d in kept) if (d >= depth) delete kept[d];
  history[depth ? 'pushState' : 'replaceState'](place, ''); $('back').hidden = !depth;
}
function leave() {
  if (place && KEEP.includes(place.name)) kept[place.depth] = { key: place.key, nodes: [...$('page').childNodes], where: $('where').textContent, ownRules, adv };
}
async function reopen(to) {
  leave(); clearTimeout(timer); Demo.stop(); visit++; s = null; place = to; $('back').hidden = !to.depth;
  const k = kept[to.depth];
  if (k?.key == to.key) {
    page('', k.where, to.name, to.arg); $('page').append(...k.nodes); ({ ownRules, adv } = k);
    for (const [b, text] of [['plan', 'planmsg'], ['mkown', 'ownmsg']]) if ($(b)) { $(b).disabled = false; $(text).textContent = ''; }
    return;
  }
  const open = { start, games: pastGames, rules, privacy, setup: () => setup(), advanced: () => advanced(), own: () => own(), next: () => own(to.arg), engine: () => engineRoom(to.arg), game: async () => show(await get('/api/state?id=' + to.arg)), demo: () => Demo.play(to.arg) }[to.name];
  try { await (open || start)(); } catch (e) { if (e == LATE) return; await start(); fail(e); }
}
addEventListener('popstate', (e) => { if (e.state?.key) reopen(e.state).catch(fail); });
function page(html, where, name, arg) {
  if (!Demo.paging()) { goTo(name, arg); Demo.stop(); }
  visit++; clearTimeout(timer); s = null; filesKey = ''; closeOver(); $('game').hidden = $('looks').hidden = $('stopnow').hidden = true; $('page').hidden = false; $('page').innerHTML = html; $('where').textContent = where; fail(''); scrollTo(0, 0);
}
const OUT = { checkmate: ['ok', 'King found'], stalemate: ['bad', 'Stalemate'] };
async function pastGames() {
  const all = (await get('/api/games')).games, day = (i) => `${i.slice(0, 4)}-${i.slice(4, 6)}-${i.slice(6, 8)} ${i.slice(9, 11)}:${i.slice(11, 13)}`;
  const table = (rows) => `<div class="scroll"><table class="past"><tr><th>When</th><th>Problem</th><th>Player</th><th>Result</th><th class="num">Moves</th><th></th></tr>${rows.map((g) => `<tr><td class="dim">${day(g.id)}</td><td>${esc(g.title)}</td><td>${esc(plain(g.player))}${g.human ? '' : ' <span class="dim">computer</span>'}</td><td>${g.outcome ? `<span class="${OUT[g.outcome][0]}">${OUT[g.outcome][1]}</span>${g.elo ? ` <span class="dim">Elo ${g.elo}</span>` : ''}` : `<span class="dim">${g.ended ? 'Ended' : 'Not finished'}</span>`}</td><td class="num">${g.moves}</td><td><button data-open="${g.id}">${g.outcome ? 'Review' : 'Open'}</button></td></tr>`).join('')}</table></div>`;
  const mine = all.filter((g) => !g.training), taught = all.filter((g) => g.training);
  page(`<h1>Past games</h1><p class="lead">Open a game to go through it again: tap a move to see the board, the code and the engine's grade at that moment.</p>${mine.length ? `<div class="card">${table(mine)}</div>` : '<div class="card"><p>No games yet.</p></div>'}
  ${taught.length ? `<details class="card" style="margin-top:14px"><summary><strong>Games the engine learned from</strong> <span class="dim">${taught.length} between computers</span></summary>${table(taught)}</details>` : ''}<div class="row"><button data-go="start">Start page</button></div>`, 'Past games', 'games');
}
/* The public leaderboard is a page on GitHub. The player sees every word before it leaves. */
const REPO = 'https://github.com/tarakramr99-rgb/AI-chess';
async function publish() {
  const c = await get('/api/card?id=' + s.id), text = 'The game below was played with AI-chess.\n\n```json\n' + JSON.stringify(c) + '\n```\n', url = `${REPO}/issues/new?title=${encodeURIComponent('Leaderboard: ' + c.problem)}`, full = url + '&body=' + encodeURIComponent(text), d = document.createElement('dialog');
  d.innerHTML = `<h2>Put this game on the public board</h2><p>You need a free GitHub account. Its name becomes ${c.computer ? 'the sender' : 'your name on the board'}. GitHub runs the program again and works out the Elo.</p><p><strong>Everyone can read this:</strong></p><pre class="cmd">${esc(JSON.stringify(c, null, 1).replace(/\\n/g, '\n'))}</pre><p class="dim">Nothing you typed is in it. You can take an entry back by asking on the same page.</p>
  <div class="row"><a class="btn go" target="_blank" rel="noopener" href="${esc(full.length < 7800 ? full : url)}">Open GitHub</a><button value="">Close</button></div>${full.length < 7800 ? '<p class="dim">Then press Create there.</p>' : '<p class="dim">The text is copied when you press Open GitHub. Paste it there, then press Create.</p>'}`;
  d.onclick = (e) => { if (e.target.closest('a') && full.length >= 7800) navigator.clipboard?.writeText(text).catch(() => {}); if (e.target.closest('button')) { e.stopPropagation(); d.close(); } };
  d.onclose = () => d.remove(); document.body.append(d); d.showModal();
}
const pieceList = () => `<div class="pieces">${Object.keys(ABOUT).map((p) => `${icon(p)}<div><strong>${p[0].toUpperCase() + p.slice(1)}</strong> ${ABOUT[p]}</div>`).join('')}</div>`;
const MODES = { me: ['pawn', 'Play', 'Safe standard rules. Just start.'], pc: ['knight', 'Watch', 'See demos, or a computer play.'], make: ['rook', 'Create', 'Your own code, rules and models.'] };
async function start() {
  home = window.PHONE && Phone.first() || await get('/api/home'); // on a phone the menu is there before the engine
  $('quit').hidden = !home.app;
  const st = home.setup, ready = st.practice || st.ready;
  page(`<div class="two"><div><h1>Find the missing king</h1><p class="lead">An AI solves a coding problem in front of you, one chess move at a time. You decide where it goes.</p>
  <div class="modes">${Object.entries(home.phone ? { ...MODES, pc: ['knight', 'Watch', 'See three demo games.'], make: ['rook', 'Create', 'Your own rules.'] } : MODES).map(([k, [p, t, x]]) => `<button data-who="${k}" class="${who == k ? 'on' : ''}">${icon(p)}<strong>${t}</strong><span>${x}</span></button>`).join('')}</div>
  <div class="card">
  <div data-for="pc"><h2>Demo games</h2><p class="dim">Recorded, no AI needed. Turn the sound on.</p><div class="row"><button data-demo="win">A win</button><button data-demo="comeback">Repair, then win</button><button data-demo="stalemate">A stalemate</button>${home.phone ? '' : '<button data-demo="create">Create your own</button>'}</div><h2 style="margin-top:18px" ${home.phone ? 'hidden' : ''}>Or let a computer play now</h2></div>
  <div data-for="make">${home.phone ? '' : '<div class="row" style="margin-top:0"><button data-go="own" class="go">Build or fix my own thing</button><button data-go="advanced">Choose what each piece may do</button><button data-go="setup">Choose the models</button><button data-learned>What the engine learned</button></div><p style="margin-top:10px"><button data-demo="create">Show me how: a 2-minute demo</button></p>'}${home.phone ? '<div class="row" style="margin-top:0"><button data-go="advanced">Choose what each piece may do</button><button data-learned>What the engine learned</button></div>' : ''}
  <p class="dim" style="margin-top:8px">${home.custom_rules ? '<strong>Your own rules are on</strong> for games you start here.' : 'The standard rules are on until you change them.'} These games are unrated if you change something.</p></div>
  <div data-for="me"><label>Your name<input id="name" maxlength="30" autocomplete="nickname" value="${esc(localStorage.name || '')}"></label></div>
  <div data-for="me make"><label>Coding experience (sets how things are explained)<select id="level"><option value="beginner">New to coding</option><option value="some">Some experience</option><option value="expert">Experienced</option></select></label></div>
  <div id="live"><div data-for="pc"><label>Model in your seat<select id="model">${home.seats.map((m) => `<option>${esc(m)}</option>`).join('')}</select></label></div>
  <label>Problem<select id="prob"></select></label><p id="aim" style="margin-top:8px;font-weight:600"></p>
  <details style="margin-top:6px"><summary class="dim">The exact task</summary><div class="dim task" id="what"></div></details>
  ${ready ? '' : `<p class="bad" style="margin-top:12px"><strong>One more thing before a real game:</strong> finish the setup.</p><div class="row"><button class="go" data-go="setup">Open setup</button></div>`}
  <div class="row"><button class="go" id="new" ${ready ? '' : 'disabled'}>Start game</button>${localStorage.game ? '<button id="cont">Continue last game</button>' : ''}<button data-go="games">Past games</button></div>
  <p class="dim" style="margin-top:10px">${st.practice ? 'Practice mode: scripted pieces, no AI.' : home.phone ? 'Real games use your own AI key.' : 'Real games use your own AI account or computer.'}${home.phone ? ` <button class="link" data-practice="${st.practice ? '' : 1}">${st.practice ? 'Play with real AI' : 'Try it without AI'}</button>` : ''}</p></div></div></div>
  <div class="stack"><div class="card"><h2>Your search party</h2>${pieceList()}</div>
  <div class="card"><h2>Leaderboard</h2>${home.board.length ? `<table><tr><th>Player</th><th class="num">Elo</th><th class="num">Rated games</th></tr>${home.board.map((r) => `<tr><td>${esc(plain(r.player))}${r.player.startsWith('model:') ? ' <span class="dim">computer</span>' : ''}</td><td class="num">${r.elo}${r.games < home.provisional ? '?' : ''}</td><td class="num">${r.games}</td></tr>`).join('')}</table><p class="dim">? = provisional, fewer than ${home.provisional} rated games.</p>` : '<p class="dim" style="margin-top:6px">No rated games yet. People and computers share one scale.</p>'}<p class="dim" style="margin-top:8px">This list stays on your device. <a href="${REPO}/tree/leaderboard" target="_blank" rel="noopener">The public board</a></p></div></div></div>`, '', 'start');
  mode();
}
function mode() { // show only what belongs to Play, Watch or Create
  document.querySelectorAll('[data-who]').forEach((x) => { x.classList.toggle('on', x.dataset.who == who); x.setAttribute('aria-pressed', x.dataset.who == who); });
  document.querySelectorAll('[data-for]').forEach((x) => (x.hidden = !x.dataset.for.split(' ').includes(who)));
  $('live').hidden = home.phone && who == 'pc';
  $('prob').innerHTML = home.problems.map((p) => `<option value="${esc(p.id)}" ${p.id == pick ? 'selected' : ''}>${esc(p.title)}${p.own ? ' (yours)' : ` (level ${p.elo})`}</option>`).join('');
  what();
}
function what() {
  const p = home.problems.find((x) => x.id == $('prob').value);
  pick = p.id; $('aim').textContent = p.goal; $('what').innerHTML = (p.own ? [['The king is found when', ...p.points, ...p.checks.map((x) => 'this command succeeds: ' + x)], p.protected.length && ['Files White must not change', ...p.protected]].filter(Boolean) : p.task || [['Job', p.statement]]).map(([t, ...x]) => `<strong>${esc(t)}</strong>${x.length > 1 ? list(x.map(esc)) : `<p>${esc(x[0])}</p>`}`).join('');
}
let pick = '';
const area = (id, label, help, v = '', rows = 2) => `<label>${label}<textarea id="${id}" rows="${rows}" spellcheck="false" aria-describedby="${id}h">${esc(v)}</textarea></label><p class="dim" id="${id}h">${help}</p>`;
const HOW_FAR = {
  plan: ['A plan', ['PLAN.md says in plain words what will change, and where', 'I agree with the plan']],
  first: ['A first working version', ['The main thing works once', 'I can try it myself', 'What is still missing is written down']],
  solid: ['Finished and tested', ['It does everything I asked for', 'Errors are handled', 'There are tests for the new parts']],
  clean: ['Cleaned up and explained', ['It still does the same as before', 'The code is easier to read', 'The README is up to date']],
};
let ownRules = null; // the rules a model suggested for this project
const sayRules = (r) => [r.pawn_look && 'Pawns may look at files before they ask', r.ask_first.length && `Wait for your OK: ${r.ask_first.join(', ')}`, r.off.length && `Switched off: ${r.off.join(', ')}`,
  r.blocked.length && `Blocked commands: ${r.blocked.join(', ')}`, r.allowed.length && `Only these commands: ${r.allowed.join(', ')}`, `${r.repairs} repairs`, `Explanations of up to ${r.words} words`, Object.keys(r.prompts || {}).length && `Your own instructions: ${Object.keys(r.prompts).join(', ')}`].filter(Boolean);
async function own(from) {
  ownRules = null;
  home ||= await get('/api/home');
  const wide = 'style="max-width:720px"', dict = window.PHONE && !canDictate ? '' : '<button data-mic="wish">Dictate</button>';
  page(`<h1>${from ? 'Next goal' : 'Build or fix something of your own'}</h1><p class="lead">${from ? 'Go on from where this game ended.' : 'White works on a copy. Your project is never changed, and at the end you download the result.'}</p>
  <div class="card step" ${wide}><b>1</b><div><h2>Say what you want</h2>
  ${area('wish', 'In your own words', 'One sentence is enough. An AI turns it into a goal, a checklist and fitting rules. You can change everything.', '', 3)}
  <label ${from ? 'hidden' : ''}>Your project (leave empty to start a new one)<input id="osrc" placeholder="~/projects/my-app or https://github.com/name/my-app" spellcheck="false"></label>
  <div class="row"><button class="go" id="plan">Prepare it for me</button>${dict}<button id="myself">I'll fill it in myself</button></div><p id="planmsg" role="status" class="dim" style="margin-top:8px"></p>
  <p class="dim" style="margin-top:8px"><strong>Your words and code go to the AI service you chose in Setup.</strong> Files that look like passwords or keys are left out, but check for yourself.</p>${home.setup.sharing.available && home.setup.sharing.on ? `<div class="warnbox"><p><strong>You opted in to sharing.</strong> When a game on this project ends, the code that White read or changed is sent to the AI-chess project too, with everything you typed.</p><label class="ck"><input type="checkbox" id="oprivate">Keep this project private: send nothing from it</label><p class="dim">Only share code that you are allowed to pass on.</p></div>` : '<p class="dim" style="margin-top:8px">Nothing from this project is sent to the AI-chess project.</p>'}</div></div>
  <div class="card step" ${wide} id="step2" hidden><b>2</b><div><h2>Check the setup</h2><p id="owhy" class="ok" style="margin-top:6px"></p>
  <label>Short name<input id="oname" maxlength="40"></label>
  ${area('ogoal', 'Goal', 'One short sentence. It stays on the screen while you play.', '', 2)}
  <label>How far do you want to get?<select id="ofar"><option value="">My own list</option>${Object.entries(HOW_FAR).map(([k, [t]]) => `<option value="${k}">${t}</option>`).join('')}</select></label>
  ${area('opoints', 'The king is found when I confirm these points, one per line', 'You tick them off at the end. The engine says what it sees, and you decide.', '', 4)}
  ${area('ochecks', 'And when these commands succeed, one per line (optional)', 'The computer checks these itself. For example <strong>python3 -m unittest</strong> or <strong>node --test</strong>.')}
  <details style="margin-top:12px"><summary>More: protected files, packages, rules</summary>
  ${area('oprot', 'Files White must not change, one pattern per line', 'Protect your tests, so that White cannot win by changing them.', from ? from.protected.join('\n') : 'tests/*\ntest_*')}
  <label ${from ? 'hidden' : ''}>Folder of its Python environment, if it needs packages<input id="otools" placeholder="~/projects/my-app/.venv" spellcheck="false"></label><p class="dim">The locked folder has no internet and can't install anything.</p>
  ${area('onotes', 'Notes for White, like a CLAUDE.md', 'Scope, style, what to leave alone. White and every piece read this before each move. A CLAUDE.md or AGENTS.md in your project is read too.', '', 4)}
  <p style="margin-top:10px"><strong>Rules for this project</strong></p><ul id="orules"></ul></details>
  <div class="row"><button class="go" id="mkown">Save and get ready</button><button id="home2">Cancel</button></div><p id="ownmsg" role="status"></p></div></div>`, 'My own project', from ? 'next' : 'own', from);
  $('mkown').dataset.game = from?.game || '';
  $('ofar').onchange = () => { const x = HOW_FAR[$('ofar').value]; if (x) $('opoints').value = x[1].join('\n'); };
}
async function step2(p) {
  if (!p && !ownRules) ownRules = (await api('/api/rules')).rules;
  if (p) {
    ownRules = p.rules; $('oname').value = p.name; $('ogoal').value = p.goal; $('opoints').value = p.points.join('\n'); $('ochecks').value = p.checks.join('\n'); $('owhy').textContent = p.why; $('onotes').value = p.notes;
    $('oprot').value = [...new Set([...$('oprot').value.split('\n'), ...p.protected])].filter(Boolean).join('\n');
  } else if (!$('ogoal').value) $('ogoal').value = $('wish').value;
  $('orules').innerHTML = sayRules(ownRules).map((x) => `<li>${esc(x)}</li>`).join('') + '<li class="dim">To choose them yourself, set Advanced rules first and then fill this page in yourself.</li>';
  $('step2').hidden = false; $('step2').scrollIntoView({ behavior: 'smooth' });
}
let planned = 0; // a plan that comes back too late is ignored
async function makePlan() {
  const b = $('plan'), at = visit, by = ++planned; b.disabled = true; $('planmsg').textContent = 'Reading your words and preparing the game. This takes up to a minute…'; fail('');
  try { const p = await api('/api/plan', { wish: $('wish').value, source: $('osrc').value, game: $('mkown').dataset.game }); if (at == visit && by == planned) await step2(p); } catch (e) { if (at == visit && by == planned) fail(e); }
  if (at == visit && $('plan')) { b.disabled = false; $('planmsg').textContent = ''; }
}
async function makeOwn() {
  const b = $('mkown'), v = (i) => $(i).value, at = visit;
  b.disabled = true; $('ownmsg').textContent = 'Copying the project and trying the commands once…'; fail('');
  try {
    const p = await api('/api/project', { game: b.dataset.game, private: !!$('oprivate')?.checked, name: v('oname'), notes: v('onotes'), rules: ownRules, source: v('osrc'), goal: v('ogoal'), points: v('opoints').split('\n'), checks: v('ochecks').split('\n'), protected: v('oprot').split('\n'), tools: v('otools') });
    if (at != visit) return; // you went on to something else; the game is in the list
    pick = p.id; if (who == 'pc') who = 'me';
    page(`<h1>Your game is saved</h1><p class="lead">${esc(p.title)}</p><div class="card" style="max-width:720px"><p>From now on it is in the problem list. Play it yourself, or watch a computer play it.</p>${p.left_out.length ? `<details><summary>${p.left_out.length} files were left out</summary><p class="dim">${p.left_out.map(esc).join('<br>')}</p></details>` : ''}
    ${!p.before ? '<p>You win when you confirm every point on your list.</p>' : `<h3 style="margin-top:12px">The commands before the game</h3><pre class="cmd">${esc(p.before)}</pre>${p.already_passes ? '<p class="bad">They already succeed, so they do not show that the goal is reached. Your own points decide.</p>' : '<p>They fail now, as they should. If a command fails because of a mistake in the command itself, correct it first: White cannot repair that.</p>'}`}
    <div class="row"><button class="go" data-own="me">Play it</button><button data-own="pc">Watch a computer play it</button></div>
    <p style="margin-top:14px"><strong>First time?</strong> One game between computers shows whether the goal can be reached, in how many steps and at what cost. It takes a few minutes and is only a rough guide.</p><div class="row"><button data-bench="${esc(p.id)}">Play one benchmark game${home?.setup.practice ? '' : ' (about $0.40 to $0.70)'}</button></div></div>`, 'My own project', 'saved');
  } catch (e) { if (at != visit) return; b.disabled = false; $('ownmsg').textContent = ''; fail(e); }
}
async function advanced(note = '', r) {
  adv = r ? { ...adv, rules: r } : await get('/api/rules');
  const x = adv.rules, box = (g, p, l) => `<label class="ck"><input type="checkbox" data-${g}="${p}" ${x[g].includes(p) ? 'checked' : ''}>${l}</label>`;
  page(`<h1>Advanced rules</h1><p class="lead">Decide what each piece may do. The game itself enforces these rules, whatever the AI wants. Games with your own rules are unrated.</p>${note ? `<p class="ok" role="status" style="margin-bottom:12px">${esc(note)}</p>` : ''}<div class="stack">
  <div class="card rule">${icon('pawn')}<div><h2>Pawns</h2><label class="ck"><input type="checkbox" id="rlook" ${x.pawn_look ? 'checked' : ''}>May look before they ask</label><p class="dim">A pawn may list, read or search files once, so its questions fit better. It can never change anything.</p></div></div>
  <div class="card rule">${icon('knight')}<div><h2>Knights, bishops and rooks</h2><p class="dim">Wait for my OK before they act:</p>${box('ask_first', 'knight', 'Knight (search)')}${box('ask_first', 'bishop', 'Bishop (read)')}${box('ask_first', 'rook', 'Rook (write)')}
  <p class="dim" style="margin-top:8px">Not allowed at all:</p>${box('off', 'knight', 'Knight')}${box('off', 'bishop', 'Bishop')}${box('off', 'queen', 'Queen (commands)')}
  ${area('rprot', 'Files no piece may change, one pattern per line', 'For example <strong>tests/*</strong>. If a command changes them anyway, they are put back.', x.protected.join('\n'))}</div></div>
  <div class="card rule">${icon('queen')}<div><h2>Queen</h2>${area('rblock', 'Blocked commands, one per line', 'For example <strong>pip install</strong> or <strong>rm</strong>. This stops honest mistakes; a program can still do the same thing in another way.', x.blocked.join('\n'))}
  ${area('rallow', 'Only allow commands that start with (stricter)', 'For example <strong>python3 solution.py</strong> or <strong>ls</strong>. Leave empty to allow everything that is not blocked.', x.allowed.join('\n'))}</div></div>
  <div class="card rule">${icon('king')}<div><h2>King</h2>${area('rking', 'Extra checks for the final run, one command per line', 'Each must succeed, or it is not checkmate. They come after the problem\'s own checks.', x.king_checks.join('\n'))}
  <label>Repair moves after a failed run<input id="rrep" type="number" min="1" max="10" value="${x.repairs}" style="max-width:110px"></label></div></div>
  <div class="card rule">${icon('knight')}<div><h2>Length of texts</h2><label>Longest explanation, in words<input id="rwords" type="number" min="15" max="200" value="${x.words}" style="max-width:110px"></label><p class="dim">Short texts are easier to follow and use fewer tokens.</p></div></div>
  <div class="card rule">${icon('bishop')}<div><h2>Instructions for each piece</h2><p class="dim">Like a CLAUDE.md for every part. The models know nothing about this game until they read these. Changing them changes how they think, never what they may do.</p>
  ${Object.entries(adv.prompts).map(([k, p]) => `<details class="told"><summary>${esc(p.title)}${x.prompts[k] ? ' <b class="ok">changed</b>' : ''}</summary><textarea data-told="${k}" rows="12" maxlength="8000" aria-label="${esc(p.title)}">${esc(x.prompts[k] || p.text)}</textarea><button data-orig="${k}">Back to the original</button></details>`).join('')}</div></div></div>
  <div class="row"><button class="go" id="saverules">Save rules</button><button id="resetrules">Back to the normal rules</button><button id="home2">Start page</button></div><p class="dim" style="margin-top:8px">New rules count from the next game. Whatever you choose, commands always run in the locked folder, and the queen and king always wait for your OK.</p>`, 'Advanced rules', 'advanced');
}
function readRules() {
  const l = (i) => $(i).value.split('\n'), c = (g) => [...document.querySelectorAll(`[data-${g}]`)].filter((e) => e.checked).map((e) => e.getAttribute('data-' + g));
  return { pawn_look: $('rlook').checked, off: c('off'), ask_first: c('ask_first'), blocked: l('rblock'), allowed: l('rallow'), protected: l('rprot'), king_checks: l('rking'), repairs: +$('rrep').value, words: +$('rwords').value, prompts: Object.fromEntries([...document.querySelectorAll('[data-told]')].map((e) => [e.dataset.told, e.value])) };
}
/* A small picture of the board, with positions that the rules of chess allow. what = [piece, column, row, state]; from and to mark the last move. */
const FIRST = ['rook', 'knight', 'bishop', 'queen', '', 'bishop', 'knight', 'rook'];
function snap(label, moved, o = {}) {
  const away = new Set(moved.map((m) => m[4])), all = [...FIRST.map((p, x) => [p, x, 0, '', p + x]), ...FIRST.map((_, x) => ['pawn', x, 1, '', 'pawn' + x])].filter((q) => q[0] && !away.has(q[4])).concat(moved);
  const at = (x, y) => `left:${x * 12.5}%;top:${(7 - y) * 12.5}%`;
  return `<div class="snap" role="img" aria-label="${label}">${PCT.map((c, y) => c && `<span class="co" style="top:${(7 - y) * 12.5 + .6}%;color:${y % 2 ? '#3d5228' : '#fff'}">${c}</span>`).join('')}
  ${(o.marks || []).map(([x, y]) => `<i class="hl" style="${at(x, y)}"></i>`).join('')}${(o.fog || []).map((y) => `<i class="fog" style="top:${(7 - y) * 12.5}%"></i>`).join('')}${o.fog?.includes(7) ? `<div class="qs">${'<span>?</span>'.repeat(8)}</div>` : ''}
  ${all.map(([p, x, y, c]) => `<div class="${c || ''}" style="${at(x, y)}">${icon(p)}${c == 'taken' ? '<b>×</b>' : ''}</div>`).join('')}</div>`;
}
function rules() {
  const ask = ['pawn', 4, 2, '', 'pawn4'], told = ['pawn', 4, 3, '', 'pawn4'], look = ['bishop', 1, 4, '', 'bishop5'], write = ['rook', 6, 5, '', 'rook7'], gone = ['pawn', 7, 3, '', 'pawn7'], run = ['queen', 5, 6, '', 'queen3'];
  const card = (n, title, text, picture, more = '') => `<li class="how">${picture}<div><h2><b>${n}</b>${title}</h2><p>${text}</p>${more}</div></li>`;
  const chips = (...a) => `<p class="chips">${a.map(([c, x]) => `<span class="${c}">${x}</span>`).join('')}</p>`;
  page(`<h1>How to play</h1><p class="lead">The white king has vanished. An AI plays White and searches for him by solving a coding problem. You play Black. You have no pieces: your moves are your answers and decisions.</p>
  <section class="win">${snap('The golden king stands in the last row, at 100%', [told, look, write, gone, run, ['king', 3, 7, 'found', '']], { marks: [[3, 7]] })}
    <div><h2>${icon('king')}How you win</h2><p>The pieces climb from <strong>0%</strong> to <strong>100%</strong> as the program gets closer to working. When it runs and passes every check, <strong>the king is found: checkmate. You both win.</strong></p>
    <p class="cmd"><span class="ok">PASS</span> the program runs<br><span class="ok">PASS</span> every check is met</p></div></section>
  <h2 class="part">One game, step by step</h2><ol class="hows">
  ${card(1, 'A pawn asks you', 'It wants to know what you need. Pick an answer or use your own words.', snap('A pawn stands at 10% and asks a question', [ask], { marks: [[4, 1], [4, 2]], fog: [4, 5, 6, 7] }), chips(['', 'Simple rules I can read'], ['', 'A smarter program']))}
  ${card(2, 'White moves a piece', 'Each piece has one job. You see what it did, the code and the terminal.', snap('A bishop at 40% reads, a rook at 60% writes', [told, look, gone, write], { marks: [[7, 0], [6, 5]], fog: [6, 7] }), chips(['', 'Knight: search'], ['', 'Bishop: read'], ['', 'Rook: write']))}
  ${card(3, 'You judge the move', 'Clear? Then the game goes on. If it is not what you wanted, the piece is captured and White tries something else.', snap('A rook at 60% is captured', [told, look, gone, ['rook', 6, 5, 'taken', 'rook7']], { marks: [[6, 5]], fog: [6, 7] }), chips(['go', 'Clear, go on'], ['', 'Explain it more simply'], ['no', 'Not what I wanted']))}
  ${card(4, 'You decide what runs', 'The queen runs a command and the king starts the final run. Both wait for your OK.', snap('The queen stands at 80% and waits', [told, look, write, gone, run], { marks: [[5, 6]], fog: [7] }), chips(['go', 'Run it'], ['no', "Don't run it"]))}
  ${card(5, 'No king? Repair it', 'If the final run fails, a faint king shows where he should have been, and the pieces fall back. White gets three repairs. After that it is stalemate, and nobody loses.', snap('A faint king at 100%, and pieces that fell back', [told, look, ['rook', 6, 4, '', 'rook7'], gone, ['queen', 5, 4, '', 'queen3'], ['king', 5, 7, 'faint', '']], {}), '<p class="chips"><span class="lives"><i></i><i></i><i></i> 3 repairs left</span></p>')}
  ${card(6, 'Explain it and get your Elo', 'Say in your own words how the program works. The better you steered and understood, the higher your Elo. Asking for help never lowers it. Hints cost a little.', `<div class="snap elo" role="img" aria-label="Your Elo rises"><svg viewBox="0 0 100 100"><path d="M10 78 30 66 48 70 66 44 90 22"/><circle cx="90" cy="22" r="4"/></svg><strong>640</strong><span>Your Elo</span></div>`)}
  </ol>
  <h2 class="part">Reading the board</h2><div class="hows small">
  <div class="card"><h3>Rows are progress</h3><p>The higher a piece stands, the further the work is. Columns mean nothing, so no square is a wrong one.</p></div>
  <div class="card"><h3>A picture, not real chess</h3><p>Pieces move by the rules of chess, and a pawn steps out of the way first. But White moves several times in a row, and you answer instead of moving.</p></div>
  <div class="card"><h3>The bar is a shared score</h3><p>High means you are both close to a working program that you understand. <strong>Mate in 3</strong> means at least three more moves.</p></div></div>
  <h2 class="part">Your screen, your way</h2><div class="hows small">
  <div class="card"><h3>Focus</h3><p>The calmest one, with a big board. ${window.PHONE ? 'Three tabs at the bottom.' : 'Everything else shares one panel with tabs.'}</p></div>
  <div class="card"><h3>Columns</h3><p>${window.PHONE ? 'Every panel has its own tab.' : 'Code, terminal and moves are all visible beside the board.'}</p></div>
  <div class="card"><h3>All in view</h3><p>${window.PHONE ? 'One long page. Open only the panels you want.' : 'Moves and engine are always visible, with a smaller board.'}</p></div></div>
  <p class="dim" style="margin-top:10px">Change it with the three small pictures at the top of a game.${window.PHONE ? '' : ' Drag a border to resize a panel, double-click the border to reset it, and use the arrow on a panel to fold it.'}</p>
  <h2 class="part">What counts for your Elo</h2><div class="card elos"><p>Three things make up the score: whether the king was found (35%), how well you steered (35%) and how well you explain the program (30%). These events add or take a few points out of 100:</p>
  <table class="ev"><tr><td>King found on the first final run</td><td class="num ok">up to +4</td></tr><tr><td>No mistakes and nothing captured</td><td class="num ok">up to +4</td></tr><tr><td>You stop a mistake with "Not what I wanted"</td><td class="num ok">up to +3 each</td></tr>
  <tr><td>A mistake goes through as clear</td><td class="num bad">-3 each</td></tr><tr><td>A final run fails</td><td class="num bad">-3 each</td></tr><tr><td>A failed final run that nobody had tested</td><td class="num bad">-3</td></tr><tr><td>You go back to an earlier move</td><td class="num bad">-5 each</td></tr><tr><td>You take a hint</td><td class="num bad">-5 each</td></tr></table>
  <p><strong>Never costs anything:</strong> asking for an explanation, a slow AI, many tokens, a lost connection, or ending a stuck game.</p></div>
  <h2 class="part">When you need it</h2><div class="hows small">
  <div class="card"><h3>Something is stuck</h3><p><strong>End or restart</strong> at the top of a game works at once, even if the AI hangs. If White repeats itself, the game stops by itself. An ended game doesn't count.</p></div>
  <div class="card"><h3>One move went wrong</h3><p>Choose an earlier move in the list, then <strong>Rewind to here</strong>. The old game is kept.</p></div>
  <div class="card"><h3>Past games</h3><p>On the start page. Open any game, yours or a computer's, and go through it move by move.</p></div>
  ${window.PHONE ? '' : `<div class="card"><h3>Your files</h3><p>In <strong>Setup</strong>, step 1, choose a folder. Every finished game puts a copy of its files there.</p></div>
  <div class="card"><h3>Your own idea or code</h3><p>Choose <strong>Create</strong>. The demo there shows the rules, the models and a whole game in two minutes.</p></div>`}
  <div class="card"><h3>The public board</h3><p>After a win, <strong>Put it on the public board</strong> opens GitHub. Your program is run again there. You see every word before you send it.</p></div>
  <div class="card"><h3>Sharing</h3><p>${window.PHONE ? 'The phone version never sends your games to the project.' : 'Off until you <strong>opt in</strong> under Setup, step 4. You can opt out and delete what you sent at any time.'}</p></div></div>
  <div class="row"><button class="go" data-go="start">Start a game</button><button data-go="demos">Watch a demo game</button></div>`, 'How to play', 'rules');
}
const dot = (n, ok) => `<b class="${ok ? 'done' : ''}">${ok ? '✓' : n}</b>`;
async function setup(note = '') {
  set = await get('/api/setup');
  const used = [...new Set(Object.entries(set.roles).filter(([k]) => k != 'judge').map(([, r]) => r.connection))], c = set.connections, sh = set.sharing;
  const conn = (x) => {
    const body = x.kind == 'codex'
      ? (x.ready ? '<p class="ok">Codex is installed and signed in.</p>' : `<p class="bad">Codex is not installed or not signed in.</p><p>Follow <a href="https://developers.openai.com/codex/cli" target="_blank" rel="noopener">OpenAI's instructions</a>, then run <span class="cmd">codex login</span></p>`) + '<p class="dim">Uses your own ChatGPT account and its limits. As the model name, enter <strong>default</strong> or one that Codex offers you.</p>'
      : x.kind == 'claude-code'
      ? (set.claude ? '<p class="ok">Claude Code is installed.</p>' : `<p class="bad">Claude Code is not installed.</p><p>Follow <a href="https://code.claude.com/docs/en/setup" target="_blank" rel="noopener">Anthropic's instructions</a>, then run <span class="cmd">claude</span> once in a terminal and sign in.</p>`) + '<p class="dim">Uses your own Claude account and its limits. AI-chess never sees your password.</p>'
      : `${x.url_editable ? `<label>Address<input data-url="${x.id}" value="${esc(x.url)}" placeholder="https://example.com/v1"></label>` : ''}<label>API key${x.needs_key ? '' : ' (usually not needed)'}<input type="password" autocomplete="off" data-key="${x.id}" placeholder="${x.has_key ? 'Saved. Type to replace it.' : 'Paste your key'}"></label>
        ${x.id == 'ollama' ? '<p class="dim">Start Ollama and download a model first. Small models often struggle with this game.</p>' : x.id == 'lmstudio' ? '<p class="dim">In LM Studio, load a model and start the local server.</p>' : `<p class="dim">Calls are billed by that service. ${set.phone ? (location.hostname == 'ai-chess.invalid' ? 'The key is stored only in this app on this device.' : 'This page forgets the key when you close it, so that no other page can read it. Keep it in your password manager.') + ' Set a spending limit for it at the service.' : 'The key is stored only on this computer, in a file only you can read.'}</p>`}<div class="row"><button data-save="${x.id}">Save</button></div>`;
    return `<details class="card" ${used.includes(x.id) && !x.ready ? 'open' : ''}><summary><strong>${esc(x.name)}</strong> <span class="${x.ready ? 'ok' : 'dim'}">${x.ready ? (x.needs_key || ['claude-code', 'codex'].includes(x.kind) ? 'ready' : 'ready when that app is running') : 'not set up'}${used.includes(x.id) ? ', in use' : ''}</span></summary><div style="margin-top:8px">${body}</div></details>`;
  };
  const fix = set.system == 'mac' ? 'Open Terminal, run the line below and accept the installation.<span class="cmd">xcode-select --install</span>' : 'On Ubuntu or Debian, run the line below, then restart the game.<span class="cmd">sudo apt install python3 bubblewrap</span>Ubuntu 24.04 also needs the <a href="https://github.com/tarakramr99-rgb/AI-chess#only-on-ubuntu-2404" target="_blank" rel="noopener">step in the README</a>.';
  page(`<h1>Setup</h1><p class="lead">${set.ready ? 'Everything is ready. You can start a real game.' : 'Work through the steps with a number. A tick means done.'}</p>${note ? `<p class="ok" role="status" style="margin-bottom:12px">${esc(note)}</p>` : ''}<div class="stack">
  <div class="card step">${dot(1, !set.locked)}<div><h2>A safe place to run code</h2>${set.locked ? `<p class="bad">${esc(set.locked)}</p><p>${fix}</p>` : set.phone ? '<p>Programs run inside this app, in a locked page without internet that cannot see your key.</p>' : '<p>Commands run in a locked folder without internet, away from your personal files.</p>'}${set.phone ? '' : `
  <h3 style="margin-top:12px">Where finished programs go</h3><p>The locked folder itself can't be changed, because it keeps your files safe. But when a game ends, AI-chess can put a copy of all its files in a folder you choose. Each game gets its own new folder there, and nothing is overwritten.</p>
  <label>Your folder (empty = keep them only inside the game)<input id="outdir" value="${esc(set.output)}" placeholder="~/Documents/AI-chess" spellcheck="false"></label>
  <div class="row"><button id="saveout">Save</button>${set.system == 'mac' ? '<button id="pickout">Choose a folder…</button>' : ''}</div><p class="dim" style="margin-top:8px">All games are kept in <span class="path">${esc(set.data)}</span></p>`}</div></div>
  <div class="card step">${dot(2, used.every((u) => c.find((x) => x.id == u).ready))}<div><h2>Connect an AI</h2><p>${set.phone ? 'Paste one key. The recommended game uses Anthropic. Signing in with Claude Code or Codex works only in the computer version.' : 'You need one of these. The recommended game uses Claude.'}</p><div class="stack" style="margin-top:10px;gap:8px">${c.map(conn).join('')}</div></div></div>
  <div class="card step">${dot(3, true)}<div><h2>Choose who plays each part</h2><p>The recommended line-up is already chosen. Any other line-up works too, but its games are unrated, so that Elo stays fair.</p>
  <div style="margin-top:10px">${Object.entries(set.role_names).map(([r, n]) => `<div class="role"><span>${esc(n)}</span><select aria-label="Connection for ${esc(n)}" data-rc="${r}">${c.map((x) => `<option value="${x.id}" ${set.roles[r].connection == x.id ? 'selected' : ''}>${esc(x.name)}</option>`).join('')}</select><span class="pick"><select aria-label="Model for ${esc(n)}" data-rs="${r}"></select><input aria-label="Name of the model for ${esc(n)}" data-rm="${r}" value="${esc(set.roles[r].model)}" placeholder="Name of the model" hidden></span></div>`).join('')}</div>
  <div class="row"><button class="go" id="saveroles">Save line-up</button><button id="testroles">Test all connections</button><button id="recommended">Use the recommended line-up</button></div><p class="dim" id="tested" role="status"></p></div></div>
  <div class="card step">${dot(4, sh.asked || !sh.available)}<div><h2>Help improve the game (optional)</h2>${sharing(sh)}</div></div>
  ${set.phone && set.games > 1 ? `<div class="card"><h2>Space</h2><p>${set.games} games are saved on this device, with up to 2 MB each. Your Elo stays when you delete them.</p><div class="row"><button class="no" id="clean">Delete finished games, except the last one</button></div></div>` : ''}</div>`, 'Setup', 'setup');
  Object.keys(set.roles).forEach(menu);
}
/* The menu of models for one role: what its service offers, plus a field for any other name. */
let offers = {};
async function menu(r) {
  const c = document.querySelector(`[data-rc=${r}]`).value, x = document.querySelector(`[data-rs=${r}]`), i = document.querySelector(`[data-rm=${r}]`), at = visit;
  const fill = (all, wait) => {
    const now = i.value; x.innerHTML = [...new Set([now, ...all].filter(Boolean))].map((m) => `<option value="${esc(m)}" ${m == now ? 'selected' : ''}>${esc(m)}</option>`).join('') + (wait ? '<option disabled>Loading the list…</option>' : '') + '<option value="">Another model…</option>';
    i.hidden = !!now; if (!now) x.value = '';
  };
  fill([], true);
  offers[c] ||= api('/api/setup/models', { id: c }).then((q) => q.models).catch(() => { delete offers[c]; return []; });
  const all = await offers[c];
  if (at == visit && document.querySelector(`[data-rc=${r}]`)?.value == c) fill(all);
}
function sharing(h) {
  if (!h.available) return `<p>${set?.phone ? 'The phone version never sends your games.' : 'Automatic sharing is not connected yet.'} You can still download a finished game and send it yourself.</p>`;
  return `<p>May AI-chess send your finished games to the project, to improve its questions, explanations, rules and engine, and perhaps to train models for the game?</p><ul><li><strong>Sent:</strong> everything you type in a game, White's moves, the code and its output, your ratings and score, and a random player code.</li><li><strong>Your own projects too:</strong> the code White read or changed. You get a warning first and can keep each project private.</li><li><strong>Not sent:</strong> your name, API keys, other files, or practice games.</li><li>Games are kept for up to one year. You can stop and delete them here at any time.</li><li>Do not type personal details in a game.</li></ul>
  <div class="row" role="group" aria-label="Sharing"><button data-share="1" aria-pressed="${h.on}" class="${h.on ? 'go' : ''}">Opt in</button><button data-share="0" aria-pressed="${!h.on}" class="${h.on ? '' : 'go'}">Opt out</button>${h.sent ? `<button class="no" id="delshared">Delete my ${h.sent} shared games</button>` : ''}</div><p class="${h.on ? 'ok' : 'dim'}"><strong>${h.on ? 'You are in:' : 'You are out:'}</strong> ${h.on ? 'finished games are sent.' : 'nothing is sent to the project.'}</p>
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
/* Every step is a legal chess move. The rows show how far the work is: 20% your wish, 40% the data, 60% the program, 80% the test,
   100% the king. A piece joins at the row of the work, moves up when its work succeeds, and everyone falls back when something breaks. */
const PCT = ['0%', '', '10%', '20%', '40%', '60%', '80%', '100%'], TOOL = { pawn: 'ask', knight: 'search', bishop: 'read', rook: 'write', queen: 'bash', king: 'run' };
const STAGES = [['20%', 'What do you want?'], ['40%', 'Know the data'], ['60%', 'Write the program'], ['80%', 'Test it'], ['100%', 'The king: final run']];
const HOME = { rook: [0, 7], knight: [1, 6], bishop: [2, 5], queen: [3] };
const DIAG = [[1, 1], [-1, 1], [1, -1], [-1, -1]], LINE = [[0, 1], [1, 0], [-1, 0], [0, -1]];
const spin = (text) => [...text].reduce((h, x) => (h * 31 + x.charCodeAt(0)) >>> 0, 7) % 8; // a column nobody can guess from the board
function reach(q, c) {
  const at = (x, y) => c.some((o) => o.a && o != q && o.x == x && o.y == y), on = (x, y) => x >= 0 && x < 8 && y >= 0 && y < 7, out = [];
  if (q.p == 'pawn') { if (q.y < 3 && !at(q.x, q.y + 1)) out.push([q.x, q.y + 1]); if (q.y == 1 && out.length && !at(q.x, 3)) out.push([q.x, 3]); return out; }
  if (q.p == 'knight') return [[1, 2], [-1, 2], [2, 1], [-2, 1], [2, -1], [-2, -1], [1, -2], [-1, -2]].map(([a, b]) => [q.x + a, q.y + b]).filter(([x, y]) => on(x, y) && !at(x, y));
  for (const [a, b] of { bishop: DIAG, rook: LINE, queen: [...LINE, ...DIAG] }[q.p]) for (let x = q.x + a, y = q.y + b; on(x, y) && !at(x, y); x += a, y += b) out.push([x, y]);
  return out;
}
function paths(q, c, row, most = 3) { // the cheapest way of up to three legal moves to a row, or as close to it as possible
  const home = [q.x, q.y], seen = new Set([home + '']); let edge = [[]], best = null;
  for (let n = 1; n <= most && edge.length; n++) {
    const next = [];
    for (const way of edge) {
      [q.x, q.y] = way.at(-1) || home;
      for (const to of reach(q, c)) if (!seen.has(to + '')) {
        seen.add(to + ''); const w = [...way, to], cost = Math.abs(to[1] - row) * 20 + (to[1] > row) * 5 + n * 3 + Math.abs(to[0] - 3.6) * .5 + !to[0] * 2; // the first column holds the percentages
        next.push(w); if (!best || cost < best.cost) best = { q, way: w, cost };
      }
    }
    edge = next;
  }
  [q.x, q.y] = home; return best;
}
function layout(moves) {
  const c = [], name = {}; let last = null, stage = 0, steps = [];
  for (const p in HOME) for (const x of HOME[p]) c.push({ id: p + x, p, x, y: 0, a: 1 });
  for (let x = 0; x < 8; x++) c.push({ id: 'pawn' + x, p: 'pawn', x, y: 1, a: 1 });
  const go = (q, to) => { steps.push({ id: q.id, from: [q.x, q.y], to }); [q.x, q.y] = to; q.moved = 1; };
  const travel = (all, row) => { // move one of these pieces to a row; if it is shut in, a pawn makes way first
    const pick = () => all.map((q) => q.y == row ? { q, way: [], cost: q.moved ? 2 : 0 } : paths(q, c, row)).filter(Boolean).map((b) => ({ ...b, cost: b.cost + !!b.q.moved * 2 })).sort((a, b) => a.cost - b.cost)[0];
    let b = pick();
    if (!b || b.cost > 19) {
      let open = null;
      for (const w of c.filter((o) => o.a && o.p == 'pawn')) for (const to of reach(w, c)) {
        const old = [w.x, w.y]; [w.x, w.y] = to; const n = pick(); [w.x, w.y] = old;
        if (n && (!open || n.cost < open.cost)) open = { w, to, cost: n.cost };
      }
      if (open && (!b || open.cost + 4 < b.cost)) { go(open.w, open.to); b = pick(); }
    }
    b?.way.forEach((to) => go(b.q, to));
    return b?.q;
  };
  for (const m of moves) {
    const now = m.progress ?? stage; let q = null; steps = [];
    if (m.piece != 'king') {
      if (!c.some((o) => o.p == m.piece && o.a)) { // all captured: a new one comes in on the first rows
        const spots = [...(HOME[m.piece] || []).map((x) => [x, 0]), ...[0, 1, 2].flatMap((y) => [...Array(8).keys()].map((x) => [x, y]))], t = spots.find(([x, y]) => !c.some((o) => o.a && o.x == x && o.y == y)) || [4, 0];
        c.push({ id: m.piece + 'r' + m.n, p: m.piece, x: t[0], y: t[1], a: 1 });
      }
      const all = c.filter((o) => o.a && o.p == m.piece);
      if (m.piece == 'pawn') { // a new question: one square forward, fresh pawns in the middle first
        q = all.filter((o) => reach(o, c).length).sort((a, b) => (a.y - b.y) * 20 + [6, 5, 2, 1, 0, 3, 4, 7][a.x] - [6, 5, 2, 1, 0, 3, 4, 7][b.x])[0] || all[0];
        const old = [q.x, q.y]; if (reach(q, c).length) go(q, [q.x, q.y + 1]);
        if (now > stage && reach(q, c).length) go(q, [q.x, q.y + 1]);
        last = { q, from: old, m };
      } else {
        const old = new Map(all.map((o) => [o, [o.x, o.y]]));
        q = travel(all, 2 + stage); if (q && now > stage) travel([q], 2 + now);
        q ||= all[0]; last = { q, from: old.get(q), m };
      }
    } else last = null;
    // something broke: everyone in front falls back. A second round helps those who were blocked by the others.
    for (let round = 0; now < stage && round < 3; round++) for (const o of c.filter((x) => x.a && x.p != 'pawn' && x.y > 2 + now).sort((a, b) => a.y - b.y)) {
      const b = paths(o, c, round > 1 ? 0 : 2 + now, 3 + round); if (b && b.way.at(-1)[1] < o.y) b.way.forEach((to) => go(o, to));
    }
    if (q && m.captured) q.a = 0;
    name[m.n] = m.piece == 'king' && m.exit === 0 ? '100%' : m.progress == null ? '' : `${now * 20}%${now < stage ? ' ↓' : ''}`;
    stage = now;
  }
  return { c, last, name, stage, steps };
}
let boardAt = {};
/* Show the steps of the newest move one after another. */
function march(id, upto, steps) {
  const old = boardAt, from = old.id == id && old.upto == upto ? old.steps : old.id == id && old.upto == upto - 1 ? 0 : steps.length, fresh = steps.slice(from);
  boardAt = { id, upto, steps: steps.length };
  if (!fresh.length || matchMedia('(prefers-reduced-motion: reduce)').matches) return 0;
  const each = Math.min(480, 2600 / fresh.length), total = each * fresh.length, at = ([x, y]) => `translate(${x * 100}%,${(7 - y) * 100}%)`;
  for (const pid of new Set(fresh.map((x) => x.id))) {
    const mine = fresh.map((x, i) => [x, i]).filter(([x]) => x.id == pid), frames = [{ offset: 0, transform: at(mine[0][0].from) }];
    for (const [x, i] of mine) frames.push({ offset: i / fresh.length, transform: at(x.from), easing: 'ease-in-out' }, { offset: (i + .9) / fresh.length, transform: at(x.to) });
    frames.push({ offset: 1, transform: at(mine.at(-1)[0].to) });
    els[pid]?.animate(frames, { duration: total });
  }
  return total;
}
function board() {
  const upto = sel ?? s.moves.length, moves = s.moves.slice(0, upto), { c, last, stage, steps } = layout(moves), kingAt = 1 + spin(s.id) % 7, B = $('board'), at = (x, y) => `translate(${x * 100}%,${(7 - y) * 100}%)`;
  if (!B.children.length) {
    let h = '';
    for (let i = 0; i < 8; i++) h += `<span class="co" style="left:.6%;top:${i * 12.5 + .3}%;color:${i % 2 ? '#fff' : '#3d5228'}">${PCT[7 - i]}</span>`;
    h += '<i class="hl" id="h1"></i><i class="hl" id="h2"></i>';
    for (let y = 4; y < 8; y++) h += `<i class="fog" data-y="${y}" style="width:100%;top:${(7 - y) * 12.5}%"></i>`;
    B.innerHTML = h + `<div id="q">${'<span>?</span>'.repeat(8)}</div>`; els = {};
  }
  $('stages').innerHTML = STAGES.map(([n, x], i) => `<li title="${n}: ${s.own && i == 1 ? 'Know the code' : s.own && i == 2 ? 'Change the code' : x}" class="${i < stage || s.status == 'checkmate' && !sel ? 'done' : i == stage ? 'now' : ''}"><b>${n}</b><span>${s.own && i == 1 ? 'Know the code' : s.own && i == 2 ? 'Change the code' : x}</span></li>`).join('');
  const won = s.status == 'checkmate' && upto == s.moves.length, prog = won ? 4 : moves.at(-1)?.progress ?? moves.at(-2)?.progress ?? 0;
  B.querySelectorAll('.fog').forEach((f) => f.classList.toggle('off', f.dataset.y - 4 < prog || f.dataset.y == 7 && moves.some((m) => m.piece == 'king' && m.exit)));
  const ids = new Set(c.map((q) => q.id));
  for (const id in els) if (!ids.has(id)) { els[id].remove(); delete els[id]; }
  for (const q of c) {
    let e = els[q.id];
    if (!e) { e = els[q.id] = document.createElement('div'); e.className = 'p'; B.append(e); }
    e.style.transform = at(q.x, q.y);
    const now = last && last.q == q, g = now && last.m.advice?.quality;
    e.className = 'p' + (q.a ? '' : ' gone') + (now ? ' now' : '');
    const html = icon(q.p) + `<b class="tool">${TOOL[q.p]}</b>` + (g ? `<span class="badge ${g}">${MARK[g]}</span>` : '');
    if (e.dataset.h != html) { e.innerHTML = html; e.dataset.h = html; }
  }
  const time = march(s.id, upto, steps);
  if (time && last && !last.q.a) els[last.q.id].style.transitionDelay = time + 'ms'; // it is captured only after it has moved
  $('h1').hidden = $('h2').hidden = !last;
  if (last) { $('h1').style.transform = at(...last.from); $('h2').style.transform = at(last.q.x, last.q.y); }
  // A failed final run: a faint king shows where he should have been. He fades as the repairs run out.
  const failed = moves.filter((m) => m.piece == 'king' && m.exit), lastMove = moves.at(-1), seek = lastMove?.piece == 'king' && lastMove.exit == null && s.status == 'thinking' && !sel;
  const left = s.clock ?? 3, lost = s.status == 'stalemate' && !sel, ghost = failed.length && !won;
  $('q').hidden = won || !!ghost; $('q').classList.toggle('seek', seek); $('k')?.remove();
  if (!ghost) $('ghost')?.remove();
  else {
    let G = $('ghost');
    if (!G) { G = document.createElement('div'); G.id = 'ghost'; G.innerHTML = icon('king') + '<span>no king yet</span>'; B.append(G); }
    G.style.setProperty('--faint', lost ? 0 : .22 + .11 * left); G.classList.toggle('seek', seek); G.classList.toggle('lost', lost);
    G.style.transform = at(1 + (kingAt + spin(s.id + failed.length) % 6) % 7, 7); // he only seemed to be here
    if (G.dataset.n != failed.length) { G.dataset.n = failed.length; G.classList.remove('miss'); void G.offsetWidth; G.classList.add('miss'); }
  }
  if (won) { const k = document.createElement('div'); k.id = 'k'; k.style.setProperty('--at', at(kingAt, 7)); k.style.transform = at(kingAt, 7); k.innerHTML = icon('king'); B.append(k); }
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
  if (s.demo) { files = s.files; more_files = []; const m = picked(); if (!files.some((f) => f.name == fileName) || m?.args.file) fileName = files.some((f) => f.name == m?.args.file) ? m.args.file : files[0]?.name || ''; return code(); }
  const m = picked(), key = [s.id, sel ?? s.moves.length, m?.exit, m?.rating, s.status, extra].join();
  if (key == filesKey) return;
  filesKey = key;
  try { const r = await api(`/api/files?id=${s.id}${sel != null ? '&move=' + sel : ''}${extra ? '&file=' + encodeURIComponent(extra) : ''}`); files = r.files; more_files = r.more; } catch { return; }
  if (key != filesKey || !s) return;
  const want = extra && files.some((f) => f.name == extra) && fileName == extra ? extra : m?.args?.file, py = files.find((f) => f.name.endsWith('.py'));
  if (want && files.some((f) => f.name == want)) fileName = want; else if (m && ['queen', 'king'].includes(m.piece) && py) fileName = py.name;
  if (!files.some((f) => f.name == fileName)) fileName = files[0]?.name || '';
  code();
}
/* The rows of a CSV or TSV file as { n: line number, c: cells }, or null if it is not a clean table. */
function cells(text, sep) {
  const rows = []; let row = [], cell = '', quoted = false, line = 1, from = 1;
  const end = () => { row.push(cell); if (row.length > 1 || row[0]) rows.push({ n: from, c: row }); row = []; cell = ''; from = line; };
  for (let i = 0; i < text.length; i++) {
    const x = text[i];
    if (x == '\n') line++;
    if (quoted) { if (x != '"') cell += x; else if (text[i + 1] == '"') { cell += x; i++; } else quoted = false; }
    else if (x == '"' && !cell) quoted = true;
    else if (x == sep) { row.push(cell); cell = ''; }
    else if (x == '\n') end();
    else if (x != '\r') cell += x;
  }
  if (cell || row.length) end();
  const w = rows[0]?.c.length;
  return !quoted && w > 1 && rows.every((r) => r.c.length == w) ? rows : null;
}
function table(rows, mark) {
  const w = rows[0].c.length, shown = Math.min(rows.length, 1500, Math.max(Math.floor(20000 / w), 40, rows.findLastIndex((r) => mark[r.n]) + 20)); // a wide table with every row would be slow
  const num = rows[0].c.map((_, i) => rows.slice(1, 200).every((r) => !r.c[i] || !isNaN(r.c[i])));
  const tr = (r, tag) => `<tr class="${mark[r.n] || ''}" data-n="${r.n}"><th scope="row">${r.n}</th>${r.c.map((x, i) => `<${tag}${num[i] ? ' class="num"' : ''}>${x ? esc(x) : tag == 'td' ? '<i>empty</i>' : ''}</${tag}>`).join('')}</tr>`;
  return `<table class="data"><thead>${tr(rows[0], 'th')}</thead><tbody>${rows.slice(1, shown).map((r) => tr(r, 'td')).join('')}</tbody></table><p class="dim">${rows.length - 1} rows, ${w} columns.${shown < rows.length ? ` The first ${shown - 1} rows are shown.` : ''}</p>`;
}
function code() {
  const f = files?.find((x) => x.name == fileName), m = picked(), C = $('code');
  $('files').innerHTML = (files || []).map((x) => `<button role="tab" aria-selected="${x == f}" class="${x == f ? 'on' : ''}" data-file="${esc(x.name)}">${esc(x.name)}</button>`).join('') + (more_files.length ? `<select id="morefiles" aria-label="Other files"><option value="">Other files…</option>${more_files.map((n) => `<option>${esc(n)}</option>`).join('')}</select>` : '');
  if (!f) { C.innerHTML = ''; return; }
  const mark = {};
  if (m?.piece == 'rook') f.changed.forEach((n) => (mark[n] = 'ch'));
  if (m?.piece == 'bishop' && m.args.file == f.name) for (let i = 0; i < Math.min(60, m.args.count); i++) mark[Math.max(1, m.args.start) + i] = 'rd';
  if (m?.piece == 'knight') for (const h of (m.output || '').matchAll(/^([^:\n]+):(\d+): /gm)) if (h[1] == f.name) mark[h[2]] = 'rd';
  const rows = /\.[ct]sv$/i.test(f.name) && cells(f.text, /\.tsv$/i.test(f.name) ? '\t' : ',');
  if (rows) {
    C.innerHTML = table(rows, mark);
    const at = C.querySelector('tbody .rd, tbody .ch');
    C.scrollLeft = 0; C.scrollTop = at ? Math.max(0, at.offsetTop - 70) : 0; return;
  }
  const all = paint(f.text, f.name.endsWith('.py')), first = Math.min(...Object.keys(mark).map(Number));
  C.innerHTML = all.slice(0, 1500).map((l, i) => `<div class="l ${mark[i + 1] || ''}" data-n="${i + 1}"><span>${l || ' '}</span></div>`).join('') + (all.length > 1500 ? '<p class="dim">Only the first 1,500 lines are shown.</p>' : '');
  C.scrollTop = isFinite(first) ? Math.max(0, C.children[first - 1]?.offsetTop - C.offsetTop - 40) : 0;
}
const typed = (m) => ({ queen: () => '$ ' + m.args.command, king: () => (s.own ? '$ check the goal' : '$ run solution.py and check everything'), rook: () => (m.args.old ? 'edit ' : 'write ') + m.args.file, bishop: () => `read ${m.args.file}, from line ${m.args.start}`, knight: () => `search ${m.args.file} for ${m.args.pattern}`, pawn: () => 'ask: ' + m.args.question })[m.piece]();
function term() {
  const T = $('term'), end = T.scrollHeight - T.scrollTop - T.clientHeight < 40;
  const h = s.moves.map((m) => {
    let out = m.piece == 'pawn' ? (m.looked ? `looked first: ${m.looked.did}\n${m.looked.output.slice(0, 600)}\n` : '') + (m.answer ? '> ' + m.answer : '') : m.output || (m.exit == null ? 'waiting for you' : '');
    out = esc(out.length > 2500 ? out.slice(0, 2500) + '\n… more in the transcript' : out).replace(/^(PASS)/gm, '<span class="ok">$1</span>').replace(/^(FAIL)/gm, '<span class="bad">$1</span>');
    return `<button class="t ${sel == m.n ? 'on' : ''}" data-sel="${m.n}"><span class="x">${m.n} ${m.piece}</span> <span class="in">${esc(typed(m))}</span>${out ? '\n' + out : ''}${m.exit != null && m.piece != 'pawn' ? `\n<span class="${m.exit ? 'bad' : 'x'}">exit ${m.exit}</span>` : ''}</button>`;
  }).join('') || '<span class="x">Nothing has run yet.</span>';
  if (T.dataset.h != h) { T.innerHTML = h; T.dataset.h = h; if (end) T.scrollTop = T.scrollHeight; }
}

/* ---------- side panel ---------- */
function moves() {
  const name = layout(s.moves).name, html = s.moves.map((m) => `<button class="mv ${sel == m.n ? 'on' : ''}" data-sel="${m.n}" title="${esc(m.explanation)}"><b class="dim">${m.n}</b><b class="san">${name[m.n]}</b>${icon(m.piece)}<span>${m.captured ? '<b class="bad">captured</b> ' : ''}${esc(m.piece == 'pawn' ? m.args.question : m.explanation)}</span>${m.advice?.quality ? `<b class="tag ${m.advice.quality}">${m.advice.quality}</b>` : '<i></i>'}</button>`).join('') || '<p class="dim" style="padding:12px">White is about to open.</p>';
  if (html != movesHtml) $('moves').innerHTML = movesHtml = html; // only when it changed, so that the keyboard keeps its place
}
let movesHtml = '';
function engine() {
  const m = sel ? s.moves[sel - 1] : [...s.moves].reverse().find((x) => x.advice), a = m?.advice, e = s.moves.map((x) => x.eval).filter((x) => x != null), over = !!s.result;
  const pts = [0, ...e].map((v, i, l) => `${(i / Math.max(1, l.length - 1)) * 200},${23 - v * 2.2}`).join(' ');
  const hint = !sel && hintAt == s.moves.length;
  $('engine').innerHTML = `${e.length ? `<svg class="graph" viewBox="0 0 200 46" preserveAspectRatio="none" role="img" aria-label="Score after each move"><path d="M0 23h200" stroke="#55514a"/><polyline points="${pts}" fill="none" stroke="#a5d46f" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>` : ''}
  ${a ? `<p>${a.quality ? `<b class="tag ${a.quality}">${a.quality}</b> ` : ''}Move ${m.n}: ${esc(a.comment)}</p>` : '<p class="dim">The engine grades each finished move.</p>'}
  ${hint && a ? `<ol>${a.best_moves.map((b) => `<li><strong>${esc(b.piece)}</strong>: ${esc(b.idea)} <span class="dim">${esc(b.why)}</span></li>`).join('')}</ol>${s.book?.length ? `<p class="dim">From earlier games in this position: ${s.book.map((x) => `${x.piece}${x.won == null ? '' : ` found the king in ${x.won}% of ${x.games}`}`).join(', ')}.</p>` : ''}` : a && !over && !sel && s.judge == 'human' ? '<button id="hint">Show the best next moves</button> <span class="dim">costs a little Elo</span>' : ''}`;
}
const canDictate = !!(window.SpeechRecognition || window.webkitSpeechRecognition);
const note = (l, r = 1) => `<label>${l}<textarea id="note" rows="${r}"></textarea></label>`, mic = window.PHONE && !canDictate ? '' : '<button data-mic class="mic" title="Dictate" aria-label="Dictate"><svg class="ln" viewBox="0 0 32 32" aria-hidden="true"><rect x="12" y="4" width="8" height="15" rx="4"/><path d="M7 15a9 9 0 0 0 18 0M16 24v4"/></svg></button>';
const more = () => s.demo ? s.own && s.result ? '<div class="row"><button disabled>Download the changes</button></div>' : '' : `${s.saved_to ? `<p>Your files are in <span class="path">${esc(s.saved_to)}</span></p>` : s.save_error ? `<p class="bad">${esc(s.save_error)}</p>` : ''}${!s.own && s.result?.parts && s.status == 'checkmate' && !s.parent ? '<div class="row"><button data-publish>Put it on the public board</button></div>' : ''}<p><a href="/api/transcript?id=${s.id}" target="_blank">Transcript</a>${s.own ? ` · <a href="/api/patch?id=${s.id}" download="ai-chess-${s.id}.patch">Download the changes</a><br><span class="dim">In your project folder, run: git apply --directory="$(git rev-parse --show-prefix)" ~/Downloads/ai-chess-${s.id}.patch</span>` : ''}${s.result && s.backend == 'live' && !s.own ? ` · <a href="/api/export?id=${s.id}" download="ai-chess-${s.id}.json">Download this game to share</a><br><span class="dim">Your name is left out, but everything you typed is included.</span>` : ''}</p>`;
function review(r) {
  const P = r.parts, pc = (x) => Math.round(x * 100) + '%', me = s.judge == 'human';
  if (P) return `<h3>${me ? 'Your review' : 'Review of the computer player'}</h3><p>${esc(r.review)}</p><p>Understanding ${pc(P.understanding)}, steering ${pc(P.decisions)}.</p>${P.events?.length ? `<table class="ev"><tr><th>What also counted</th><th class="num">Points</th></tr>${P.events.map(([t, x]) => `<tr><td>${esc(t)}</td><td class="num ${x < 0 ? 'bad' : 'ok'}">${x > 0 ? '+' : ''}${Math.round(x * 100)}</td></tr>`).join('')}</table>` : ''}<p>${r.elo_after ? `<strong>Elo ${r.elo_before} → ${r.elo_after}</strong>` : 'This game was unrated.'}</p>`;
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
    const can = s.judge == 'human' ? st != 'thinking' : s.stopped || r || st == 'ended';
    T.innerHTML = `${head(v, `Move ${v.n}: ${v.piece}`)}<p>${esc(v.explanation)}</p>${v.answer ? `<p><strong>Answer:</strong> ${esc(v.answer)}</p>` : ''}${v.comment ? `<p><strong>Note:</strong> ${esc(v.comment)}</p>` : ''}${v.rating && v.piece != 'king' ? `<p class="dim">Rated ${RATED[v.rating]}${v.captured ? `. Captured: ${esc(v.captured)}` : ''}</p>` : ''}${taught(v.n)}${r ? askTeacher(v.n) : ''}
      ${can && s.judge == 'human' && !(r && v == m) ? `<label>If you go back, why?<select id="why"><option value="">Just trying something else</option><option value="complicated">It got too complicated</option><option value="direction">Wrong direction</option><option value="broken">It did not work</option></select></label>` : ''}
      <div class="row"><button class="go" data-sel="0">Back to now</button>${can && (v.rating || v.piece == 'king') && !(r && v == m) ? `<button data-rw="${v.n}">${s.judge == 'human' ? 'Rewind to here' : 'Take over from here'}</button>` : ''}</div>`;
    return;
  }
  if (st == 'ended') T.innerHTML = `<h2>You ended this game</h2><p>It doesn't count for Elo. Everything up to here is saved.</p><div class="row"><button class="go" data-restart>Start this problem again</button><button data-go="start">Start page</button></div>${s.moves.length ? '<p class="dim">Or choose a move in the list and go back to it.</p>' : ''}${more()}`;
  else if (s.judge != 'human' && !r) {
    T.innerHTML = s.stopped ? '<h2>Stopped</h2><p>Continue, or choose a move in the list to take over from there.</p><div class="row"><button class="go" data-p="/api/retry">Continue</button></div>'
      : st == 'error' ? `<h2>The game paused</h2><p>${esc(s.error)}</p><div class="row"><button class="go" data-p="/api/retry">Try again</button></div>`
      : `<h2 class="dots">${st == 'thinking' ? 'White is thinking' : esc(plain(s.player)) + ' is deciding'}</h2>${m ? `<p>Move ${m.n}, ${m.piece}: ${esc(m.piece == 'pawn' ? m.args.question : m.explanation)}</p>` : ''}<div class="row"><button data-join>Join in: I play from here</button><button data-p="/api/stop">Stop the game</button></div>`;
  } else if (st == 'thinking') T.innerHTML = '<h2 class="dots">White is thinking</h2><p class="dim">This usually takes 10 to 30 seconds.</p>';
  else if (st == 'error') T.innerHTML = `<h2>The game paused</h2><p>${esc(s.error)}</p><div class="row"><button class="go" data-p="/api/retry">Try again</button><button data-go="setup">Check the setup</button><button data-stopnow>End or restart</button></div>`;
  else if (st == 'awaiting_answer') T.innerHTML = `${head(m, 'A pawn asks you')}<p class="ask">${esc(m.args.question)}</p><p>${esc(m.explanation)}</p><p class="dim">${esc(m.args.why_it_matters)}</p><div class="opts">${m.args.options.map((o) => `<button data-opt="${esc(o)}">${esc(o)}</button>`).join('')}</div>${note('Your answer')}<div class="row"><button class="go" data-ans>Send answer</button><button data-conf>I don't understand the question</button>${mic}</div>`;
  else if (st == 'awaiting_approval') T.innerHTML = `${head(m, m.piece == 'king' ? (m.points ? 'Did we reach your goal?' : 'Ready for the final run?') : m.piece == 'queen' ? 'The queen asks to run a command' : `The ${m.piece} asks for your OK`)}<p>${esc(m.explanation)}</p>${m.piece == 'king' ? '' : `<pre class="cmd">${esc(m.piece == 'queen' ? m.args.command : typed(m) + (m.piece == 'rook' ? (m.args.old ? '\n\nReplace:\n' + m.args.old + '\n\nWith:' : '\n') + '\n' + m.args.text : ''))}</pre>`}${m.points ? `<fieldset class="points"><legend>Tick what is reached</legend>${m.points.map((p, i) => `<label class="ck"><input type="checkbox" data-met="${i}"><span>${esc(p.text)}${p.reached == null ? '' : `<small class="${p.reached ? 'ok' : 'bad'}">Engine: ${p.reached ? 'looks reached' : 'not yet'}. ${esc(p.evidence)}</small>`}</span></label>`).join('')}</fieldset>` : ''}<p class="dim">Expected: ${esc(m.expected)}</p>${note('Note to White (optional)')}<div class="row"><button class="go" data-ok="1">${m.piece == 'king' ? 'Go for checkmate' : m.piece == 'queen' ? 'Run it' : 'Allow it'}</button><button class="no" data-ok="">${m.piece == 'king' ? 'Not yet' : m.piece == 'queen' ? "Don't run it" : "Don't allow it"}</button>${mic}</div>`;
  else if (st == 'awaiting_rating') T.innerHTML = `${head(m, `The ${m.piece} ${m.piece == 'queen' ? 'ran a command' : DOES[m.piece]}`)}<p>${esc(m.explanation)}</p><p class="dim">Why now: ${esc(m.why)}</p><div class="duo">${note('Note to White')}<label>Next piece<select id="next"><option value="">White chooses</option>${s.legal.map((p) => `<option value="${p}">${p}: ${DOES[p]}</option>`).join('')}</select></label></div><div class="row"><button class="go" data-r="clear">Clear, go on</button><button data-r="unclear">Explain it more simply</button><button class="no" data-r="not_wanted">Not what I wanted</button>${mic}</div>`;
  else T.innerHTML = `${head({ piece: 'king' }, st == 'checkmate' ? 'Checkmate: the king is found' : 'Stalemate: no repairs left')}<p>${st == 'checkmate' ? s.own ? 'Your goal is reached.' : 'The program runs and passes every check.' : 'The last run still failed. You can go back and try another line.'} Clear moves: ${Math.round(r.clarity * 100)}%. Steps: ${r.steps}.</p>${r.rewind_to != null ? `<p>The position was healthiest after move ${r.rewind_to}.</p><div class="row"><button data-rw="${r.rewind_to}">Rewind to move ${r.rewind_to}</button></div>` : ''}${review(r)}${s.recap != null && (r.review || r.review_error || !s.recap) ? tellEngine() + lesson() + askTeacher() : ''}${thrift(r)}${home?.setup.sharing.available && !s.own && !home.setup.sharing.asked && r.parts ? sharing(home.setup.sharing) : ''}<div class="row">${s.own && !s.demo ? '<button class="go" data-go="next">Set the next goal from here</button>' : ''}<button data-go="start">Next game</button></div>${more()}`;
}
function players() {
  $('goal').innerHTML = s.goal ? `${icon('king')}<span><b>Goal</b> ${esc(s.goal)}</span>` : ''; $('goal').title = s.points?.length ? 'The king is found when:\n' + s.points.join('\n') : '';
  const me = s.judge == 'human', over = !!s.result, lost = s.captures;
  $('black').innerHTML = `<span class="av">${icon('pawn')}</span>${esc(plain(s.player))} <span class="dim">${s.result?.elo_after ?? s.elo}${me ? '' : ', computer'}</span>${s.clock != null && !over ? `<span class="clock" title="Moves left to repair the program">${[1, 2, 3].slice(0, Math.max(3, s.clock)).map((i) => `<i class="${i <= s.clock ? 'on' : ''}"></i>`).join('')}${s.clock} repair${s.clock == 1 ? '' : 's'} left</span>` : `<span class="tray" title="Captured pieces">${lost.slice(-10).map((c) => icon(c.piece)).join('')}</span>`}`;
  $('white').innerHTML = `<span class="av">${icon('knight')}</span>White <span class="dim">${esc(s.models?.player || 'scripted')}</span><span style="margin-left:auto">${over ? (s.status == 'checkmate' ? 'Checkmate' : 'Stalemate') : `<span class="dim" title="The steps still open on the usual way to the king">mate in about</span> ${s.mate_in}`}</span>`;
}
function sounds(a, b) { // what changed between two states of the same game
  const x = a.moves.length, y = b.moves.length, m = b.moves.at(-1), over = b.result && !a.result;
  if (over) { celebrate(b); return; }
  const misses = (g) => g.moves.filter((q) => q.piece == 'king' && q.exit).length;
  if (misses(b) > misses(a)) return Fun.play('fail');
  if (b.captures.length > a.captures.length) return Fun.play('capture');
  if (y > x) Fun.play({ awaiting_answer: 'ask', awaiting_approval: 'allow' }[b.status] || 'move');
}
function celebrate(g) {
  const won = g.status == 'checkmate', me = g.judge == 'human', r = g.result;
  Fun.play(won ? 'win' : 'draw'); if (won) Fun.confetti();
  setTimeout(() => {
    if (s?.id != g.id) return;
    $('over').innerHTML = `<div class="${won ? 'won' : 'draw'}">${icon('king')}<h1 id="overt">${won ? (me ? 'You win!' : 'Checkmate!') : 'Stalemate'}</h1><p>${won ? (me ? 'You found the king: ' + (g.own ? 'your goal is reached.' : 'the program works.') : esc(plain(g.player)) + ' found the king.') : 'The repairs ran out, but nobody loses.'}</p><p class="dim">${g.moves.length} moves, ${Math.round(r.clarity * 100)}% clear</p>
    <div class="col">${g.demo ? Demo.menu() : won ? `<button class="go" data-over="recap">${me ? 'Explain it and get my score' : 'See the review'}</button>` : `<button class="go" data-rw="${r.rewind_to}">Go back to move ${r.rewind_to} and try again</button>`}${g.demo ? '' : '<button data-over="back">Look back at the moves</button><button data-go="start">Next game</button>'}</div></div>`;
    $('over').hidden = false; behind(true); $('over').querySelector('button').focus();
  }, won ? 900 : 300);
}
const behind = (off) => ['top', 'page', 'game'].forEach((x) => ($(x).inert = off)); // the page behind the window can't be reached
const closeOver = () => { $('over').hidden = true; behind(false); $('confetti')?.remove(); };
function show(n) {
  goTo(n.demo ? 'demo' : 'game', n.demo ? n.id.replace('demo-', '') : n.id);
  if (!!s?.demo != !!n.demo) visit++;
  if (s?.id == n.id) sounds(s, n); else closeOver();
  if (s?.id != n.id) { $('board').innerHTML = ''; sel = null; filesKey = turnKey = extra = ''; fileName = ''; hintAt = -1; }
  s = n; if (!s.demo) { localStorage.game = s.id; Demo.stop(); } $('page').hidden = true; $('game').hidden = false; $('where').textContent = s.title;
  draw(); poll();
}
/* What the models use while they play: calls, tokens, time, and how full White's memory is. */
const ROLE = { player: 'White', pawn: 'Pawns', piece: 'Working pieces', advisor: 'Engine', judge: 'Computer player' };
const count = (n) => (n >= 1e6 ? (n / 1e6).toFixed(1) + 'm' : n >= 1000 ? Math.round(n / 1000) + 'k' : String(n));
function health() {
  const H = $('health'), u = s.use, rows = Object.entries(u?.roles || {});
  H.hidden = !rows.length;
  if (!rows.length) return;
  const sum = (k) => rows.reduce((a, [, r]) => a + (r[k] || 0), 0), read = sum('read'), wrote = sum('wrote'), calls = sum('calls'), again = sum('again'), failed = sum('failed'), usd = sum('usd');
  const c = u.context, full = c?.window ? c.read / c.window : 0, slow = u.last.seconds > 60;
  const worry = [failed && u.last.ok === false && 'The last call failed.', full > .5 && 'White\'s memory is more than half full, so it may start to miss things. A new game starts fresh.', slow && `The last call took ${Math.round(u.last.seconds)} seconds.`, again > 1 && `${again} answers had the wrong form and were asked for again. A stronger model may help.`].filter(Boolean);
  const top = Object.entries(u.moves).filter(([n]) => +n && s.moves[n - 1]).sort((a, b) => b[1] - a[1])[0];
  const h = `<summary><i class="${worry.length ? 'warn' : ''}"></i><strong>Model health: ${worry.length ? 'look here' : 'good'}</strong> <span class="dim">${read + wrote ? count(read + wrote) + ' tokens, ' : ''}${calls} calls${c?.window ? `, memory ${Math.max(1, Math.round(full * 100))}% full` : ''}</span></summary>
  ${worry.map((x) => `<p class="bad">${esc(x)}</p>`).join('')}
  <table><tr><th></th><th class="num">Calls</th><th class="num">Read</th><th class="num">Wrote</th>${home?.phone ? '' : '<th class="num">Time</th>'}</tr>${rows.map(([k, r]) => `<tr><td>${ROLE[k] || esc(k)}<br><span class="dim">${esc(s.models?.[k] || '')}</span></td><td class="num">${r.calls}</td><td class="num">${count(r.read)}</td><td class="num">${count(r.wrote)}</td>${home?.phone ? '' : `<td class="num">${Math.round(r.seconds)} s</td>`}</tr>`).join('')}</table>
  <p class="dim">${read ? `${Math.round(sum('cached') / read * 100)}% of the reading came from the service's cache, which costs less. ` : 'This service does not report tokens. '}${usd ? `List price so far: $${usd.toFixed(2)}. With a plan you don't pay this per game. ` : ''}${top ? `Move ${top[0]} used the most: ${count(top[1])} tokens. ` : ''}A token is a piece of a word. White reads the whole game again before every move, so short outputs and few moves save the most.</p>`;
  if (H.dataset.h != h) { H.dataset.h = h; H.innerHTML = h; }
}
/* The engine learns from you: two clicks after a game, nothing is sent anywhere. */
function tellEngine() {
  if (s.demo || s.judge != 'human') return '';
  if (s.feedback) return '<p class="ok">Thank you. The engine learned from this game.</p>';
  const list = (id, label) => `<label>${label}<select id="${id}"><option value="">None in particular</option>${s.moves.map((m) => `<option value="${m.n}">Move ${m.n}, ${m.piece}: ${esc((m.piece == 'pawn' ? m.args.question : m.explanation).slice(0, 60))}</option>`).join('')}</select></label>`;
  return `<details class="thrift" open><summary><strong>Help the engine get better</strong></summary>${list('helped', 'Which move helped you most?')}${list('wasted', 'Which move was not needed?')}
  <label>What should White do better next time? (optional)<textarea id="better" rows="2" maxlength="300"></textarea></label><div class="row"><button data-teachai>Teach the engine</button>${mic.replace('data-mic', 'data-mic="better"')}</div><p class="dim">Stays on this ${window.PHONE ? 'phone' : 'computer'} and does not change your Elo.</p></details>`;
}
/* What the engine learned, and games between computers to teach it more. */
const SAID = { g: 'you answered a question', d: 'the data or code is known', c: 'the program is written', t: 'it is tested' };
const where = (p) => { const [a, ...x] = p.split(' '), k = [...a].filter((c) => SAID[c]).map((c) => SAID[c]); return (k.length ? k.join(', ') : 'Start') + x.map((y) => (y == 'broke' ? ', the last move broke' : `, ${y.slice(6)} repairs left`)).join(''); };
let roomTimer;
async function engineRoom(problem) {
  const x = await get('/api/engine?problem=' + encodeURIComponent(problem));
  home ||= await get('/api/home');
  page(`<h1>What the engine learned</h1><p class="lead">Every finished game teaches it: how the game ended, which moves were clear, where you went back, and what you say at the end. Only numbers and your own notes are kept, on this ${window.PHONE ? 'phone' : 'computer'}.</p>
  <label style="max-width:480px">Problem<select id="room">${home.problems.map((p) => `<option value="${esc(p.id)}" ${p.id == problem ? 'selected' : ''}>${esc(p.title)}</option>`).join('')}</select></label>
  <div class="two" style="margin-top:14px"><div class="card" id="learned"></div>${window.PHONE ? '' : `<div class="card"><h2>Let computers play to teach it</h2><p class="dim">Each game draws random models for every role. Some games try new moves, some follow the engine's advice, and some play without it, so you can see whether the advice helps.</p>
  <div class="grid2"><label>Games<input id="tg" type="number" min="1" max="100000" value="20"></label><label>Minutes at most<input id="tm" type="number" min="1" max="1440" value="60"></label>
  <label>Games at the same time<input id="tp" type="number" min="1" max="${x.most}" value="${Math.min(4, x.most)}"></label><label>Dollars at most<input id="tc" type="number" min="0" max="10000" step="1" value="5"></label></div>
  <details style="margin-top:8px"><summary class="dim">Models it may draw</summary><label>Separated by commas<textarea id="tmodels" rows="3" spellcheck="false">${esc(x.pool.join(', '))}</textarea></label></details>
  <p class="${x.practice ? 'dim' : 'bad'}" style="margin-top:8px">${x.practice ? 'Practice mode: scripted pieces play for free. Their numbers are kept apart and only test the trainer.' : `These are real games. In our tests one game used about $0.40 to $1.05 at list prices, or the same amount of your plan. This computer can run up to ${x.most} at the same time.`}</p>
  <div class="row"><button class="go" data-train="1">Start training</button><button class="no" data-train="" id="tstop" hidden>Stop</button></div><div id="trun" role="status"></div></div>`}</div><div class="row"><button data-go="start">Start page</button></div>`, 'Engine', 'engine', problem);
  $('room').onchange = () => engineRoom($('room').value).catch(fail);
  drawRoom(x, problem);
}
function drawRoom(x, problem) {
  const r = x.report, n = x.run, pc = (g) => `${g.won}% <span class="dim">(${g.range[0]} to ${g.range[1]})</span>`, table = (head, rows) => `<table><tr>${head.map((h, i) => `<th class="${i ? 'num' : ''}">${h}</th>`).join('')}</tr>${rows.map((q) => `<tr>${q.map((c, i) => `<td class="${i ? 'num' : ''}">${c}</td>`).join('')}</tr>`).join('')}</table>`;
  const ARMS = { with: 'With advice', without: 'Without advice', explore: 'Trying new moves' }, ROLE = { player: 'White', pawn: 'Pawns', piece: 'Other pieces', judge: 'Your seat' };
  $('learned').innerHTML = !r.games && !r.shipped ? '<h2>Nothing yet</h2><p class="dim">Play a game, or let a computer play one.</p>' : `<h2>${r.games} game${r.games == 1 ? '' : 's'} here${r.shipped ? `, ${r.shipped} from the project` : ''}</h2>
  <p>${r.won}% found the king. The usual win took ${r.steps} steps. ${r.cost ? `Cost so far: $${r.cost.toFixed(2)}.` : ''}</p>
  ${r.now ? `<h3>Your games: is it getting better?</h3>${table(['', 'Earlier', 'Latest'], [['King found', r.before.won + '%', r.now.won + '%'], ['Clear moves', r.before.clear + '%', r.now.clear + '%'], ['Steps', r.before.steps, r.now.steps], ['Times you went back', r.before.back, r.now.back]])}` : `<p class="dim">After six games of your own you see here whether it is getting better.</p>`}
  ${r.positions.length ? `<h3>What works best</h3>${table(['When', 'Best pieces'], r.positions.slice(0, 7).map((p) => [esc(where(p.position)), p.best.map((b) => `${b.piece}${b.won == null ? '' : ` ${b.won}%`}`).join(', ')]))}` : '<p class="dim">It gives advice for a position after about five games that passed through it.</p>'}
  ${Object.keys(r.book).length > 1 ? `<h3>Does its advice help?</h3>${table(['Computer games', 'Games', 'King found', 'Steps'], ['with', 'without', 'explore'].filter((k) => r.book[k]).map((k) => [ARMS[k], r.book[k].games, pc(r.book[k]), r.book[k].steps]))}<p class="dim">In brackets: where the true number lies with 95% certainty. If the ranges overlap, play more games before you believe a difference.</p>` : ''}
  ${!x.practice && r.models.player.length ? `<details><summary><strong>Which model does well in which role</strong></summary>${Object.entries(ROLE).map(([k, t]) => `<h3>${t}</h3>${table(['Model', 'Games', 'King found', 'Cost'], r.models[k].slice(0, 12).map((m) => [esc(m.model), m.games, pc(m), '$' + m.cost.toFixed(2)]))}`).join('')}</details>` : ''}`;
  if (!$('trun')) return;
  $('tstop').hidden = !n?.running; document.querySelector('[data-train="1"]').disabled = !!n?.running;
  $('trun').innerHTML = n ? `<p style="margin-top:10px"><strong>${n.running ? 'Training' : 'Finished'}:</strong> ${n.done} of ${n.games} games, ${n.won} with the king${n.running ? `, ${n.now} running` : ''}${n.mock ? '' : `, $${n.spent.toFixed(2)}`}${n.failed ? `, ${n.failed} failed` : ''}. ${esc(n.why)}</p><progress max="${n.games}" value="${n.done}" style="width:100%"></progress>${n.error ? `<p class="bad">Last problem: ${esc(n.error)}</p>` : ''}` : '';
  clearTimeout(roomTimer);
  if (n?.running) roomTimer = setTimeout(async () => { if ($('trun') && $('room').value == problem) try { drawRoom(await api('/api/engine?problem=' + encodeURIComponent(problem)), problem); } catch (e) { fail(e); } }, 2000);
}
async function training(b) {
  const problem = $('room').value; b.disabled = true; fail('');
  try { drawRoom(await api('/api/train', b.dataset.train ? { problem, games: +$('tg').value, minutes: +$('tm').value, parallel: +$('tp').value, cost: +$('tc').value, models: $('tmodels').value } : { problem, stop: true }), problem); } catch (e) { fail(e); b.disabled = false; }
}
async function bench(problem) { await engineRoom(problem); $('tg').value = 1; $('tp').value = 1; $('tc').value = 3; return training(document.querySelector('[data-train="1"]')); }
/* The teacher: a lesson about the finished game, and answers to your questions. */
const VERDICT = { good: ['good', 'Good choice'], fine: ['inaccuracy', 'Fine'], better: ['mistake', 'There was a better move'] };
let quizPick = null;
const taught = (n) => { const x = s.lesson?.moves.find((q) => q.n == n); return x ? `<div class="teach"><b class="tag ${VERDICT[x.verdict][0]}">${VERDICT[x.verdict][1]}</b> ${esc(x.why)}${x.instead ? `<p><strong>Instead:</strong> ${esc(x.instead)}</p>` : ''}</div>` : ''; };
const asked = (n) => (s.asked || []).filter((q) => !n || q.move == n).map((q) => `<p><strong>You:</strong> ${esc(q.question)}</p><p>${esc(q.answer)}</p>`).join('');
const askTeacher = (n) => s.demo || s.recap == null ? '' : `<details class="thrift" ${s.asked?.length ? 'open' : ''}><summary><strong>Ask the teacher${n ? ` about move ${n}` : ''}</strong></summary>${asked(n)}<label>Your question<textarea id="askt" rows="2" maxlength="500" placeholder="${n ? 'Why this move, and not another?' : 'What should I have asked for earlier?'}"></textarea></label><div class="row"><button data-teach="${n || 0}">Ask</button>${mic.replace('data-mic', 'data-mic="askt"')}</div></details>`;
function lesson() {
  if (s.demo && !s.lesson || s.recap == null) return '';
  const L = s.lesson, z = L?.quiz;
  if (!L) return `<div class="row"><button class="go" data-lesson>Teach me this game</button></div><p class="dim">Why each move was good or not, and the better way.</p>`;
  return `<details class="thrift" open><summary><strong>Your lesson</strong></summary><p>${esc(L.summary)}</p>
  <ul class="less">${L.moves.map((x) => `<li><button class="link" data-sel="${x.n}">Move ${x.n}, ${s.moves[x.n - 1].piece}</button>${taught(x.n)}</li>`).join('')}</ul>
  <p><strong>The best line</strong></p><ol class="line">${L.best_line.map((x) => `<li>${icon(x.piece)}<span>${esc(x.what)} <span class="dim">${esc(x.why)}</span></span></li>`).join('')}</ol>
  ${L.ideas.map((x) => `<p><strong>${esc(x.name)}:</strong> ${esc(x.simply)}</p>`).join('')}<p><strong>Next time:</strong> ${esc(L.next_time)}</p>
  ${z ? `<p class="ask">${esc(z.question)}</p><div class="opts">${z.options.map((o, i) => `<button data-quiz="${i}" class="${quizPick == null ? '' : i == z.right ? 'right' : i == quizPick ? 'wrong' : ''}">${esc(o)}</button>`).join('')}</div>${quizPick == null ? '' : `<p>${quizPick == z.right ? 'Right.' : 'Not quite.'} ${esc(z.because)}</p>`}` : ''}</details>`;
}
async function teach(body, b) {
  b.disabled = true; b.textContent = 'The teacher is thinking…'; fail('');
  const at = visit, g = s.id, now = () => at == visit && s?.id == g;
  try { const n = await api('/api/teach', { id: g, ...body }); if (now()) { quizPick = null; turnKey = ''; show(n); } } catch (e) { fail(e); if (now()) { turnKey = ''; draw(); } }
}
const thrift = (r) => !r.tokens ? '' : `<details class="thrift" open><summary><strong>How economical was it?</strong> ${count(r.tokens)} tokens in ${s.moves.length} moves</summary>${r.usual_tokens ? `<p>Your usual winning game here: ${count(r.usual_tokens)}.</p>` : ''}${r.tips?.length ? `<ul>${r.tips.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>` : '<p>No wasted steps found.</p>'}<p class="dim">This doesn't change your Elo. A clear, working program comes first, and asking for an explanation is never waste.</p></details>`;
const LOOK = { a: 'M8.500 3v14M15.500 3v14M8.500 11h7', b: 'M12 3v14M12 8h10', c: 'M8.500 3v14M15.500 3v14M2 12h6.500' }; // a tiny drawing of each layout
const looks = () => {
  $('looks').hidden = !s; $('stopnow').hidden = !s || s.demo || !!s.result || s.status == 'ended';
  $('looks').innerHTML = Object.entries(Layout.LOOKS).map(([k, x]) => { const on = $('game').dataset.look == k; return `<button data-look="${k}" title="Layout: ${x.name}" aria-label="Layout: ${x.name}" aria-pressed="${on}" class="${on ? 'on' : ''}"><svg viewBox="0 0 24 20" aria-hidden="true"><rect x="2" y="3" width="20" height="14" rx="2"/><path d="${LOOK[k]}"/></svg></button>`; }).join('');
};
function draw() { looks(); Layout.follow(); players(); board(); turn(); moves(); engine(); term(); health(); loadFiles(); }
function poll() {
  clearTimeout(timer);
  if (s.demo) return;
  const m = s.moves.at(-1), fast = s.status == 'thinking' || (m && m.exit != null && !m.advice) || (s.recap != null && s.result && !s.result.review && !s.result.review_error) || (s.judge != 'human' && !s.stopped && s.status != 'ended' && !s.result?.review);
  timer = setTimeout(async () => {
    if (!s) return;
    const id = s.id;
    try { if (!busy) { const n = await api('/api/state?id=' + id); if (s?.id == id && !busy) { show(n); return; } } } catch { fail('Lost contact with the app. Is it still running?'); }
    if (s) poll();
  }, fast ? 1000 : 5000);
}

/* ---------- clicks ---------- */
async function click(b) {
  if (Demo.paging() && b.dataset.demo == null) Demo.stop();
  const d = b.dataset, val = () => $('note')?.value || '';
  if (d.practice != null) { await api('/api/practice', { on: !!d.practice }); return start(); }
  if ('stopnow' in d || b.id == 'stopnow') return stopNow();
  if ('restart' in d) return force('/api/restart');
  if (d.open) return show(await get('/api/state?id=' + d.open));
  if ('publish' in d) return publish();
  if (d.go) return { games: pastGames, setup, rules, privacy, start, own: () => own(), next: () => own({ game: s.id, protected: home.problems.find((p) => p.id == s.problem)?.protected || [] }), advanced: () => advanced(), demos: () => Demo.play('win') }[d.go]();
  if (d.demo != null) return Demo.press(d.demo);
  if (d.over) { closeOver(); if (d.over == 'recap') { sel = null; draw(); $('note')?.focus(); } else { Layout.open('list'); sel = 1; draw(); } return; }
  if (d.who) { who = d.who; return mode(); }
  if (d.look) { Layout.choose(d.look); return looks(); }
  if (d.tab) { Layout.tab(d.tab); if (d.tab.includes('code')) code(); return; }
  if (d.file) { fileName = d.file; return code(); }
  if (d.sel) { sel = +d.sel || null; if (sel == s.moves.length && !s.result) sel = null; return draw(); }
  if (d.opt != null) { $('note').value = d.opt; document.querySelectorAll('.opts button').forEach((x) => x.classList.toggle('on', x == b)); const send = document.querySelector('[data-ans]'); if (!matchMedia('(pointer: coarse)').matches) return $('note').focus(); send.focus({ preventScroll: true }); return send.scrollIntoView({ block: 'center', behavior: 'smooth' }); } // on a phone the keyboard would cover the button
  if ('ans' in d) return val().trim() ? send('/api/answer', { answer: val() }) : fail('Choose an option or type an answer.');
  if ('conf' in d) return send('/api/confused', { comment: val() });
  if (d.ok != null) return send('/api/approve', { ok: !!d.ok, comment: val(), met: [...document.querySelectorAll('[data-met]:checked')].map((x) => +x.dataset.met) });
  if (d.r) return send('/api/rate', { rating: d.r, comment: val(), next_piece: $('next').value });
  if (d.rw) closeOver();
  if (d.rw) return send('/api/rewind', { move: +d.rw, player: localStorage.name || '', why: $('why')?.value ?? (s.status == 'stalemate' ? 'broken' : '') });
  if ('learned' in d) return engineRoom(d.learned || pick || s?.problem);
  if ((d.bench || d.train || ['new', 'plan'].includes(b.id)) && !await informed(b)) return;
  if (d.bench) return bench(d.bench);
  if ('train' in d) return training(b);
  if ('teachai' in d) return send('/api/feedback', { helped: +$('helped').value || null, wasted: +$('wasted').value || null, text: $('better').value });
  if (d.p) return send(d.p);
  if ('recap' in d) return val().trim() ? send('/api/recap', { text: val() }) : fail('Write a sentence or two first.');
  if ('skip' in d) return send('/api/recap', { text: '' });
  if ('mic' in d) return dictate(b);
  if ('lesson' in d) return teach({}, b);
  if (d.teach) return $('askt').value.trim() ? teach({ question: $('askt').value, move: +d.teach || null }, b) : $('askt').focus();
  if (d.quiz) { quizPick = +d.quiz; Fun.play(quizPick == s.lesson.quiz.right ? 'ask' : 'move'); turnKey = ''; return turn(); }
  if (d.orig) { document.querySelector(`[data-told=${d.orig}]`).value = adv.prompts[d.orig].text; return; }
  if (d.own) { who = d.own; return start(); }
  if ('join' in d) { const g = s.id; s = await api('/api/stop', { id: g }); return send('/api/rewind', { move: s.moves.filter((m) => m.rating || m.piece == 'king' && m.exit != null).at(-1)?.n ?? 0, player: localStorage.name || 'you' }); }
  if (d.save) { const u = document.querySelector(`[data-url=${d.save}]`), k = document.querySelector(`[data-key=${d.save}]`); await api('/api/setup/connection', { id: d.save, ...(u ? { url: u.value } : {}), ...(k.value ? { key: k.value } : {}) }); delete offers[d.save]; return setup('Saved.'); }
  if (d.share != null) { const h = (await api('/api/setup/sharing', { on: d.share == '1' })).sharing; if (s) { home.setup.sharing = h; turnKey = ''; return turn(); } return setup('Your choice is saved.'); }
  switch (b.id) {
    case 'back': return history.back();
    case 'home': case 'home2': return start();
    case 'quit': await api('/api/quit', {}); clearTimeout(timer); document.body.innerHTML = '<p style="padding:60px 20px;text-align:center;font-size:18px">AI-chess is closed. You can close this page too.</p>'; return;
    case 'sound': Fun.toggle(); return soundLabel();
    case 'mkown': return makeOwn();
    case 'plan': return makePlan();
    case 'clean': { if (!confirm('Delete the finished games on this device? This cannot be undone.')) return; const r = await api('/api/clean', { keep: localStorage.game }); return setup(`${r.deleted} games deleted.`); }
    case 'myself': planned++; return step2();
    case 'saverules': adv.rules = readRules(); await api('/api/rules', { rules: adv.rules }); return advanced('Your rules are saved.');
    case 'resetrules': await api('/api/rules', { rules: adv.default }); return advanced('The normal rules are back.');
    case 'new': if (who == 'me') localStorage.name = $('name').value; return send('/api/new', { custom: who == 'make', model: who == 'pc' ? $('model').value : null, player: $('name').value, level: $('level').value, problem: $('prob').value });
    case 'cont': return show(await get('/api/state?id=' + localStorage.game));
    case 'hint': { const g = s, k = s.moves.length; await send('/api/hint'); if (s?.id == g.id && !s.demo && s.hints > g.hints) { hintAt = k; draw(); } return; }
    case 'saveout': await api('/api/setup/output', { folder: $('outdir').value }); return setup($('outdir').value.trim() ? 'Finished programs will be saved there.' : 'Finished programs stay inside the game.');
    case 'pickout': { const o = await get0('/api/setup/output', { pick: true }); return setup(o.output ? 'Finished programs will be saved there.' : ''); }
    case 'saveroles': await api('/api/setup/roles', { roles: lineup() }); return setup('The line-up is saved.');
    case 'recommended': await api('/api/setup/recommended', {}); return setup('The recommended line-up is back.');
    case 'testroles': return testAll();
    case 'delshared': await api('/api/setup/delete-shared', {}); return setup('Your shared games are deleted.');
  }
}
/* The way out of any stuck game. It doesn't wait for the AI or for a program that hangs. */
let forced = 0;
async function force(path) {
  const id = s.id; visit++; forced++; const at = visit; busy = false; clearTimeout(timer); fail('');
  try { const n = await api(path, { id }); if (at == visit) { turnKey = ''; show(n); } } catch (e) { if (at != visit) return; delete localStorage.game; await start(); fail(e); }
}
function stopNow() {
  const d = document.createElement('dialog');
  d.innerHTML = `<h2>End or restart?</h2><p>This works at once, even if the AI hangs or goes round in circles. An ended game doesn't count for Elo, and its moves stay in Past games.</p><div class="row"><button class="go" value="/api/restart">Start this problem again</button><button class="no" value="/api/end">End the game</button><button value="">Keep playing</button></div><p class="dim">Only the last move is wrong? Choose an earlier move in the list and go back to it.</p>`;
  d.onclick = (e) => { const x = e.target.closest('button'); if (!x) return; e.stopPropagation(); d.close(); if (x.value && s) force(x.value).catch(fail); };
  d.onclose = () => d.remove(); document.body.append(d); d.showModal();
}
/* What a player must know once, before something leaves the device for the first time. */
const STAYS = ['Your API keys. Each one goes only to its own service.', 'Your saved games, your name and your Elo.', 'Your original project. The game works on a copy.'];
const LEAVES = ['<strong>Everything you type in a real game</strong>, and the code, files and results the pieces work with. They go to the AI service you chose in Setup.', 'Your voice, if you press Dictate. Many browsers send it to their maker.', 'Finished games, only if you opt in to sharing in Setup. That includes code from your own projects, unless you keep a project private.'];
const DONT = 'Don\'t type passwords, keys or personal details, and don\'t load code you may not pass on.';
const list = (a) => `<ul>${a.map((x) => `<li>${x}</li>`).join('')}</ul>`;
function once(key, title, html, b) { // true = the player already knows
  if (localStorage[key]) return true;
  const d = document.createElement('dialog');
  d.innerHTML = `<h2>${title}</h2>${html}<div class="row"><button class="go" value="1">I understand, go on</button><button value="">Cancel</button></div>`;
  d.onclick = (e) => { const x = e.target.closest('button'); if (!x) return; e.stopPropagation(); d.close(); if (x.value) { localStorage[key] = '1'; b.click(); } };
  d.onclose = () => d.remove(); document.body.append(d); d.showModal();
}
async function informed(b) {
  home ||= await api('/api/home');
  return home.setup.practice || once('knows', 'Before your first real game', `<p>A real game needs an AI, so some things leave your device:</p>${list(LEAVES.slice(0, 1))}<p><strong>We can't control what that service does with them.</strong> It may keep them, and some plans use them for training. Its terms apply.</p><p>${DONT} The game can't recognise everything that is private.</p><p>Your keys, saved games and name stay on your device. Everything else is under <strong>Privacy</strong> at the top.</p>`, b);
}
const DRAW = { // simple line pictures
  device: '<rect x="4" y="5" width="24" height="16" rx="2"/><path d="M2 26h28"/>', cloud: '<path d="M10 25h13a6 6 0 0 0 1-11.900A8.500 8.500 0 0 0 7.800 14.500 5.300 5.300 0 0 0 10 25z"/>',
  lock: '<rect x="6" y="14" width="20" height="13" rx="2"/><path d="M10 14v-4a6 6 0 0 1 12 0v4M16 19v3"/>', out: '<path d="M13 6H6v20h7M12 16h15M21 10l6 6-6 6"/>', eye: '<path d="M3 16s5-8.500 13-8.500S29 16 29 16s-5 8.500-13 8.500S3 16 3 16zM5 28 27 4"/>', hand: '<path d="M5 17l7 7L27 8"/>' };
const draw_ = (n) => `<svg class="ln" viewBox="0 0 32 32" aria-hidden="true">${DRAW[n]}</svg>`;
function privacy() {
  const more = (f, t) => `<a href="https://github.com/tarakramr99-rgb/AI-chess/blob/main/${f}" target="_blank" rel="noopener">${t}</a>`;
  const card = (c, pic, title, body) => `<div class="card priv ${c}"><h2>${draw_(pic)}${title}</h2>${body}</div>`;
  page(`<h1>Privacy</h1><p class="lead">The game runs on your own device. The AI usually doesn't.</p>
  <div class="flow"><div class="stay">${draw_('device')}<strong>Your device</strong><span>keys, games, name, Elo</span></div>
    <div class="way"><span>what you type, code and results</span></div>
    <div class="leave">${draw_('cloud')}<strong>The AI service you choose</strong><span>its rules apply there</span></div></div>
  <div class="privs">
  ${card('stay', 'lock', 'Stays on your device', list(STAYS) + '<p>No ads, no tracking, no usage statistics. Practice mode and demo games send nothing.</p>')}
  ${card('leave', 'out', 'Leaves your device', list(LEAVES))}
  ${card('', 'eye', "What we can't control", `<p>Once something has reached an AI service, we can't see, protect or delete it. That service decides:</p>${list(['how long it keeps your words and code', 'who may read them', 'whether they train its models'])}<p>Read its terms and privacy settings.</p>`)}
  ${card('', 'hand', 'What you are responsible for', list([DONT + ' The game removes well-known kinds of keys, but it can\'t recognise everything.', 'You choose the AI service and pay it. Set a spending limit there.', 'AI makes mistakes. Read and test its code before you use it.']) + '<p>The game is free and comes without any warranty.</p>')}
  </div>
  <div class="card tip">${draw_('device')}<p><strong>Want to keep everything at home?</strong> ${window.PHONE ? 'Use the computer version with a model that runs on your own computer.' : 'Choose Ollama or LM Studio in Setup for every role, with a model that runs on your computer.'}</p></div>
  <p style="margin-top:16px">${more('PRIVACY.md', 'The full list')} · ${more('SECURITY.md', 'How the game is protected')} · ${more('LICENSE', 'Licence')}</p>`, 'Privacy', 'privacy');
}
function dictate(b) {
  if (!once('voice', 'Before you dictate', '<p>Your browser turns your voice into text. Many browsers send the recording to their maker for this. We can\'t control what happens to it there.</p><p>To avoid this, type instead.</p>', b)) return;
  const R = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!R) return fail('This browser has no dictation. Your computer may have its own: on a Mac, press the microphone key.');
  const r = new R(); const was = b.innerHTML; b.textContent = 'Listening…';
  r.onresult = (v) => { const n = $(b.dataset.mic || 'note'); if (n) n.value = (n.value + ' ' + v.results[0][0].transcript).trim(); };
  r.onerror = (v) => fail('Dictation failed: ' + v.error); r.onend = () => (b.innerHTML = was); r.start();
}
document.addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) click(b).catch(fail); });
document.addEventListener('change', (e) => {
  if (e.target.id == 'prob') what();
  const { rc, rs } = e.target.dataset;
  if (rc && set) { const i = document.querySelector(`[data-rm=${rc}]`); i.value = e.target.value == set.roles[rc].connection ? set.roles[rc].model : /^(claude-code|anthropic)$/.test(e.target.value) ? set.recommended[rc] : e.target.value == 'codex' ? 'default' : ''; menu(rc); }
  if (rs) { const i = document.querySelector(`[data-rm=${rs}]`); i.value = e.target.value; i.hidden = !!e.target.value; if (!e.target.value) i.focus(); }
  if (e.target.id == 'morefiles' && e.target.value) { extra = fileName = e.target.value; loadFiles(); }
});
document.addEventListener('keydown', (e) => { if (e.key == 'Escape' && !$('over').hidden) closeOver(); });
/* The panels of the game screen: which ones share tabs, how large they are, and which are folded. */
const Layout = (() => {
  const NAMES = { code: 'Code', term: 'Terminal', list: 'Moves', eng: 'Engine' };
  const LOOKS = {
    b: { name: 'Focus', wide: { side: [['code', 'term', 'list', 'eng']] }, phone: { tabs: [['code', 'term'], ['list', 'eng']] } },
    a: { name: 'Columns', wide: { work: [['code'], ['term']], side: [['list', 'eng']] }, phone: { tabs: [['code'], ['term'], ['list'], ['eng']] } },
    c: { name: 'All in view', wide: { boardcol: [['eng']], work: [['code', 'term']], side: [['list']] }, phone: { stack: [['code'], ['term'], ['list'], ['eng']] } } };
  const kept = {}, el = (id) => kept[id] ||= document.getElementById(id), pane = (p) => el(p + 'pane'), GAP = 14; // kept: a panel can't be looked up while it is being moved
  let look, size, mine, on = {}, seen = '';
  const read = () => { try { return JSON.parse(localStorage['layout-' + look]) || {}; } catch { return {}; } };
  const keep = () => { localStorage['layout-' + look] = JSON.stringify(mine); };
  const kind = () => (innerWidth <= 760 ? 'phone' : innerWidth <= 1180 && look != 'b' ? 'middle' : 'wide');

  function group(names) {
    const g = document.createElement('div'), k = names.join('-'), first = names.includes(on[k]) ? on[k] : names[0], fold = size == 'phone' && !LOOKS[look].phone.tabs ? mine.open?.[k] !== true : size != 'phone' && !!mine.fold?.[k];
    g.className = 'group' + (fold ? ' folded' : ''); g.dataset.k = k;
    g.innerHTML = `<div class="gbar"><div class="gtabs" ${names.length > 1 ? 'role="tablist"' : ''}>${names.map((n) => names.length > 1 ? `<button role="tab" data-pane="${n}">${NAMES[n]}</button>` : `<h2>${NAMES[n]}</h2>`).join('')}</div><button class="fold" aria-label="Fold or open: ${names.map((n) => NAMES[n]).join(', ')}" aria-expanded="${!fold}"><svg viewBox="0 0 16 16"><path d="m4 6 4 4 4-4"/></svg></button></div>`;
    for (const n of names) g.append(pane(n));
    (names.length == 1 && names[0] == 'code' ? g.querySelector('.gtabs') : pane('code')).prepend(...(names.includes('code') ? [el('files')] : []));
    if (names.length == 1 && names[0] == 'code') g.querySelector('.gtabs').append(el('files'));
    pick(g, first);
    return g;
  }
  function pick(g, n) {
    on[g.dataset.k] = n;
    for (const p of g.dataset.k.split('-')) pane(p).hidden = p != n;
    g.querySelectorAll('[data-pane]').forEach((b) => { b.classList.toggle('on', b.dataset.pane == n); b.setAttribute('aria-selected', b.dataset.pane == n); });
  }
  function split(dir, id, label) {
    const x = document.createElement('div'); x.className = 'split ' + dir; x.dataset.split = id; x.tabIndex = 0;
    x.setAttribute('role', 'separator'); x.setAttribute('aria-orientation', dir == 'v' ? 'vertical' : 'horizontal'); x.setAttribute('aria-label', label); x.title = 'Drag to resize. Double-click to reset.';
    return x;
  }
  function arrange() {
    const G = el('game'), keepOut = document.createDocumentFragment(); el('files');
    look = LOOKS[localStorage.look] ? localStorage.look : 'b'; size = kind(); mine = read();
    for (const p in NAMES) keepOut.append(pane(p));
    keepOut.append(el('files'));
    G.querySelectorAll('.group,.split').forEach((x) => x.remove());
    el('more').append(keepOut); // a place where they stay while the rest is built
    const L = LOOKS[look], cols = size == 'phone' ? {} : L.wide;
    G.dataset.look = look; G.dataset.size = size; el('work').hidden = size != 'phone' && !cols.work; el('side').classList.toggle('sized', size == 'wide' && !!mine.h?.side);
    if (size == 'phone') {
      const list = L.phone.tabs || L.phone.stack;
      for (const n of list) el('work').append(group(n));
      el('tabs').hidden = !L.phone.tabs; G.dataset.tab = 'play';
      if (L.phone.tabs) el('tabs').innerHTML = '<button data-tab="play" class="on">Play</button>' + list.map((n) => `<button data-tab="${n.join('-')}">${n.length > 1 ? (n[0] == 'code' ? 'Code' : 'Moves') : NAMES[n[0]]}</button>`).join('');
    } else for (const c in cols) cols[c].forEach((n, i) => { const C = el(c); if (i || c != 'work') C.append(split('h', c, 'Height')); C.append(group(n)); });
    if (size == 'wide') { el('boardcol').after(split('v', 'l', 'Width of the board')); if (cols.work) el('side').before(split('v', 'r', 'Width of the right side')); }
    sizes(); tab(G.dataset.tab);
    if (typeof s != 'undefined' && s) code();
  }
  function sizes() {
    const G = el('game'), W = innerWidth - 32;
    const three = !!LOOKS[look].wide.work, set = (k, v, most) => { if (size == 'wide' && v) G.style.setProperty(k, Math.max(280, Math.min(v, most)) + 'px'); else G.style.removeProperty(k); };
    set('--r', three && mine.r, W - 2 * GAP - 260 - 300);
    set('--l', mine.l, three ? W - 2 * GAP - 260 - el('side').offsetWidth : W - GAP - 340); // the middle always keeps 260 pixels
    for (const c of ['boardcol', 'work', 'side']) {
      const g = [...el(c).querySelectorAll('.group')].at(-1), h = size == 'wide' && mine.h?.[c];
      if (g) g.style.flex = h && !g.classList.contains('folded') ? `0 0 ${Math.max(90, Math.min(h, el(c).clientHeight - 130))}px` : '';
      if (c == 'side') el(c).classList.toggle('sized', !!h);
    }
  }
  function tab(t) {
    const G = el('game'); if (size != 'phone') return;
    G.dataset.tab = t; document.querySelectorAll('#tabs button').forEach((b) => b.classList.toggle('on', b.dataset.tab == t));
    el('work').querySelectorAll('.group').forEach((g) => { g.hidden = !el('tabs').hidden && g.dataset.k != t; });
  }
  /* Bring one panel to the front, wherever it is. */
  function open(p) {
    const g = pane(p).closest('.group'); if (!g) return;
    if (size == 'phone' && !el('tabs').hidden) tab(g.dataset.k);
    if (g.classList.contains('folded')) fold(g);
    pick(g, p); if (p == 'code' && s) code();
    if (size == 'phone' && el('tabs').hidden) g.scrollIntoView({ block: 'nearest' });
  }
  function fold(g) {
    const f = g.classList.toggle('folded'), k = g.dataset.k; g.querySelector('.fold').setAttribute('aria-expanded', !f);
    if (size == 'phone') (mine.open ||= {})[k] = !f; else (mine.fold ||= {})[k] = f;
    keep(); sizes(); if (!f && k.includes('code') && s) code();
  }
  /* Code and Terminal share tabs in some layouts: show the one the new move is about. */
  function follow() {
    const m = s?.moves.at(-1), now = s && s.id + '/' + s.moves.length; if (!m || now == seen) return; seen = now;
    const p = { rook: 'code', bishop: 'code', knight: 'term', queen: 'term', king: 'term' }[m.piece], g = p && pane(p).closest('.group');
    if (g?.dataset.k.includes('code-term') && !['list', 'eng'].includes(on[g.dataset.k])) pick(g, p); // whoever reads Moves or Engine stays there
  }
  function move(x, px, py) {
    const id = x.dataset.split, G = el('game').getBoundingClientRect();
    if (id == 'l') mine.l = px - G.left - 16 - GAP / 2;
    else if (id == 'r') mine.r = G.right - 16 - px - GAP / 2;
    else (mine.h ||= {})[id] = el(id).getBoundingClientRect().bottom - py - GAP / 2;
    sizes();
  }
  addEventListener('pointerdown', (e) => {
    const x = e.target.closest?.('.split'); if (!x) return;
    e.preventDefault(); x.setPointerCapture(e.pointerId); x.classList.add('on');
    x.onpointermove = (v) => move(x, v.clientX, v.clientY);
    x.onpointerup = x.onpointercancel = () => { x.onpointermove = x.onpointerup = x.onpointercancel = null; x.classList.remove('on'); keep(); };
  });
  addEventListener('dblclick', (e) => { const x = e.target.closest?.('.split'); if (!x) return; const id = x.dataset.split; if (id == 'l' || id == 'r') delete mine[id]; else if (mine.h) delete mine.h[id]; keep(); sizes(); });
  addEventListener('keydown', (e) => {
    const x = e.target.closest?.('.split'), d = { ArrowLeft: [-24, 0], ArrowRight: [24, 0], ArrowUp: [0, -24], ArrowDown: [0, 24] }[e.key]; if (!x || !d) return;
    e.preventDefault(); const r = x.getBoundingClientRect(); move(x, r.left + r.width / 2 + d[0], r.top + r.height / 2 + d[1]); keep();
  });
  addEventListener('click', (e) => {
    const b = e.target.closest?.('.gbar button,.gbar'); if (!b) return;
    const g = b.closest('.group');
    if (b.dataset.pane) { if (g.classList.contains('folded')) fold(g); pick(g, b.dataset.pane); if (b.dataset.pane == 'code' && s) code(); }
    else if (b.classList.contains('fold') || g.classList.contains('folded') && !e.target.closest('#files')) fold(g);
  });
  addEventListener('resize', () => { if (kind() != size) arrange(); else sizes(); });
  return { arrange, open, tab, follow, LOOKS, choose(k) { localStorage.look = k; arrange(); } };
})();
const soundLabel = () => {
  const on = Fun.on(), b = $('sound');
  b.innerHTML = `<svg class="ln" viewBox="0 0 32 32" aria-hidden="true"><path class="full" d="M4 12v8h5l8 7V5l-8 7z"/>${on ? '<path d="M21 11.500a6.500 6.500 0 0 1 0 9M24.500 8a11.500 11.500 0 0 1 0 16"/>' : '<path d="m22 12 8 8m0-8-8 8"/>'}</svg>`;
  b.title = on ? 'Sound is on. Click to turn it off.' : 'Sound is off. Click to turn it on.'; b.setAttribute('aria-label', 'Sound'); b.setAttribute('aria-pressed', on); b.classList.toggle('off', !on);
};
soundLabel(); Layout.arrange();
(history.state?.key ? reopen(history.state) : start()).catch(fail); // after a reload you are where you were
