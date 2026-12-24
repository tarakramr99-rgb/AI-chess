CREATE TABLE IF NOT EXISTS games (
  n INTEGER PRIMARY KEY AUTOINCREMENT,
  id TEXT NOT NULL UNIQUE,
  install TEXT NOT NULL,      -- hash of a random number, not a name
  day TEXT NOT NULL,
  delete_hash TEXT NOT NULL,
  game TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS senders (
  day TEXT NOT NULL,
  who TEXT NOT NULL,          -- a hash that changes every day and cannot be turned back into an address
  n INTEGER NOT NULL,
  PRIMARY KEY (day, who)
);
CREATE INDEX IF NOT EXISTS games_day ON games (day, install);
