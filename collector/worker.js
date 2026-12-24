// AI-chess collector: receives games that players chose to share.
// Anyone may add a game or delete their own. Only the owner may read. No IP addresses are stored, only a daily hash that is deleted after a day.
const MAX_BYTES = 1_500_000, PER_PLAYER_DAY = 30, PER_ADDRESS_DAY = 100, TOTAL_DAY = 1000, KEEP_DAYS = 365, MAX_DB = 450_000_000;
const PIECES = new Set(["pawn", "knight", "bishop", "rook", "queen", "king"]);
const HEX32 = /^[0-9a-f]{32}$/, HEX64 = /^[0-9a-f]{64}$/, GAME = /^\d{8}-\d{6}-[0-9a-f]{4}$/;

const reply = (status, body) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
const sha = async (s) => [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)))].map((b) => b.toString(16).padStart(2, "0")).join("");

async function readLimited(request) {
  // Count the real bytes: the content-length header can lie.
  if (!request.body) return "";
  const reader = request.body.getReader(), parts = [];
  let size = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.length;
    if (size > MAX_BYTES) { await reader.cancel(); return null; }
    parts.push(value);
  }
  const all = new Uint8Array(size);
  let at = 0;
  for (const p of parts) { all.set(p, at); at += p.length; }
  return new TextDecoder().decode(all);
}

export function validGame(g) {
  return !!g && typeof g === "object" && GAME.test(g.id) && /^[a-z0-9_-]{1,40}$/.test(g.problem)
    && typeof g.player === "string" && g.player.length < 140 && (g.judge === "human" || g.judge === "computer")
    && Array.isArray(g.moves) && g.moves.length > 0 && g.moves.length < 100 && g.moves.every((m) => m && PIECES.has(m.piece))
    && !!g.result && ["checkmate", "stalemate"].includes(g.result.outcome);
}

async function add(request, env) {
  const ip = request.headers.get("cf-connecting-ip") || "none"; // used for the limits only
  if (env.LIMIT) {
    if (!(await env.LIMIT.limit({ key: ip })).success) return reply(429, { error: "Too many uploads. Try again later." });
  }
  const text = await readLimited(request);
  if (text === null) return reply(413, { error: "The game is too large." });
  let b;
  try { b = JSON.parse(text); } catch { return reply(400, { error: "Not JSON." }); }
  if (!b || b.format !== 1 || b.consent !== true || !HEX32.test(b.install) || !HEX64.test(b.delete_hash) || !validGame(b.game))
    return reply(400, { error: "Not a valid shared game." });
  const day = new Date().toISOString().slice(0, 10), install = await sha(b.install);
  const r = await env.DB.prepare("SELECT COUNT(*) AS total, COALESCE(SUM(install = ?1), 0) AS mine FROM games WHERE day = ?2").bind(install, day).all(), n = r.results[0];
  if (r.meta && r.meta.size_after > MAX_DB) return reply(503, { error: "The collection is full." });
  if (n.mine >= PER_PLAYER_DAY || n.total >= TOTAL_DAY) return reply(429, { error: "The daily limit is reached." });
  const who = await sha([env.OWNER_TOKEN, day, ip].join());
  const sent = await env.DB.prepare("INSERT INTO senders (day, who, n) VALUES (?1, ?2, 1) ON CONFLICT (day, who) DO UPDATE SET n = n + 1 RETURNING n").bind(day, who).first();
  if (sent.n > PER_ADDRESS_DAY) return reply(429, { error: "The daily limit is reached." });
  const id = await sha(install + b.game.id); // sending a game twice changes nothing
  await env.DB.prepare("INSERT INTO games (id, install, day, delete_hash, game) VALUES (?1, ?2, ?3, ?4, ?5) ON CONFLICT (id) DO NOTHING")
    .bind(id, install, day, b.delete_hash, JSON.stringify(b.game)).run();
  return reply(200, { id });
}

async function remove(request, env) {
  let b;
  try { b = JSON.parse(await readLimited(request)); } catch { b = null; }
  if (!b || !HEX64.test(b.id) || !HEX32.test(b.secret)) return reply(400, { error: "Not a valid delete request." });
  await env.DB.prepare("DELETE FROM games WHERE id = ?1 AND delete_hash = ?2").bind(b.id, await sha(b.secret)).run();
  const left = await env.DB.prepare("SELECT 1 AS x FROM games WHERE id = ?1").bind(b.id).first();
  return left ? reply(403, { error: "Wrong delete code." }) : reply(200, { deleted: true });
}

async function list(request, env, url) {
  const given = (request.headers.get("authorization") || "").replace(/^Bearer /, "");
  if (!env.OWNER_TOKEN || env.OWNER_TOKEN.length < 32 || (await sha(given)) !== (await sha(env.OWNER_TOKEN))) return reply(401, { error: "Owner only." });
  const after = Math.max(0, parseInt(url.searchParams.get("after") || "0", 10) || 0);
  const { results } = await env.DB.prepare("SELECT n, game FROM games WHERE n > ?1 ORDER BY n LIMIT 10").bind(after).all();
  return reply(200, { games: results.map((r) => JSON.parse(r.game)), next: results.length ? results[results.length - 1].n : null });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url), route = request.method + " " + url.pathname;
    try {
      if (route === "POST /v1/games") return await add(request, env);
      if (route === "POST /v1/delete") return await remove(request, env);
      if (route === "GET /v1/games") return await list(request, env, url);
      if (route === "GET /") return reply(200, { service: "AI-chess collector", keeps_days: KEEP_DAYS });
      return reply(404, { error: "Not found." });
    } catch (e) {
      console.error(e && e.message);
      return reply(500, { error: "The collector had a problem." });
    }
  },
  async scheduled(event, env) {
    const old = new Date(Date.now() - KEEP_DAYS * 864e5).toISOString().slice(0, 10);
    await env.DB.prepare("DELETE FROM games WHERE day < ?1").bind(old).run();
    await env.DB.prepare("DELETE FROM senders WHERE day < ?1").bind(new Date().toISOString().slice(0, 10)).run();
  },
};
