import json,os
os.environ.setdefault('MPLCONFIGDIR','/tmp/open-gimbal-mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
rows=json.load(open('runs/speed-map.json'))
fig,axs=plt.subplots(2,3,figsize=(12,7),constrained_layout=True)
for j,axis in enumerate(('pan','tilt','roll')):
 for direction,color,label in [(1,'#2868a9','Positive command'),(-1,'#e47732','Negative command')]:
  rr=sorted([r for r in rows if r['axis']==axis and r['raw']*direction>0 and not r['error'] and abs(r['raw'])<=510],key=lambda r:abs(r['raw']))
  x=[abs(r['raw']) for r in rr];sign=direction*(-1 if axis=='pan' else 1)
  axs[0,j].plot(x,[r['telemetry_deg_s']*sign for r in rr],'-o',color=color,label=label,ms=4)
  cam=[r for r in rr if r['camera_deg_s'] is not None]
  axs[0,j].scatter([abs(r['raw']) for r in cam],[r['camera_deg_s'] for r in cam],marker='x',color=color,s=35)
  axs[1,j].plot(x,[abs(r['post_stop_deg']) for r in rr],'-o',color=color,ms=4)
 axs[0,j].set_title(axis.title());axs[0,j].set_ylabel('Measured speed (degrees / second)')
 axs[1,j].set_ylabel('Absolute settled travel after Stop (degrees)')
 for i in (0,1):axs[i,j].set_xlabel('Raw command magnitude');axs[i,j].grid(alpha=.25);axs[i,j].set_xlim(0,530)
axs[0,0].legend(fontsize=8)
fig.suptitle('X3 SE speed characterization • current mount / Pan Follow\nLines: telemetry, crosses: camera. Short pulses include transient effects; not rated maximum speeds.',fontsize=12)
fig.savefig('output/speed-characterization.png',dpi=160)
fig.savefig('output/speed-characterization.pdf')
