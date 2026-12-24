// Run: node collector/test.mjs   Tests the worker with a small stand-in for Cloudflare's database.
import assert from "node:assert/strict";
import { DatabaseSync } from "node:sqlite";
import fs from "node:fs";
import worker from "./worker.js";

const db = new DatabaseSync(":memory:");
db.exec(fs.readFileSync(new URL("./schema.sql", import.meta.url), "utf8"));
const DB = { prepare: (sql) => ({ bind: (...v) => { const s = db.prepare(sql); return { first: async () => s.get(...v) ?? null, all: async () => ({ results: s.all(...v) }), run: async () => s.run(...v) }; } }) };
const env = { DB, OWNER_TOKEN: "o".repeat(40) };
const call = async (method, path, body, headers = {}) => {
  const r = await worker.fetch(new Request("https://x" + path, { method, headers, body: body === undefined ? undefined : typeof body === "string" ? body : JSON.stringify(body) }), env);
  return [r.status, await r.json()];
};
const hash = async (s) => Buffer.from(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s))).toString("hex");
const secret = "a".repeat(32), owner = { authorization: "Bearer " + env.OWNER_TOKEN };
const game = (n) => ({ id: "20261224-120000-" + n.toString(16).padStart(4, "0"), problem: "titanic", player: "player-1", judge: "human", moves: [{ piece: "pawn" }], result: { outcome: "checkmate" } });
const send = async (g, extra = {}) => call("POST", "/v1/games", { format: 1, consent: true, install: "b".repeat(32), delete_hash: await hash(secret), game: g, ...extra });

const [ok, { id }] = await send(game(1));
assert.equal(ok, 200);
assert.equal((await send(game(1)))[1].id, id);
assert.equal(db.prepare("SELECT COUNT(*) c FROM games").get().c, 1, "no duplicates");
for (const bad of [{ consent: false }, { consent: "yes" }, { install: "me" }, { format: 2 }, { game: {} }, { game: { ...game(2), id: "../x" } }, { game: { ...game(2), moves: [{ piece: "dragon" }] } }])
  assert.equal((await send(game(2), bad))[0], 400, JSON.stringify(bad));
assert.equal((await call("POST", "/v1/games", "{"))[0], 400);
assert.equal((await send({ ...game(3), solution: "x".repeat(1_600_000) }))[0], 413);
assert.equal((await call("GET", "/v1/games"))[0], 401);
assert.equal((await call("GET", "/v1/games", undefined, { authorization: "Bearer wrong" }))[0], 401);
const [s, page] = await call("GET", "/v1/games", undefined, owner);
assert.deepEqual([s, page.games.length, page.games[0].id], [200, 1, game(1).id]);
assert.equal((await call("POST", "/v1/delete", { id, secret: "c".repeat(32) }))[0], 403);
assert.equal((await call("POST", "/v1/delete", { id, secret }))[0], 200);
assert.equal((await call("GET", "/v1/games", undefined, owner))[1].games.length, 0);
for (let i = 0; i < 30; i++) assert.equal((await send(game(100 + i)))[0], 200);
assert.equal((await send(game(200)))[0], 429, "daily limit per player");
assert.equal((await send(game(200), { install: "d".repeat(32) }))[0], 200, "others are not blocked");
const from = async (ip, n) => (await call("POST", "/v1/games", { format: 1, consent: true, install: n.toString(16).padStart(32, "0"), delete_hash: await hash(secret), game: game(n) }, { "cf-connecting-ip": ip }))[0];
const many = []; for (let i = 0; i < 101; i++) many.push(await from("192.0.2.1", 1000 + i));
assert.deepEqual([many.filter((x) => x === 200).length, many.at(-1), await from("192.0.2.2", 2000)], [100, 429, 200], "one address cannot use up the day");
assert.equal(JSON.stringify(db.prepare("SELECT * FROM senders").all()).includes("192.0.2"), false, "no addresses are stored");
const p1 = (await call("GET", "/v1/games", undefined, owner))[1], p2 = (await call("GET", "/v1/games?after=" + p1.next, undefined, owner))[1];
assert.deepEqual([p1.games.length, p2.games.length, p1.games[9].id === p2.games[0].id], [10, 10, false]);
db.exec("UPDATE games SET day = '2020-01-01'");
await worker.scheduled({}, env);
assert.equal(db.prepare("SELECT COUNT(*) c FROM games").get().c, 0, "old games are deleted");
env.LIMIT = { limit: async () => ({ success: false }) };
assert.equal((await send(game(1)))[0], 429);
env.OWNER_TOKEN = "";
assert.equal((await call("GET", "/v1/games", undefined, { authorization: "Bearer " }))[0], 401, "no token set means nobody can read");
console.log("collector: all checks passed");
