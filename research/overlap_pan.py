import subprocess,sys,json
from pathlib import Path
for _ in range(4):
 for speed,duration in [(-50,5),(50,20)]:
  p=subprocess.run([sys.executable,'research/wide_sweep.py','pan',str(speed),str(duration)])
  if p.returncode:raise SystemExit(p.returncode)
  last=json.loads(Path('runs/horizontal-wide-sweeps.jsonl').read_text().splitlines()[-1])
  if speed==50 and last['result']['reason']=='Motion plateau detected':raise SystemExit(0)
