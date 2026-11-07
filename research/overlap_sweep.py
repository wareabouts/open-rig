"""Sequential bounded overlapping legs; abort the sequence on any failed survey."""
import subprocess,json,sys
axis,direction,count=sys.argv[1],int(sys.argv[2]),int(sys.argv[3])
for cycle in range(count):
 legs=[(direction*50,20)] if cycle==0 else [(-direction*50,5),(direction*50,20)]
 for speed,duration in legs:
  r=subprocess.run([sys.executable,'research/wide_sweep.py',axis,str(speed),str(duration)])
  if r.returncode:sys.exit(r.returncode)
  last=json.loads(open('runs/horizontal-wide-sweeps.jsonl').readlines()[-1])
  if speed==direction*50 and last['result'].get('reason')=='Motion plateau detected':sys.exit(0)
