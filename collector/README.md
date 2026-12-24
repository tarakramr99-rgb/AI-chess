# The collector

A small Cloudflare Worker with a D1 database. It receives games from players who said yes to sharing. It is online since 2026-12-24, and its address is in `collector.json`. A copy of the game with an empty address there doesn't offer automatic sharing.

Why Cloudflare: the free plan allows 100,000 requests a day and 500 MB per database, and free projects are not paused when nobody plays for a week, as Supabase's are. ([Worker limits](https://developers.cloudflare.com/workers/platform/limits/), [D1 limits](https://developers.cloudflare.com/d1/platform/limits/), [Supabase pricing](https://supabase.com/pricing), checked 2026-12-24)

## Safeguards
- Anyone can add a game or delete their own with a secret code. Only the owner can read.
- Checked format, 1.5 MB per game, 30 games a day per player, 100 per address, 1,000 a day in total, 10 uploads a minute per address, and it stops at 450 MB.
- No names and no IP addresses are stored. To count uploads per address, it keeps a hash that changes every day and is deleted the next night. Games are deleted after one year.
- What arrives is untrusted. It goes to `inbox/` for a person to read, and never straight into prompts, lessons or Elo.

## Deploy (owner, about 10 minutes)
You need a free Cloudflare account and Node.js. Run these in this folder; `npx` downloads Cloudflare's tool.

1. `npx wrangler login`
2. `npx wrangler d1 create ai-chess`, then paste the `database_id` it shows into `wrangler.toml`
3. `npx wrangler d1 execute ai-chess --remote --file schema.sql`
4. `npx wrangler deploy`, and note the address it shows
5. Make a long random password: `openssl rand -hex 32`. Keep it in your password manager.
6. `npx wrangler secret put OWNER_TOKEN`, then paste that password
7. Put the address from step 4 into `url` in `../collector.json` and commit it

Read new games: `AICHESS_OWNER_TOKEN=$(cat ~/.config/ai-chess/owner-token) python3 share.py pull` (the file is where step 5 can keep the password on the owner's own computer).

Games on people's own projects arrive too, if they opted in. They stay in `inbox/`: `share.py import` never puts them into the public `community/` folder.

Test without deploying: `node --no-warnings collector/test.mjs`
