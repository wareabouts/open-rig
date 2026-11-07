import os
os.environ['MPLCONFIGDIR']='tmp/matplotlib'
import csv,json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
r=list(csv.DictReader(open('runs/reversal-analysis.csv')))
s=json.load(open('runs/reversal-analysis.json'))
fig,axes=plt.subplots(2,2,figsize=(11,7),sharex=True)
for ax,trial in zip(axes.flat,s):
 rows=[x for x in r if int(x['trial'])==trial['trial']]
 t=np.array([float(x['seconds']) for x in rows]);y=np.array([float(x['camera_y_degrees']) for x in rows]);y-=np.median(y[t<0])
 ax.plot(t,y,'.-',lw=1,ms=3,color='#28688f')
 ax.axvspan(0,4,color='#b9d9a4',alpha=.35,label='Command held')
 ax.axvline(4,color='#b3583c',ls='--',label='Stop ~4.0 s')
 ax.axhline(0,color='gray',lw=.5)
 ax.set_title(f"Trial {trial['trial']}: pan {trial['value']:+d}")
 ax.set_ylabel('Relative camera Y rotation (degrees)');ax.set_xlabel('Seconds from first control update');ax.grid(alpha=.2)
axes[0,0].legend(fontsize=8)
fig.suptitle('In-app motion tests: slowdown during hold, small return after stopping',fontsize=14)
fig.text(.5,.01,'Saved frames reprocessed with subpixel corners. Camera-coordinate angles, not gimbal encoder readings. No smoothing.',ha='center',fontsize=9)
fig.tight_layout(rect=[0,.03,1,.95]);fig.savefig('output/reversal-tests.png',dpi=160)
