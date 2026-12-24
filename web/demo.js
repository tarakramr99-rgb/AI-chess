'use strict';
/* Plays back recorded games, so you can see and hear every effect without an AI. See tools/make_demo.py.
   The Create demo also walks through the real pages. While it does, they get recorded answers and can't be clicked. */
const Demo = (() => {
  let games, kind = '', at = 0, timer, paused = false, paging = false, before = null, run = 0;
  const canned = (path) => paging ? (games[kind]?.frames[at]?.api || {})[path.split('?')[0]] || games[kind]?.api[path.split('?')[0]] : null;
  const bar = () => { // two small buttons at the top, so that the screen stays free
    $('demobar').hidden = false;
    $('demobar').innerHTML = `<button data-demo="pause">${paused ? 'Continue' : 'Pause'}</button><button data-demo="exit">Exit<span class="wide"> demo</span></button>`;
  };
  const shown = () => Object.entries(games).filter(([k]) => k != 'create' || !window.PHONE);
  const mark = (q, c) => { document.querySelectorAll('.' + c).forEach((x) => x.classList.remove(c)); const x = q && document.querySelector(q); x?.classList.add(c); return x; };
  let spot; // where the caption belongs in a game; on the other pages it floats above the buttons
  const lock = (on) => {
    paging = on; $('page').inert = on;
    const c = $('caption'); spot ||= [c.parentNode, c.nextSibling];
    if (on != c.classList.contains('float')) { c.classList.toggle('float', on); if (on) document.body.append(c); else spot[0].insertBefore(c, spot[1]); }
  };
  async function walk(f) { // one picture of a real page
    const mine = run, pid = games.create.api['/api/project'].id;
    lock(true); if (f.api) home = null;
    const go = { start: () => { who = 'make'; return start(); }, rules: () => advanced(), setup: () => setup(), own: () => own(), plan: makePlan, saved: makeOwn, learned: () => engineRoom(pid), games: () => pastGames() }[f.page];
    try { await go?.(); } catch (e) { if (e != LATE) throw e; }
    if (mine != run) return;
    for (const [i, v] of Object.entries(f.fill || {})) $(i).value = v;
    const x = mark(f.look || f.press, 'looked');
    for (let d = x?.closest('details'); d; d = d.parentElement.closest('details')) d.open = true;
    x?.scrollIntoView({ block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
    $('caption').hidden = false; $('caption').textContent = f.say;
    clearTimeout(timer);
    if (paused) return;
    timer = f.press ? setTimeout(() => { mark(f.press, 'pressed')?.scrollIntoView({ block: 'nearest' }); timer = setTimeout(next, 900); }, f.ms - 900) : setTimeout(next, f.ms);
  }
  function step() {
    const f = games[kind].frames[at];
    if (!f) return;
    if (!f.state) return walk(f).catch(fail);
    lock(false);
    // the first picture is a new game, so that every sound and effect after it is triggered as in a real one
    if (!f.sel) sel = null;
    show({ ...f.state, demo: true, files: f.files, models: { player: 'demo' }, hints: 0, captures: f.state.captures || [] });
    if (f.sel) { sel = f.sel; Layout.open('code'); draw(); }
    if (f.scroll) setTimeout(() => { closeOver(); $('turn').scrollTo({ top: 400, behavior: 'smooth' }); }, 200);
    $('caption').hidden = false; $('caption').textContent = f.say;
    clearTimeout(timer);
    if (f.press) timer = setTimeout(() => { $('turn').querySelector(f.press)?.classList.add('pressed'); timer = setTimeout(next, 900); }, f.ms - 900);
    else timer = setTimeout(next, f.ms);
  }
  const next = () => { if (paused) return; at++; step(); };
  async function play(k) {
    games ||= await (await fetch('./demo.json')).json();
    stop(); closeOver(); s = null; before = { home, set, adv, who, pick, ownRules }; kind = k; at = 0; paused = false; bar(); step();
  }
  function stop() {
    clearTimeout(timer); run++; kind = ''; lock(false);
    if (before) { ({ home, set, adv, who, pick, ownRules } = before); before = null; offers = {}; }
    $('demobar').hidden = true; $('caption').hidden = true; }
  function press(what) {
    if (what == 'skip') { at++; return step(); }
    if (what == 'exit') { stop(); who = 'pc'; return start().catch(fail); } // back to the list of demos
    if (what != 'pause') return play(what);
    paused = !paused; bar(); clearTimeout(timer); if (!paused) next();
  }
  const menu = () => shown().filter(([k]) => k != kind).map(([k, g]) => `<button data-demo="${k}">Watch: ${esc(g.title.toLowerCase())}</button>`).join('') + '<button class="go" data-go="start">Play it myself</button>';
  return { play, stop, press, menu, canned, paging: () => paging };
})();
