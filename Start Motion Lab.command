#!/bin/zsh
cd "${0:A:h}"
if ! /usr/bin/curl -sf -H 'Origin: http://127.0.0.1:8765' http://127.0.0.1:8766/status >/dev/null; then
  mkdir -p runs
  nohup .venv/bin/python motion_launcher.py >>runs/launcher-console.log 2>&1 </dev/null &
fi
sleep 2
open http://127.0.0.1:8765/
