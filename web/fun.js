'use strict';
/* Sounds and confetti, made here from scratch: no recordings, no downloads. */
const Fun = (() => {
  let ctx, out;
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const on = () => localStorage.sound != 'off';
  function ready() {
    if (!on()) return false;
    ctx ||= new (window.AudioContext || window.webkitAudioContext)();
    if (!out) { out = ctx.createDynamicsCompressor(); const g = ctx.createGain(); g.gain.value = .6; out.connect(g).connect(ctx.destination); }
    if (ctx.state == 'suspended') ctx.resume();
    return ctx.state != 'closed';
  }
  function tone(f, at, len, vol = .25, type = 'sine', to = f) {
    const t = ctx.currentTime + at, o = ctx.createOscillator(), g = ctx.createGain();
    o.type = type; o.frequency.setValueAtTime(f, t); o.frequency.exponentialRampToValueAtTime(to, t + len);
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(vol, t + .008); g.gain.exponentialRampToValueAtTime(.0008, t + len);
    o.connect(g).connect(out); o.start(t); o.stop(t + len + .02);
  }
  function knock(at = 0, vol = .7, pitch = 1) { // wood on wood: a short filtered noise and a low thump
    const t = ctx.currentTime + at, n = ctx.sampleRate * .06 | 0, b = ctx.createBuffer(1, n, ctx.sampleRate), d = b.getChannelData(0);
    for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * Math.exp(-i / n * 9);
    const s = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain();
    s.buffer = b; f.type = 'bandpass'; f.frequency.value = 1500 * pitch; f.Q.value = 1.2; g.gain.value = vol;
    s.connect(f).connect(g).connect(out); s.start(t); tone(230 * pitch, at, .09, vol * .6, 'sine', 120 * pitch);
  }
  function brass(f, at, len, vol = .11) { // three slightly different horns through an opening filter
    const t = ctx.currentTime + at, lp = ctx.createBiquadFilter(), g = ctx.createGain();
    lp.type = 'lowpass'; lp.frequency.setValueAtTime(500, t); lp.frequency.linearRampToValueAtTime(3200, t + .06); lp.frequency.linearRampToValueAtTime(1500, t + len);
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(vol, t + .03); g.gain.setValueAtTime(vol, t + len * .7); g.gain.linearRampToValueAtTime(0, t + len);
    for (const k of [-6, 0, 6]) { const o = ctx.createOscillator(); o.type = 'sawtooth'; o.frequency.value = f; o.detune.value = k; o.connect(lp); o.start(t); o.stop(t + len + .02); }
    lp.connect(g).connect(out);
  }
  const SOUNDS = {
    move: () => knock(),
    capture: () => { knock(0, .8, 1.25); knock(.07, .9, .8); },
    ask: () => { knock(); tone(660, .1, .18, .12); tone(880, .22, .25, .12); },
    allow: () => { knock(); tone(520, .1, .2, .12, 'triangle'); tone(520, .28, .2, .12, 'triangle'); },
    fail: () => { knock(0, .8, .7); tone(311, .08, .3, .16, 'triangle'); tone(233, .32, .5, .16, 'triangle'); },
    win: () => {
      [[392, 0, .13], [523, .15, .13], [659, .3, .13], [784, .45, .32], [659, .8, .14], [784, .96, 1.1]].forEach(([f, a, l]) => { brass(f, a, l); brass(f / 2, a, l, .07); });
      [523, 659, 1047].forEach((f) => brass(f, .96, 1.1, .07));
      [1568, 2093, 2637, 3136].forEach((f, i) => tone(f, 1.1 + i * .09, .7, .05));
    },
    draw: () => [[523, 0], [466, .28], [392, .56], [349, .9]].forEach(([f, a]) => { tone(f, a, .7, .16, 'triangle'); tone(f / 2, a, .8, .1); }),
  };
  function play(name) { try { if (ready()) SOUNDS[name](); } catch { /* a missing sound must never stop the game */ } }
  function confetti() {
    if (calm.matches) return;
    const c = document.createElement('canvas'), g = c.getContext('2d'), W = (c.width = innerWidth), H = (c.height = innerHeight), t0 = performance.now();
    c.id = 'confetti'; document.body.append(c);
    const col = ['#f0c04a', '#81b64c', '#ebecd0', '#f0806e', '#8fc3f0', '#d5a6e0'];
    const bits = Array.from({ length: Math.min(320, 110 + W / 7 | 0) }, (_, i) => { const l = i % 2, a = Math.random() * .9 + .35, v = Math.random() * .75 + .55; return { x: l ? 0 : W, y: H * .75, vx: Math.cos(a) * v * W * (l ? .8 : -.8), vy: -Math.sin(a) * v * H * 1.35, r: Math.random() * 6, s: Math.random() * 7 + 5, c: col[i % col.length] }; });
    (function frame(now) {
      const t = (now - t0) / 1000;
      g.clearRect(0, 0, W, H);
      if (t > 5 || !c.isConnected) return c.remove();
      g.globalAlpha = Math.min(1, 5 - t);
      for (const b of bits) {
        const k = (1 - Math.exp(-1.6 * t)) / 1.6;
        g.save(); g.translate(b.x + b.vx * k + Math.sin(t * 3 + b.r) * 14, b.y + b.vy * k + H * .1 * t * t); g.rotate(b.r + t * 4); g.scale(1, Math.cos(t * 7 + b.r)); g.fillStyle = b.c; g.fillRect(-b.s / 2, -b.s / 3, b.s, b.s / 1.6); g.restore();
      }
      requestAnimationFrame(frame);
    })(t0);
  }
  return { play, confetti, on, toggle() { localStorage.sound = on() ? 'off' : 'on'; if (on()) play('move'); } };
})();
