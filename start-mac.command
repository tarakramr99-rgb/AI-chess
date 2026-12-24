#!/bin/bash
# Double-click to play on a Mac.
cd "$(dirname "$0")" || exit 1
if ! /usr/bin/python3 --version >/dev/null 2>&1; then
  echo "Python is missing. Accept the installation window, wait until it finishes, then open this file again."
  xcode-select --install
  exit 1
fi
# Programs opened from Finder do not see everything the Terminal sees, so look for Claude Code in its usual places.
export PATH="$PATH:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin"
for d in "$HOME"/.nvm/versions/node/*/bin; do [ -d "$d" ] && PATH="$PATH:$d"; done
exec /usr/bin/python3 play.py "$@"
