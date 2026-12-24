CREATE TABLE IF NOT EXISTS games (
  n INTEGER PRIMARY KEY AUTOINCREMENT,
  id TEXT NOT NULL UNIQUE,
  install TEXT NOT NULL,      -- hash of a random number, not a name
  day TEXT NOT NULL,
  delete_hash TEXT NOT NULL,
  game TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS games_day ON games (day, install);
