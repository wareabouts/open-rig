"""Replay positioning evidence and compare camera endpoint averages."""
import json,sys,os,math
from datetime import datetime
from pathlib import Path
import numpy as np
os.environ.setdefault('MPLCONFIGDIR','/tmp/open-gimbal-mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
rows=[json.loads(l) for l in Path(sys.argv[1]).read_text().splitlines()]
def epoch(x):return datetime.fromisoformat(x['time']).timestamp()
def average(frames):
 if len(frames)<3:return None
 u,_,v=np.linalg.svd(np.mean([x['rotation'] for x in frames],axis=0));q=u@v
 return q
results=[r for r in rows if r['event']=='position_result' and 'final_error' in r]
fig,axs=plt.subplots(len(results),1,figsize=(10,3*len(results)),constrained_layout=True,squeeze=False)
out=[]
for ax,result in zip(axs[:,0],results):
 samples=[r for r in rows if r['event']=='position_sample' and r['id']==result['id']]
 start=next(r for r in rows if r['event']=='position_start' and r['id']==result['id'])
 before=[r for r in rows if r['event']=='vision_track' and r.get('valid') and epoch(start)-1<=epoch(r)<=epoch(start)]
 after=[r for r in rows if r['event']=='vision_track' and r.get('valid') and epoch(result)-1<=epoch(r)<=epoch(result)]
 a,b=average(before),average(after)
 optical=math.degrees(math.acos(np.clip((np.trace(a.T@b)-1)/2,-1,1))) if a is not None and b is not None else None
 keyerrors=[]
 for key in result.get('timeline_points') or []:
  sample=min(samples,key=lambda s:abs(s['elapsed']-key['time']))
  keyerrors.append(dict(time=key['time'],sample_time=sample['elapsed'],error=sample['angle']-key['angle']))
 base=samples[0]['angle']
 ax.plot([s['elapsed'] for s in samples],[s['reference']-base for s in samples],label='Planned',color='#568cc2')
 ax.plot([s['elapsed'] for s in samples],[s['angle']-base for s in samples],label='Encoder',color='#31733c')
 brake=[s for s in samples if s['braking']]
 ax.scatter([s['elapsed'] for s in brake],[s['angle']-base for s in brake],label='Braking intervention',color='#c66f3e',s=15)
 name=('Timeline '+('smooth' if result['timeline_points'][1]['curve'][1]==0 else 'linear')) if result.get('timeline_points') else f"Target move {result['requested_delta']:+.1f}°"
 ax.set_title(f"{name} · final encoder error {result['final_error']:+.3f}°")
 ax.set_xlabel('Motion time, seconds');ax.set_ylabel('Encoder change, degrees');ax.grid(alpha=.2);ax.legend(loc='best',fontsize=8)
 out.append(dict(id=result['id'],test=name,final_error=result['final_error'],settle_spread=result['settle_spread'],encoder_displacement=result['encoder_displacement'],camera_endpoint_rotation=optical,camera_frames=[len(before),len(after)],braking_samples=len(brake),key_errors=keyerrors))
Path('runs/braking-analysis.json').write_text(json.dumps(out,indent=2))
fig.savefig('output/braking-validation.png',dpi=140)
print(json.dumps(out,indent=2))
