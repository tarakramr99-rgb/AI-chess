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

async function api(path, body) {
  if (window.PHONE) return Phone(path, body);
  const r = await fetch(path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {});
  const j = await r.json();
  if (!r.ok) throw Error(j.error);
  return j;
}
const fail = (e) => { $('err').textContent = e ? e.message || e : ''; if (e) scrollTo(0, 0); };
async function send(path, body = {}) {
  if (s?.demo) return fail('This is a demo. Choose "Play it myself" to start a real game.');
  if (busy) return sentAt == visit ? null : fail('The AI is still working on your last click. Try again in a moment.');
  busy = true; sentAt = visit; fail('');
  const typed = Object.fromEntries([...document.querySelectorAll('#turn textarea')].map((e) => [e.id, e.value]));
  document.querySelectorAll('#turn button').forEach((b) => (b.disabled = true));
  try { sel = null; const n = await api(path, { id: s?.id, ...body }); if (sentAt == visit) { turnKey = ''; show(n); } }
  catch (e) { if (sentAt == visit) { turnKey = ''; if (s) show(s); for (const k in typed) if ($(k)) $(k).value = typed[k]; } fail(e); }
  busy = false;
}

/* ---------- start, rules and setup pages ---------- */
function page(html, where = '') {
  visit++; clearTimeout(timer); Demo.stop(); s = null; filesKey = ''; closeOver(); $('game').hidden = true; $('page').hidden = false; $('page').innerHTML = html; $('where').textContent = where; fail(''); scrollTo(0, 0);
}
const pieceList = () => `<div class="pieces">${Object.keys(ABOUT).map((p) => `${icon(p)}<div><strong>${p[0].toUpperCase() + p.slice(1)}</strong> ${ABOUT[p]}</div>`).join('')}</div>`;
const MODES = { me: ['pawn', 'Play', 'Safe standard rules. Just start.'], pc: ['knight', 'Watch', 'See demos, or a computer play.'], make: ['rook', 'Create', 'Your own code, rules and models.'] };
async function start() {
  home = await api('/api/home');
  $('quit').hidden = !home.app;
  const st = home.setup, ready = st.practice || st.ready;
  page(`<div class="two"><div><h1>Find the missing king</h1><p class="lead">An AI solves a coding problem in front of you, one chess move at a time. You decide where it goes.</p>
  <div class="modes">${Object.entries(home.phone ? { ...MODES, pc: ['knight', 'Watch', 'See three demo games.'], make: ['rook', 'Create', 'Your own rules.'] } : MODES).map(([k, [p, t, x]]) => `<button data-who="${k}" class="${who == k ? 'on' : ''}">${icon(p)}<strong>${t}</strong><span>${x}</span></button>`).join('')}</div>
  <div class="card">
  <div data-for="pc"><h2>Demo games</h2><p class="dim">Recorded, no AI needed. Turn the sound on.</p><div class="row"><button data-demo="win">A win</button><button data-demo="comeback">Repair, then win</button><button data-demo="stalemate">A stalemate</button></div><h2 style="margin-top:18px" ${home.phone ? 'hidden' : ''}>Or let a computer play now</h2></div>
  <div data-for="make">${home.phone ? '' : '<div class="row" style="margin-top:0"><button data-go="own" class="go">Build or fix my own thing</button><button data-go="advanced">Choose what each piece may do</button><button data-go="setup">Choose the models</button></div>'}${home.phone ? '<div class="row" style="margin-top:0"><button data-go="advanced">Choose what each piece may do</button></div>' : ''}
  <p class="dim" style="margin-top:8px">${home.custom_rules ? '<strong>Your own rules are on</strong> for games you start here.' : 'The standard rules are on until you change them.'} These games are unrated if you change something.</p></div>
  <div data-for="me"><label>Your name<input id="name" maxlength="30" autocomplete="nickname" value="${esc(localStorage.name || '')}"></label></div>
  <div data-for="me make"><label>Coding experience (sets how things are explained)<select id="level"><option value="beginner">New to coding</option><option value="some">Some experience</option><option value="expert">Experienced</option></select></label></div>
  <div id="live"><div data-for="pc"><label>Model in your seat<select id="model">${home.seats.map((m) => `<option>${esc(m)}</option>`).join('')}</select></label></div>
  <label>Problem<select id="prob"></select></label><p id="aim" style="margin-top:8px;font-weight:600"></p>
  <details style="margin-top:6px"><summary class="dim">The exact task</summary><p class="dim" id="what"></p></details>
  ${ready ? '' : `<p class="bad" style="margin-top:12px"><strong>One more thing before a real game:</strong> finish the setup.</p><div class="row"><button class="go" data-go="setup">Open setup</button></div>`}
  <div class="row"><button class="go" id="new" ${ready ? '' : 'disabled'}>Start game</button>${localStorage.game ? '<button id="cont">Continue last game</button>' : ''}</div>
  <p class="dim" style="margin-top:10px">${st.practice ? 'Practice mode: scripted pieces, no AI.' : home.phone ? 'Real games use your own AI key.' : 'Real games use your own AI account or computer.'}${home.phone ? ` <button class="link" data-practice="${st.practice ? '' : 1}">${st.practice ? 'Play with real AI' : 'Try it without AI'}</button>` : ''}</p></div></div></div>
  <div class="stack"><div class="card"><h2>Your search party</h2>${pieceList()}</div>
  <div class="card"><h2>Leaderboard</h2>${home.board.length ? `<table><tr><th>Player</th><th class="num">Elo</th><th class="num">Rated games</th></tr>${home.board.map((r) => `<tr><td>${esc(plain(r.player))}${r.player.startsWith('model:') ? ' <span class="dim">computer</span>' : ''}</td><td class="num">${r.elo}${r.games < home.provisional ? '?' : ''}</td><td class="num">${r.games}</td></tr>`).join('')}</table><p class="dim">? = provisional, fewer than ${home.provisional} rated games.</p>` : '<p class="dim" style="margin-top:6px">No rated games yet. People and computers share one scale.</p>'}</div></div></div>`);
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
  pick = p.id; $('aim').textContent = p.goal; $('what').textContent = p.own ? `The king is found when:${p.points.map((x) => '\n• ' + x).join('')}${p.checks.length ? '\nCommands: ' + p.checks.join('; ') : ''}` : p.statement;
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
  const wide = 'style="max-width:720px"', dict = window.PHONE && !canDictate ? '' : '<button data-mic="wish">Dictate</button>';
  page(`<h1>${from ? 'Next goal' : 'Build or fix something of your own'}</h1><p class="lead">${from ? 'Go on from where this game ended.' : 'White works on a copy. Your project is never changed, and at the end you download the result.'}</p>
  <div class="card step" ${wide}><b>1</b><div><h2>Say what you want</h2>
  ${area('wish', 'In your own words', 'One sentence is enough. An AI turns it into a goal, a checklist and fitting rules. You can change everything.', '', 3)}
  <label ${from ? 'hidden' : ''}>Your project (leave empty to start a new one)<input id="osrc" placeholder="~/projects/my-app or https://github.com/name/my-app" spellcheck="false"></label>
  <div class="row"><button class="go" id="plan">Prepare it for me</button>${dict}<button id="myself">I'll fill it in myself</button></div><p id="planmsg" role="status" class="dim" style="margin-top:8px"></p>
  <p class="dim" style="margin-top:8px"><strong>Your words and code go to the AI service you chose in Setup.</strong> Files that look like passwords or keys are left out, but check for yourself. These games are never sent to the AI-chess project.</p></div></div>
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
  <div class="row"><button class="go" id="mkown">Save and get ready</button><button id="home2">Cancel</button></div><p id="ownmsg" role="status"></p></div></div>`, 'My own project');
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
async function makePlan() {
  const b = $('plan'); b.disabled = true; $('planmsg').textContent = 'Reading your words and preparing the game. This takes up to a minute…'; fail('');
  try { await step2(await api('/api/plan', { wish: $('wish').value, source: $('osrc').value, game: $('mkown').dataset.game })); } catch (e) { fail(e); }
  if ($('plan')) { b.disabled = false; $('planmsg').textContent = ''; }
}
async function makeOwn() {
  const b = $('mkown'), v = (i) => $(i).value;
  b.disabled = true; $('ownmsg').textContent = 'Copying the project and trying the commands once…'; fail('');
  try {
    const p = await api('/api/project', { game: b.dataset.game, name: v('oname'), notes: v('onotes'), rules: ownRules, source: v('osrc'), goal: v('ogoal'), points: v('opoints').split('\n'), checks: v('ochecks').split('\n'), protected: v('oprot').split('\n'), tools: v('otools') });
    pick = p.id; if (who == 'pc') who = 'me';
    page(`<h1>Your game is saved</h1><p class="lead">${esc(p.title)}</p><div class="card" style="max-width:720px"><p>From now on it is in the problem list. Play it yourself, or watch a computer play it.</p>${p.left_out.length ? `<details><summary>${p.left_out.length} files were left out</summary><p class="dim">${p.left_out.map(esc).join('<br>')}</p></details>` : ''}
    ${!p.before ? '<p>You win when you confirm every point on your list.</p>' : `<h3 style="margin-top:12px">The commands before the game</h3><pre class="cmd">${esc(p.before)}</pre>${p.already_passes ? '<p class="bad">They already succeed, so they do not show that the goal is reached. Your own points decide.</p>' : '<p>They fail now, as they should. If a command fails because of a mistake in the command itself, correct it first: White cannot repair that.</p>'}`}
    <div class="row"><button class="go" data-own="me">Play it</button><button data-own="pc">Watch a computer play it</button></div></div>`, 'My own project');
  } catch (e) { b.disabled = false; $('ownmsg').textContent = ''; fail(e); }
}
async function advanced(note = '', r) {
  adv = r ? { ...adv, rules: r } : await api('/api/rules');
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
  <div class="row"><button class="go" id="saverules">Save rules</button><button id="resetrules">Back to the normal rules</button><button id="home2">Start page</button></div><p class="dim" style="margin-top:8px">New rules count from the next game. Whatever you choose, commands always run in the locked folder, and the queen and king always wait for your OK.</p>`, 'Advanced rules');
}
function readRules() {
  const l = (i) => $(i).value.split('\n'), c = (g) => [...document.querySelectorAll(`[data-${g}]`)].filter((e) => e.checked).map((e) => e.getAttribute('data-' + g));
  return { pawn_look: $('rlook').checked, off: c('off'), ask_first: c('ask_first'), blocked: l('rblock'), allowed: l('rallow'), protected: l('rprot'), king_checks: l('rking'), repairs: +$('rrep').value, words: +$('rwords').value, prompts: Object.fromEntries([...document.querySelectorAll('[data-told]')].map((e) => [e.dataset.told, e.value])) };
}
function rules() {
  page(`<h1>How to play</h1><p class="lead">White is an AI. You play Black, but you have no pieces: your moves are your answers and decisions.</p><div class="two"><div class="card"><h2>One game</h2><ol>
  <li>A pawn asks what you want. Answer in your own words.</li><li>White moves a piece. You see what it did, the code and the terminal.</li>
  <li>Say if it was <strong>clear</strong>, ask for a simpler explanation, or say it is <strong>not what you wanted</strong>. Then the piece is captured.</li>
  <li>The queen and the king wait for your OK before anything runs.</li><li>If the final run fails, White has three repair moves. After that it is stalemate. Nobody loses.</li>
  <li>At the end, explain the program in your own words to get your Elo.</li></ol></div>
  <div class="card"><h2>The score</h2><p>The bar beside the board is shared: high means you are both close to a working program that you understand.</p><p style="margin-top:8px"><strong>Mate in 3</strong> means at least three more moves are needed.</p><h2 style="margin-top:16px">The board</h2><p>Pieces move by the rules of chess. The <strong>row</strong> a piece aims for shows the stage of the work: 4 what you want, 5 know the data, 6 write the program, 7 test it, 8 the king. If a piece is shut in, a pawn steps aside first. Names such as <strong>Bb5</strong> mean: bishop to column b, row 5.</p><p style="margin-top:8px">The fog lifts as the work progresses. Asking for help never lowers your Elo. Hints cost a little.</p></div></div>`, 'How to play');
}
const dot = (n, ok) => `<b class="${ok ? 'done' : ''}">${ok ? '✓' : n}</b>`;
async function setup(note = '') {
  set = await api('/api/setup');
  const used = [...new Set(Object.entries(set.roles).filter(([k]) => k != 'judge').map(([, r]) => r.connection))], c = set.connections, sh = set.sharing;
  const conn = (x) => {
    const body = x.kind == 'codex'
      ? (x.ready ? '<p class="ok">Codex is installed and signed in.</p>' : `<p class="bad">Codex is not installed or not signed in.</p><p>Follow <a href="https://developers.openai.com/codex/cli" target="_blank" rel="noopener">OpenAI's instructions</a>, then run <span class="cmd">codex login</span></p>`) + '<p class="dim">Uses your own ChatGPT account and its limits. As the model name, enter <strong>default</strong> or one that Codex offers you.</p>'
      : x.kind == 'claude-code'
      ? (set.claude ? '<p class="ok">Claude Code is installed.</p>' : `<p class="bad">Claude Code is not installed.</p><p>Follow <a href="https://code.claude.com/docs/en/setup" target="_blank" rel="noopener">Anthropic's instructions</a>, then run <span class="cmd">claude</span> once in a terminal and sign in.</p>`) + '<p class="dim">Uses your own Claude account and its limits. AI-chess never sees your password.</p>'
      : `${x.url_editable ? `<label>Address<input data-url="${x.id}" value="${esc(x.url)}" placeholder="https://example.com/v1"></label>` : ''}<label>API key${x.needs_key ? '' : ' (usually not needed)'}<input type="password" autocomplete="off" data-key="${x.id}" placeholder="${x.has_key ? 'Saved. Type to replace it.' : 'Paste your key'}"></label>
        ${x.id == 'ollama' ? '<p class="dim">Start Ollama and download a model first. Small models often struggle with this game.</p>' : x.id == 'lmstudio' ? '<p class="dim">In LM Studio, load a model and start the local server.</p>' : `<p class="dim">Calls are billed by that service. ${set.phone ? 'The key is stored only in this app on this device. Set a spending limit for it at the service.' : 'The key is stored only on this computer, in a file only you can read.'}</p>`}<div class="row"><button data-save="${x.id}">Save</button></div>`;
    return `<details class="card" ${used.includes(x.id) && !x.ready ? 'open' : ''}><summary><strong>${esc(x.name)}</strong> <span class="${x.ready ? 'ok' : 'dim'}">${x.ready ? (x.needs_key || ['claude-code', 'codex'].includes(x.kind) ? 'ready' : 'ready when that app is running') : 'not set up'}${used.includes(x.id) ? ', in use' : ''}</span></summary><div style="margin-top:8px">${body}</div></details>`;
  };
  const fix = set.system == 'mac' ? 'Open Terminal, run the line below and accept the installation.<span class="cmd">xcode-select --install</span>' : 'On Ubuntu or Debian, run the line below, then restart the game.<span class="cmd">sudo apt install python3 bubblewrap</span>Ubuntu 24.04 and newer also need the <a href="https://github.com/tarakramr99-rgb/AI-chess#ubuntu-2404-and-newer" target="_blank" rel="noopener">step in the README</a>.';
  page(`<h1>Setup</h1><p class="lead">${set.ready ? 'Everything is ready. You can start a real game.' : 'Work through the steps with a number. A tick means done.'}</p>${note ? `<p class="ok" role="status" style="margin-bottom:12px">${esc(note)}</p>` : ''}<div class="stack">
  <div class="card step">${dot(1, !set.locked)}<div><h2>A safe place to run code</h2>${set.locked ? `<p class="bad">${esc(set.locked)}</p><p>${fix}</p>` : set.phone ? '<p>Programs run inside this app, in a locked page without internet that cannot see your key.</p>' : '<p>Commands run in a locked folder without internet, away from your personal files.</p>'}</div></div>
  <div class="card step">${dot(2, used.every((u) => c.find((x) => x.id == u).ready))}<div><h2>Connect an AI</h2><p>${set.phone ? 'Paste one key. The recommended game uses Anthropic. Signing in with Claude Code or Codex works only in the computer version.' : 'You need one of these. The recommended game uses Claude.'}</p><div class="stack" style="margin-top:10px;gap:8px">${c.map(conn).join('')}</div></div></div>
  <div class="card step">${dot(3, true)}<div><h2>Choose who plays each part</h2><p>The recommended line-up is already chosen. Any other line-up works too, but its games are unrated, so that Elo stays fair.</p>
  <div style="margin-top:10px">${Object.entries(set.role_names).map(([r, n]) => `<div class="role"><span>${esc(n)}</span><select aria-label="Connection for ${esc(n)}" data-rc="${r}">${c.map((x) => `<option value="${x.id}" ${set.roles[r].connection == x.id ? 'selected' : ''}>${esc(x.name)}</option>`).join('')}</select><input aria-label="Model for ${esc(n)}" data-rm="${r}" list="claudes" value="${esc(set.roles[r].model)}"></div>`).join('')}</div><datalist id="claudes">${set.seats.map((m) => `<option>${m}</option>`).join('')}</datalist>
  <div class="row"><button class="go" id="saveroles">Save line-up</button><button id="testroles">Test all connections</button><button id="recommended">Use the recommended line-up</button></div><p class="dim" id="tested" role="status"></p></div></div>
  <div class="card step">${dot(4, sh.asked || !sh.available)}<div><h2>Help improve the game (optional)</h2>${sharing(sh)}</div></div>
  ${set.phone && set.games > 1 ? `<div class="card"><h2>Space</h2><p>${set.games} games are saved on this device, with up to 2 MB each. Your Elo stays when you delete them.</p><div class="row"><button class="no" id="clean">Delete finished games, except the last one</button></div></div>` : ''}</div>`, 'Setup');
}
function sharing(h) {
  if (!h.available) return `<p>${set?.phone ? 'The phone version never sends your games.' : 'Automatic sharing is not connected yet.'} You can still download a finished game and send it yourself.</p>`;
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
/* Pieces move by the real rules of chess. The row they aim for is the stage of the work: 4 your wish, 5 the data,
   6 the program, 7 the test, 8 the king. If a piece is shut in, a pawn first makes way. */
const LET = { pawn: '', knight: 'N', bishop: 'B', rook: 'R', queen: 'Q' }, sq = (x, y) => 'abcdefgh'[x] + (y + 1);
const STAGES = [['4', 'What do you want?'], ['5', 'Know the data'], ['6', 'Write the program'], ['7', 'Test it'], ['8', 'The king: final run']];
const HOME = { rook: [0, 7], knight: [1, 6], bishop: [2, 5], queen: [3] };
const DIAG = [[1, 1], [-1, 1], [1, -1], [-1, -1]], LINE = [[0, 1], [1, 0], [-1, 0], [0, -1]];
function reach(q, c) {
  const at = (x, y) => c.some((o) => o.a && o.x == x && o.y == y), on = (x, y) => x >= 0 && x < 8 && y >= 0 && y < 7, out = [];
  if (q.p == 'pawn') { if (q.y < 5 && !at(q.x, q.y + 1)) { if (q.y == 1 && !at(q.x, 3)) out.push([q.x, 3]); out.push([q.x, q.y + 1]); } return out; }
  if (q.p == 'knight') return [[1, 2], [-1, 2], [2, 1], [-2, 1], [2, -1], [-2, -1], [1, -2], [-1, -2]].map(([a, b]) => [q.x + a, q.y + b]).filter(([x, y]) => on(x, y) && !at(x, y));
  for (const [a, b] of { bishop: DIAG, rook: LINE, queen: [...LINE, ...DIAG] }[q.p]) for (let x = q.x + a, y = q.y + b; on(x, y) && !at(x, y); x += a, y += b) out.push([x, y]);
  return out;
}
function choose(kind, c, row) { // the legal move that comes closest to the stage, fresh pieces first
  let best = null;
  for (const q of c) if (q.a && q.p == kind) for (const [x, y] of reach(q, c)) {
    const cost = kind == 'pawn' ? (q.y > 1) * 20 + [6, 5, 2, 1, 0, 3, 4, 7][x] - (y == 3) : Math.abs(y - row) * 4 + Math.abs(x - 3.6) * .5 + !!q.moved * 1.5 + (y < q.y) * 5 + (y == q.y) * 1;
    if (!best || cost < best.cost) best = { q, x, y, cost };
  }
  return best;
}
function layout(moves) {
  const c = [], name = {}; let last = null, stage = 0;
  for (const p in HOME) for (const x of HOME[p]) c.push({ id: p + x, p, x, y: 0, a: 1 });
  for (let x = 0; x < 8; x++) c.push({ id: 'pawn' + x, p: 'pawn', x, y: 1, a: 1 });
  const go = (b) => { const from = [b.q.x, b.q.y]; Object.assign(b.q, { x: b.x, y: b.y, moved: 1 }); return from; };
  for (const m of moves) {
    const row = Math.min(6, 3 + stage); stage = m.progress ?? stage;
    if (m.piece == 'king') { last = null; name[m.n] = 'e8'; continue; }
    if (!c.some((q) => q.p == m.piece && q.a)) { // all captured: a new one comes in on the first rows
      const spots = [...(HOME[m.piece] || []).map((x) => [x, 0]), ...[0, 1, 2].flatMap((y) => [...Array(8).keys()].map((x) => [x, y]))], t = spots.find(([x, y]) => !c.some((o) => o.a && o.x == x && o.y == y)) || [4, 0];
      c.push({ id: m.piece + 'r' + m.n, p: m.piece, x: t[0], y: t[1], a: 1 });
    }
    let b = choose(m.piece, c, row), way = '';
    if (!b) { // shut in: try every pawn step and keep the one that opens the best way
      let open = null;
      for (const q of c.filter((o) => o.a && o.p == 'pawn')) for (const [x, y] of reach(q, c)) {
        const old = [q.x, q.y]; [q.x, q.y] = [x, y]; const n = choose(m.piece, c, row); [q.x, q.y] = old;
        if (n && (!open || n.cost < open.cost)) open = { q, x, y, cost: n.cost };
      }
      if (open) { go(open); way = sq(open.x, open.y) + ' '; b = choose(m.piece, c, row); }
    }
    const q = b ? b.q : c.find((o) => o.a && o.p == m.piece), from = b ? go(b) : [q.x, q.y];
    name[m.n] = way + LET[m.piece] + sq(q.x, q.y);
    last = { q, from, m }; if (m.captured) q.a = 0;
  }
  return { c, last, name, stage };
}
function board() {
  const upto = sel ?? s.moves.length, moves = s.moves.slice(0, upto), { c, last, stage } = layout(moves), B = $('board'), at = (x, y) => `translate(${x * 100}%,${(7 - y) * 100}%)`;
  if (!B.children.length) {
    let h = '';
    for (let i = 0; i < 8; i++) h += `<span class="co" style="left:${i * 12.5 + 10.6}%;bottom:0;color:${i % 2 ? 'var(--dark)' : 'var(--light)'}">${'abcdefgh'[i]}</span><span class="co" style="left:.6%;top:${i * 12.5 + .3}%;color:${i % 2 ? 'var(--light)' : 'var(--dark)'}">${8 - i}</span>`;
    h += '<i class="hl" id="h1"></i><i class="hl" id="h2"></i>';
    for (let y = 4; y < 8; y++) h += `<i class="fog" data-y="${y}" style="width:100%;top:${(7 - y) * 12.5}%"></i>`;
    B.innerHTML = h + `<div id="q" style="transform:${at(4, 7)}">?</div>`; els = {};
  }
  $('stages').innerHTML = STAGES.map(([n, x], i) => `<li class="${i < stage || s.status == 'checkmate' && !sel ? 'done' : i == stage ? 'now' : ''}"><b>${n}</b>${s.own && i == 1 ? 'Know the code' : s.own && i == 2 ? 'Change the code' : x}</li>`).join('');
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
    const html = icon(q.p) + (g ? `<span class="badge ${g}">${MARK[g]}</span>` : '');
    if (e.dataset.h != html) { e.innerHTML = html; e.dataset.h = html; }
  }
  $('h1').hidden = $('h2').hidden = !last;
  if (last) { $('h1').style.transform = at(...last.from); $('h2').style.transform = at(last.q.x, last.q.y); }
  // A failed final run: a faint king shows where he should have been. He fades as the repairs run out.
  const failed = moves.filter((m) => m.piece == 'king' && m.exit), lastMove = moves.at(-1), seek = lastMove?.piece == 'king' && lastMove.exit == null && s.status == 'thinking' && !sel;
  const left = s.clock ?? 3, lost = s.status == 'stalemate' && !sel, ghost = failed.length && !won;
  $('q').hidden = won || !!ghost; $('q').classList.toggle('seek', seek); $('k')?.remove();
  if (!ghost) $('ghost')?.remove();
  else {
    let G = $('ghost');
    if (!G) { G = document.createElement('div'); G.id = 'ghost'; G.innerHTML = icon('king') + '<span>no king yet</span>'; G.style.transform = at(4, 7); B.append(G); }
    G.style.setProperty('--faint', lost ? 0 : .22 + .11 * left); G.classList.toggle('seek', seek); G.classList.toggle('lost', lost);
    if (G.dataset.n != failed.length) { G.dataset.n = failed.length; G.classList.remove('miss'); void G.offsetWidth; G.classList.add('miss'); }
  }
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
function code() {
  const f = files?.find((x) => x.name == fileName), m = picked(), C = $('code');
  $('files').innerHTML = (files || []).map((x) => `<button role="tab" aria-selected="${x == f}" class="${x == f ? 'on' : ''}" data-file="${esc(x.name)}">${esc(x.name)}</button>`).join('') + (more_files.length ? `<select id="morefiles" aria-label="Other files"><option value="">Other files…</option>${more_files.map((n) => `<option>${esc(n)}</option>`).join('')}</select>` : '');
  if (!f) { C.innerHTML = ''; return; }
  const mark = {};
  if (m?.piece == 'rook') f.changed.forEach((n) => (mark[n] = 'ch'));
  if (m?.piece == 'bishop' && m.args.file == f.name) for (let i = 0; i < Math.min(60, m.args.count); i++) mark[Math.max(1, m.args.start) + i] = 'rd';
  if (m?.piece == 'knight') for (const h of (m.output || '').matchAll(/^([^:\n]+):(\d+): /gm)) if (h[1] == f.name) mark[h[2]] = 'rd';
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
  ${hint && a ? `<ol>${a.best_moves.map((b) => `<li><strong>${esc(b.piece)}</strong>: ${esc(b.idea)} <span class="dim">${esc(b.why)}</span></li>`).join('')}</ol>` : a && !over && !sel && s.judge == 'human' ? '<button id="hint">Show the best next moves</button> <span class="dim">costs a little Elo</span>' : ''}`;
}
const canDictate = !!(window.SpeechRecognition || window.webkitSpeechRecognition);
const note = (l, r = 2) => `<label>${l}<textarea id="note" rows="${r}"></textarea></label>`, mic = window.PHONE && !canDictate ? '' : '<button data-mic>Dictate</button>';
const more = () => s.demo ? '' : `<p><a href="/api/transcript?id=${s.id}" target="_blank">Transcript</a>${s.own ? ` · <a href="/api/patch?id=${s.id}" download="ai-chess-${s.id}.patch">Download the changes</a><br><span class="dim">In your project folder, run: git apply ~/Downloads/ai-chess-${s.id}.patch</span>` : ''}${s.result && s.backend == 'live' && !s.own ? ` · <a href="/api/export?id=${s.id}" download="ai-chess-${s.id}.json">Download this game to share</a><br><span class="dim">Your name is left out, but everything you typed is included.</span>` : ''}</p>`;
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
    T.innerHTML = `${head(v, `Move ${v.n}: ${v.piece}`)}<p>${esc(v.explanation)}</p>${v.answer ? `<p><strong>Answer:</strong> ${esc(v.answer)}</p>` : ''}${v.comment ? `<p><strong>Note:</strong> ${esc(v.comment)}</p>` : ''}${v.rating && v.piece != 'king' ? `<p class="dim">Rated ${RATED[v.rating]}${v.captured ? `. Captured: ${esc(v.captured)}` : ''}</p>` : ''}${taught(v.n)}${r ? askTeacher(v.n) : ''}
      <div class="row"><button class="go" data-sel="0">Back to now</button>${can && (v.rating || v.piece == 'king') && !(r && v == m) ? `<button data-rw="${v.n}">${s.judge == 'human' ? 'Rewind to here' : 'Take over from here'}</button>` : ''}</div>`;
    return;
  }
  if (s.judge != 'human' && !r) {
    T.innerHTML = s.stopped ? '<h2>Stopped</h2><p>Continue, or choose a move in the list to take over from there.</p><div class="row"><button class="go" data-p="/api/retry">Continue</button></div>'
      : st == 'error' ? `<h2>The game paused</h2><p>${esc(s.error)}</p><div class="row"><button class="go" data-p="/api/retry">Try again</button></div>`
      : `<h2 class="dots">${st == 'thinking' ? 'White is thinking' : esc(plain(s.player)) + ' is deciding'}</h2>${m ? `<p>Move ${m.n}, ${m.piece}: ${esc(m.piece == 'pawn' ? m.args.question : m.explanation)}</p>` : ''}<div class="row"><button data-join>Join in: I play from here</button><button data-p="/api/stop">Stop the game</button></div>`;
  } else if (st == 'thinking') T.innerHTML = '<h2 class="dots">White is thinking</h2><p class="dim">This usually takes 10 to 30 seconds.</p>';
  else if (st == 'error') T.innerHTML = `<h2>The game paused</h2><p>${esc(s.error)}</p><div class="row"><button class="go" data-p="/api/retry">Try again</button><button data-go="setup">Check the setup</button></div>`;
  else if (st == 'awaiting_answer') T.innerHTML = `${head(m, 'A pawn asks you')}<p class="ask">${esc(m.args.question)}</p><p>${esc(m.explanation)}</p><p class="dim">${esc(m.args.why_it_matters)}</p><div class="opts">${m.args.options.map((o) => `<button data-opt="${esc(o)}">${esc(o)}</button>`).join('')}</div>${note('Your answer')}<div class="row"><button class="go" data-ans>Send answer</button><button data-conf>I don't understand the question</button>${mic}</div>`;
  else if (st == 'awaiting_approval') T.innerHTML = `${head(m, m.piece == 'king' ? (m.points ? 'Did we reach your goal?' : 'Ready for the final run?') : m.piece == 'queen' ? 'The queen asks to run a command' : `The ${m.piece} asks for your OK`)}<p>${esc(m.explanation)}</p>${m.piece == 'king' ? '' : `<pre class="cmd">${esc(m.piece == 'queen' ? m.args.command : typed(m) + (m.piece == 'rook' ? (m.args.old ? '\n\nReplace:\n' + m.args.old + '\n\nWith:' : '\n') + '\n' + m.args.text : ''))}</pre>`}${m.points ? `<fieldset class="points"><legend>Tick what is reached</legend>${m.points.map((p, i) => `<label class="ck"><input type="checkbox" data-met="${i}"><span>${esc(p.text)}${p.reached == null ? '' : `<small class="${p.reached ? 'ok' : 'bad'}">Engine: ${p.reached ? 'looks reached' : 'not yet'}. ${esc(p.evidence)}</small>`}</span></label>`).join('')}</fieldset>` : ''}<p class="dim">Expected: ${esc(m.expected)}</p>${note('Note to White (optional)')}<div class="row"><button class="go" data-ok="1">${m.piece == 'king' ? 'Go for checkmate' : m.piece == 'queen' ? 'Run it' : 'Allow it'}</button><button class="no" data-ok="">${m.piece == 'king' ? 'Not yet' : m.piece == 'queen' ? "Don't run it" : "Don't allow it"}</button>${mic}</div>`;
  else if (st == 'awaiting_rating') T.innerHTML = `${head(m, `The ${m.piece} ${m.piece == 'queen' ? 'ran a command' : DOES[m.piece]}`)}<p>${esc(m.explanation)}</p><p class="dim">Why now: ${esc(m.why)}</p>${note('Tell White something (optional)')}<label>Next piece<select id="next"><option value="">White chooses</option>${s.legal.map((p) => `<option value="${p}">${p}: ${DOES[p]}</option>`).join('')}</select></label><div class="row"><button class="go" data-r="clear">Clear, go on</button><button data-r="unclear">Explain it more simply</button><button class="no" data-r="not_wanted">Not what I wanted</button>${mic}</div>`;
  else T.innerHTML = `${head({ piece: 'king' }, st == 'checkmate' ? 'Checkmate: the king is found' : 'Stalemate: no repairs left')}<p>${st == 'checkmate' ? s.own ? 'Your goal is reached.' : 'The program runs and passes every check.' : 'The last run still failed. You can go back and try another line.'} Clear moves: ${Math.round(r.clarity * 100)}%. Steps: ${r.steps}.</p>${r.rewind_to != null ? `<p>The position was healthiest after move ${r.rewind_to}.</p><div class="row"><button data-rw="${r.rewind_to}">Rewind to move ${r.rewind_to}</button></div>` : ''}${review(r)}${s.recap != null && (r.review || r.review_error || !s.recap) ? lesson() + askTeacher() : ''}${thrift(r)}${home?.setup.sharing.available && !s.own && !home.setup.sharing.asked && r.parts ? sharing(home.setup.sharing) : ''}<div class="row">${s.own && !s.demo ? '<button class="go" data-go="next">Set the next goal from here</button>' : ''}<button data-go="start">Next game</button></div>${more()}`;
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
  if (!!s?.demo != !!n.demo) visit++;
  if (s?.id == n.id) sounds(s, n); else closeOver();
  if (s?.id != n.id) { $('board').innerHTML = ''; sel = null; filesKey = turnKey = extra = ''; fileName = ''; hintAt = -1; }
  s = n; if (!s.demo) { localStorage.game = s.id; Demo.stop(); } $('page').hidden = true; $('game').hidden = false; $('game').dataset.tab ||= 'play'; $('where').textContent = s.title;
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
/* The teacher: a lesson about the finished game, and answers to your questions. */
const VERDICT = { good: ['good', 'Good choice'], fine: ['inaccuracy', 'Fine'], better: ['mistake', 'There was a better move'] };
let quizPick = null;
const taught = (n) => { const x = s.lesson?.moves.find((q) => q.n == n); return x ? `<div class="teach"><b class="tag ${VERDICT[x.verdict][0]}">${VERDICT[x.verdict][1]}</b> ${esc(x.why)}${x.instead ? `<p><strong>Instead:</strong> ${esc(x.instead)}</p>` : ''}</div>` : ''; };
const asked = (n) => (s.asked || []).filter((q) => !n || q.move == n).map((q) => `<p><strong>You:</strong> ${esc(q.question)}</p><p>${esc(q.answer)}</p>`).join('');
const askTeacher = (n) => s.demo || s.recap == null ? '' : `<details class="thrift" ${s.asked?.length ? 'open' : ''}><summary><strong>Ask the teacher${n ? ` about move ${n}` : ''}</strong></summary>${asked(n)}<label>Your question<textarea id="askt" rows="2" maxlength="500" placeholder="${n ? 'Why this move, and not another?' : 'What should I have asked for earlier?'}"></textarea></label><div class="row"><button data-teach="${n || 0}">Ask</button>${mic.replace('data-mic', 'data-mic="askt"')}</div></details>`;
function lesson() {
  if (s.demo || s.recap == null) return '';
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
function draw() { players(); board(); turn(); moves(); engine(); term(); health(); loadFiles(); }
function poll() {
  clearTimeout(timer);
  if (s.demo) return;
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
  if (d.practice != null) { await api('/api/practice', { on: !!d.practice }); return start(); }
  if (d.go) return { setup, rules, start, own: () => own(), next: () => own({ game: s.id, protected: home.problems.find((p) => p.id == s.problem)?.protected || [] }), advanced: () => advanced(), demos: () => Demo.play('win') }[d.go]();
  if (d.demo != null) return Demo.press(d.demo);
  if (d.over) { closeOver(); if (d.over == 'recap') { sel = null; draw(); $('note')?.focus(); } else { if (matchMedia('(max-width:760px)').matches) document.querySelector('[data-tab=moves]').click(); sel = 1; draw(); } return; }
  if (d.who) { who = d.who; return mode(); }
  if (d.tab) { $('game').dataset.tab = d.tab; document.querySelectorAll('#tabs button').forEach((x) => x.classList.toggle('on', x == b)); if (d.tab == 'code') code(); return; }
  if (d.file) { fileName = d.file; return code(); }
  if (d.sel) { sel = +d.sel || null; if (sel == s.moves.length && !s.result) sel = null; return draw(); }
  if (d.opt != null) { $('note').value = d.opt; document.querySelectorAll('.opts button').forEach((x) => x.classList.toggle('on', x == b)); return $('note').focus(); }
  if ('ans' in d) return val().trim() ? send('/api/answer', { answer: val() }) : fail('Choose an option or type an answer.');
  if ('conf' in d) return send('/api/confused', { comment: val() });
  if (d.ok != null) return send('/api/approve', { ok: !!d.ok, comment: val(), met: [...document.querySelectorAll('[data-met]:checked')].map((x) => +x.dataset.met) });
  if (d.r) return send('/api/rate', { rating: d.r, comment: val(), next_piece: $('next').value });
  if (d.rw) closeOver();
  if (d.rw) return send('/api/rewind', { move: +d.rw, player: localStorage.name || '' });
  if (d.p) return send(d.p);
  if ('recap' in d) return val().trim() ? send('/api/recap', { text: val() }) : fail('Write a sentence or two first.');
  if ('skip' in d) return send('/api/recap', { text: '' });
  if ('mic' in d) return dictate(b);
  if ('lesson' in d) return teach({}, b);
  if (d.teach) return $('askt').value.trim() ? teach({ question: $('askt').value, move: +d.teach || null }, b) : $('askt').focus();
  if (d.quiz) { quizPick = +d.quiz; Fun.play(quizPick == s.lesson.quiz.right ? 'ask' : 'move'); turnKey = ''; return turn(); }
  if (d.orig) { document.querySelector(`[data-told=${d.orig}]`).value = adv.prompts[d.orig].text; return; }
  if (d.own) { who = d.own; return start(); }
  if ('join' in d) { const g = s.id; s = await api('/api/stop', { id: g }); return send('/api/rewind', { move: s.moves.filter((m) => m.rating || m.piece == 'king' && m.exit != null).length, player: localStorage.name || 'you' }); }
  if (d.save) { const u = document.querySelector(`[data-url=${d.save}]`), k = document.querySelector(`[data-key=${d.save}]`); await api('/api/setup/connection', { id: d.save, ...(u ? { url: u.value } : {}), ...(k.value ? { key: k.value } : {}) }); return setup('Saved.'); }
  if (d.share != null) { const h = (await api('/api/setup/sharing', { on: d.share == '1' })).sharing; if (s) { home.setup.sharing = h; turnKey = ''; return turn(); } return setup('Your choice is saved.'); }
  switch (b.id) {
    case 'home': case 'home2': return start();
    case 'quit': await api('/api/quit', {}); clearTimeout(timer); document.body.innerHTML = '<p style="padding:60px 20px;text-align:center;font-size:18px">AI-chess is closed. You can close this page too.</p>'; return;
    case 'sound': Fun.toggle(); return soundLabel();
    case 'mkown': return makeOwn();
    case 'plan': return makePlan();
    case 'clean': { if (!confirm('Delete the finished games on this device? This cannot be undone.')) return; const r = await api('/api/clean', { keep: localStorage.game }); return setup(`${r.deleted} games deleted.`); }
    case 'myself': return step2();
    case 'saverules': adv.rules = readRules(); await api('/api/rules', { rules: adv.rules }); return advanced('Your rules are saved.');
    case 'resetrules': await api('/api/rules', { rules: adv.default }); return advanced('The normal rules are back.');
    case 'new': if (who == 'me') localStorage.name = $('name').value; return send('/api/new', { custom: who == 'make', model: who == 'pc' ? $('model').value : null, player: $('name').value, level: $('level').value, problem: $('prob').value });
    case 'cont': return show(await api('/api/state?id=' + localStorage.game));
    case 'hint': { const g = s, k = s.moves.length; await send('/api/hint'); if (s?.id == g.id && !s.demo && s.hints > g.hints) { hintAt = k; draw(); } return; }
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
  r.onresult = (v) => { const n = $(b.dataset.mic || 'note'); if (n) n.value = (n.value + ' ' + v.results[0][0].transcript).trim(); };
  r.onerror = (v) => fail('Dictation failed: ' + v.error); r.onend = () => (b.textContent = 'Dictate'); r.start();
}
document.addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) click(b).catch(fail); });
document.addEventListener('change', (e) => {
  if (e.target.id == 'prob') what();
  if (e.target.id == 'morefiles' && e.target.value) { extra = fileName = e.target.value; loadFiles(); }
});
document.addEventListener('keydown', (e) => { if (e.key == 'Escape' && !$('over').hidden) closeOver(); });
const soundLabel = () => { $('sound').textContent = Fun.on() ? 'Sound on' : 'Sound off'; $('sound').setAttribute('aria-pressed', Fun.on()); };
soundLabel();
start().catch(fail);
