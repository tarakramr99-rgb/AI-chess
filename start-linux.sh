#!/bin/bash
# Run this to play on Linux.
cd "$(dirname "$0")" || exit 1
export PATH="$PATH:$HOME/.local/bin"
command -v python3 >/dev/null || { echo "Python is missing. On Ubuntu or Debian: sudo apt install python3 bubblewrap"; exit 1; }
exec python3 play.py "$@"
