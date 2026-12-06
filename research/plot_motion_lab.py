import json,csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
from analyze_motion_lab import summarize
plt.rcParams.update({'font.size':10})
fig,axes=plt.subplots(1,3,figsize=(15,4.4))
colors=['#337a48','#bc663c','#547ab6']
rows=list(csv.DictReader(open('runs/cadence-analysis.csv')))
for i,label in enumerate(['90 ms acknowledged','60 ms acknowledged','60 ms no acknowledgment'],1):
 d=[r for r in rows if int(r['trial'])==i];axes[0].plot([float(r['seconds']) for r in d],[float(r['camera_y_degrees']) for r in d],label=label,color=colors[i-1])
axes[0].axvline(4,color='gray',ls='--');axes[0].set_title('Cadence did not remove plateau');axes[0].set_ylabel('Relative camera Y rotation (degrees)')
t=summarize('runs/20261026T205748.341642Z-status.jsonl')
for i,label in [(0,'Pan Follow +50'),(1,'All Lock +50')]:
 if len(t)>i:
  d=t[i]['encoder'];axes[1].plot([r[0] for r in d],[r[1] for r in d],label=label,color=colors[i]);
axes[1].set_title('Same command, different work mode');axes[1].set_ylabel('Unwrapped encoder pan change (degrees)')
for i,label in [(0,'Pan Follow +50'),(1,'All Lock +50')]:
 if len(t)>i:
  d=t[i]['camera'];axes[2].plot([r[0] for r in d],[r[1] for r in d],label=label,color=colors[i]);
axes[2].axvline(6,color='gray',ls='--');axes[2].set_title('Camera independently confirms change');axes[2].set_ylabel('Relative camera Y rotation (degrees)')
for ax in axes:ax.set_xlabel('Seconds after motion start');ax.grid(alpha=.2);ax.legend(fontsize=8)
fig.suptitle('Hohem X3 SE: slowdown investigation · raw pan +50',fontweight='bold')
fig.tight_layout();fig.savefig('output/motion-investigation.png',dpi=170)
