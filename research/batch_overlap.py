"""Continue bounded overlap legs, stopping the batch on any fault or plateau."""
import argparse
import json
import subprocess
import sys

p = argparse.ArgumentParser()
p.add_argument('axis', choices=['pan','tilt','roll'])
p.add_argument('direction', type=int, choices=[-1,1])
p.add_argument('--cycles', type=int, default=3)
a = p.parse_args()
if not 1 <= a.cycles <= 8:raise SystemExit('Use one to eight bounded overlap cycles.')
for _ in range(a.cycles):
    for speed, duration in [(-a.direction*50,5),(a.direction*50,20)]:
        result = subprocess.run([sys.executable, 'research/batch_live.py', 'survey', '--axis', a.axis,
                                 '--speed',str(speed),'--duration',str(duration)],capture_output=True,text=True)
        print(result.stdout, end='', flush=True)
        if result.returncode:
            print(result.stderr, end='', file=sys.stderr)
            raise SystemExit(result.returncode)
        outcome = json.loads(result.stdout)
        if outcome.get('result',{}).get('reason') == 'Motion plateau detected':
            print('Plateau reached; sequence stopped.', flush=True)
            raise SystemExit(0)
