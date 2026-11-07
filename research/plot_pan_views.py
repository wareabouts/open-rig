"""Compare optical and inertial cross-checks without changing controller scaling."""
import json,os
from pathlib import Path
import numpy as np
os.environ.setdefault('MPLCONFIGDIR','/tmp/open-gimbal-mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
v=json.load(open('runs/pan-view-comparison.json'));g={x['id']:x for x in json.load(open('runs/pan-gyro-comparison.json'))}
ladder=v[3:11]
fig,ax=plt.subplots(1,2,figsize=(12,4.8),constrained_layout=True)
for direction,color,label in [(1,'#2868a9','Increasing encoder'),(-1,'#d47c32','Decreasing encoder')]:
 rr=sorted([x for x in ladder if x['encoder']*direction>0],key=lambda x:(x['start']+x['end'])/2)
 x=[(r['start']+r['end'])/2 for r in rr]
 ax[0].plot(x,[r['ratio'] for r in rr],'-o',color=color,label=label+' · camera')
 ax[0].plot(x,[g[r['id']]['gyro_per_encoder'] for r in rr],'--x',color=color,label=label+' · gyro/drift fit')
for a in ax:a.grid(alpha=.2)
ax[0].axhline(1,color='gray',ls=':');ax[0].set_xlabel('Mean pan encoder angle, degrees');ax[0].set_ylabel('Motion per reported encoder degree');ax[0].legend(fontsize=8)
hv=json.load(open('runs/pan-view-historical.json'));hg={x['id']:x for x in json.load(open('runs/pan-gyro-historical.json'))}
for vv,gg,color,label in [(ladder,g,'#2868a9','Current angle ladder'),(hv,hg,'#d47c32','Earlier session')]:
 ax[1].scatter([r['ratio'] for r in vv],[gg[r['id']]['gyro_per_encoder'] for r in vv],color=color,label=label)
ax[1].plot([.6,1.5],[.6,1.5],':',color='gray');ax[1].set_xlabel('Camera rotation / encoder displacement');ax[1].set_ylabel('Gyro rotation / encoder displacement, drift fit');ax[1].legend(fontsize=8)
fig.suptitle('Pan disagreement repeats by angle; camera and gyro telemetry broadly agree\nGyro drift is fitted, not eliminated by calibration. Neither is an absolute angular reference.',fontsize=12)
fig.savefig('output/pan-view-comparison.png',dpi=160)
summary=[]
for midpoint in [-167.5,-164.5,-161.5,-158.5]:
 rr=[r for r in ladder if abs((r['start']+r['end'])/2-midpoint)<.4]
 summary.append(dict(midpoint=midpoint,moves=[dict(start=r['start'],end=r['end'],encoder=r['encoder'],camera=r['camera'],camera_ratio=r['ratio'],gyro_ratio=g[r['id']]['gyro_per_encoder']) for r in rr]))
Path('runs/pan-angle-ladder-summary.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary,indent=2))
