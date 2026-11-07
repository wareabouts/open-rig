"""Replay journal write pairs; nonzero exit means an unacknowledged write exists."""
import json,sys
from datetime import datetime
rows=[json.loads(l) for l in open(sys.argv[1])]
pending=None;stalls=[];latencies=[]
for r in rows:
    if r['event']=='write_attempt':
        if pending:stalls.append(pending)
        pending=r
    elif r['event']=='write_completed' and pending:
        latencies.append((datetime.fromisoformat(r['time'])-datetime.fromisoformat(pending['time'])).total_seconds())
        pending=None
for s in stalls:
    print('UNACKNOWLEDGED',s['time'],'opcode',s['hex'][10:12])
print(f'{len(stalls)} unacknowledged; {len(latencies)} completed; max latency {max(latencies,default=0):.3f}s')
sys.exit(bool(stalls))
