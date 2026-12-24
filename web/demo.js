'use strict';
/* Plays back three recorded games, so you can see and hear every effect without an AI. See tools/make_demo.py. */
const Demo = (() => {
  let games, kind = '', at = 0, timer, paused = false;
  const bar = () => {
    let b = $('demobar');
    if (!b) { b = document.createElement('div'); b.id = 'demobar'; document.body.append(b); }
    b.innerHTML = Object.entries(games).map(([k, g]) => `<button data-demo="${k}" class="${k == kind ? 'on' : ''}">${esc(g.title)}</button>`).join('') + `<button data-demo="pause">${paused ? 'Continue' : 'Pause'}</button><button data-go="start">Close</button>`;
  };
  function step() {
    const f = games[kind].frames[at];
    if (!f) return;
    // the first picture is a new game, so that every sound and effect after it is triggered as in a real one
    show({ ...f.state, demo: true, files: f.files, models: { player: 'demo' }, hints: 0, captures: f.state.captures || [] });
    $('caption').hidden = false; $('caption').textContent = f.say;
    clearTimeout(timer);
    if (f.press) timer = setTimeout(() => { $('turn').querySelector(f.press)?.classList.add('pressed'); timer = setTimeout(next, 900); }, f.ms - 900);
    else timer = setTimeout(next, f.ms);
  }
  const next = () => { if (paused) return; at++; step(); };
  async function play(k) {
    games ||= await (await fetch('./demo.json')).json();
    stop(); closeOver(); s = null; kind = k; at = 0; paused = false; bar(); step();
  }
  function stop() { clearTimeout(timer); kind = ''; $('demobar')?.remove(); $('caption').hidden = true; }
  function press(what) {
    if (what == 'skip') { at++; return step(); }
    if (what != 'pause') return play(what);
    paused = !paused; bar(); clearTimeout(timer); if (!paused) next();
  }
  const menu = () => Object.entries(games).filter(([k]) => k != kind).map(([k, g]) => `<button data-demo="${k}">Watch: ${esc(g.title.toLowerCase())}</button>`).join('') + '<button class="go" data-go="start">Play it myself</button>';
  return { play, stop, press, menu };
})();
