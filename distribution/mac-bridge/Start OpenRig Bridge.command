#!/bin/zsh
cd "${0:A:h}" || exit 1
echo "Leave this window open while using OpenRig. Control-C stops the bridge."
echo "First setup on this Mac: open http://127.0.0.1:8766/ in Chrome."
if ! command -v python3 >/dev/null; then
  echo 'Install Python 3 for macOS from https://www.python.org/downloads/macos/ and try again.'
  exit 1
fi
exec python3 -I start_bridge.py
