// Plays 1,000 random games on the board and looks for steps that break the rules of chess: node tests/board.mjs
import fs from 'node:fs';
const page = fs.readFileSync(new URL('../web/app.js', import.meta.url), 'utf8');
const code = page.slice(page.indexOf('const PCT ='), page.indexOf('let boardAt'));
const { layout } = new Function(code + ';return { layout }')();
const KINDS = ['pawn', 'knight', 'bishop', 'rook', 'queen'], random = (n) => Math.floor(Math.random() * n);
const fits = {
  pawn: (x, y, up, from) => !x && (up == 1 || up == 2 && from == 1), knight: (x, y) => x * y == 2, bishop: (x, y) => x == y,
  rook: (x, y) => !x || !y, queen: (x, y) => x == y || !x || !y,
};
const wrong = {}, bad = (why) => { wrong[why] = (wrong[why] || 0) + 1; };
let total = 0, steps = 0, exact = 0, pieces = 0, falls = 0, stuck = 0;
for (let g = 0; g < 1000; g++) {
  const moves = [];
  let progress = 0, before = layout([]);
  for (let n = 1; n <= 24; n++) {
    const old = progress, piece = n == 1 ? 'pawn' : [...KINDS, 'king'][random(6)], m = { n, piece, captured: piece != 'king' && random(7) == 0 };
    const waiting = layout([...moves, m]);
    progress = random(6) == 0 ? Math.max(0, progress - 1 - random(2)) : random(3) == 0 ? Math.min(4, progress + 1) : progress;
    moves.push({ ...m, progress, exit: 1 });
    const now = layout(moves), at = new Map(before.c.filter((q) => q.a).map((q) => [q.id, { ...q }]));
    for (const q of now.c) if (!before.c.some((o) => o.id == q.id)) at.set(q.id, { ...q, x: null }); // a new one came in
    total++;
    if (!waiting.steps.every((x, i) => JSON.stringify(x) == JSON.stringify(now.steps[i]))) bad('the wait and the result start differently');
    for (const { id, from, to } of now.steps) {
      const q = at.get(id), x = to[0] - from[0], y = to[1] - from[1]; steps++;
      if (q.x == null) [q.x, q.y] = from;
      if (q.x != from[0] || q.y != from[1]) bad('starts somewhere else');
      if (!fits[q.p](Math.abs(x), Math.abs(y), y, from[1])) bad('not how a ' + q.p + ' moves');
      if (q.p != 'knight') for (let i = 1; i < Math.max(Math.abs(x), Math.abs(y)); i++) for (const o of at.values()) if (o.x == from[0] + Math.sign(x) * i && o.y == from[1] + Math.sign(y) * i) bad('jumps over a piece');
      for (const o of at.values()) if (o != q && o.x == to[0] && o.y == to[1]) bad('lands on a piece');
      [q.x, q.y] = to;
    }
    for (const q of now.c.filter((o) => o.a)) {
      const o = at.get(q.id); if (o.x != null && (o.x != q.x || o.y != q.y)) bad('moved without a step');
      if (q.y < 0 || q.y > 6) bad('off the board');
      if (progress < old && q.p != 'pawn') { falls++; if (q.y > 2 + progress) stuck++; }
    }
    if (now.last && now.last.q.p != 'pawn') { pieces++; exact += now.last.q.y == 2 + progress; }
    before = now;
  }
}
const n = Object.values(wrong).reduce((a, b) => a + b, 0);
console.log(`${total} moves in ${steps} steps, ${n} against the rules; ${(100 * exact / pieces).toFixed(1)}% stand on the row of the work, ${stuck} of ${falls} had no legal way back`, n ? wrong : '');
process.exit(n || exact / pieces < .95 || stuck / falls > .01 ? 1 : 0); // the games are random: usually 0.3 to 0.5% stay where they are
