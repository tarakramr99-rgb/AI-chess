// Plays 2,000 random games on the board and looks for moves that break the rules of chess: node tests/board.mjs
import fs from 'node:fs';
const page = fs.readFileSync(new URL('../web/app.js', import.meta.url), 'utf8');
const code = page.slice(page.indexOf('const LET ='), page.indexOf('function board()'));
const { layout } = new Function(code + ';return { layout }')();
const KINDS = ['pawn', 'knight', 'bishop', 'rook', 'queen'], random = (n) => Math.floor(Math.random() * n);
const fits = {
  pawn: (x, y, up) => !x && up > 0 && y < 3, knight: (x, y) => x * y == 2, bishop: (x, y) => x == y,
  rook: (x, y) => !x || !y, queen: (x, y) => x == y || !x || !y,
};
let wrong = 0, total = 0;
for (let g = 0; g < 2000; g++) {
  const moves = [];
  let progress = 0, before = null;
  for (let n = 1; n <= 24; n++) {
    if (random(5) == 0) progress = Math.min(4, progress + 1);
    moves.push({ n, piece: n == 1 ? 'pawn' : KINDS[random(5)], progress, captured: random(7) == 0 });
    const now = layout(moves), on = now.c.filter((q) => q.a), taken = new Set(on.map((q) => q.x + ',' + q.y));
    total++;
    if (taken.size != on.length || on.some((q) => q.y < 0 || q.y > 6)) wrong++; // two on one square, or on the king's row
    if (before) {
      const moved = [];
      for (const q of before.c.filter((o) => o.a)) {
        const r = now.c.find((o) => o.id == q.id);
        if (r.x == q.x && r.y == q.y) continue;
        moved.push(q);
        if (!fits[q.p](Math.abs(r.x - q.x), Math.abs(r.y - q.y), r.y - q.y)) wrong++;
        const pawn = moved.length > 1 && moved.find((o) => o != q && o.p == 'pawn'); // it made way first
        if (q.p != 'knight') { // nobody may stand in between
          const sx = Math.sign(r.x - q.x), sy = Math.sign(r.y - q.y);
          for (let x = q.x + sx, y = q.y + sy; x != r.x || y != r.y; x += sx, y += sy) {
            const there = before.c.find((o) => o.a && o.x == x && o.y == y);
            if (there && now.c.find((o) => o.id == there.id && o.x == x && o.y == y) && there != pawn) wrong++;
          }
        }
      }
      if (moved.length > 2) wrong++;
    }
    before = now;
  }
}
console.log(`${total} moves, ${wrong} against the rules`);
process.exit(wrong ? 1 : 0);
