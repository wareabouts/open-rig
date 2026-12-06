"""Verified view-change experiment; no device commands or applied correction."""
import sys,json,math,os
from pathlib import Path
import numpy as np,cv2
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from research.analyze_positioning import mean_rotation,timestamp
os.environ.setdefault('MPLCONFIGDIR','/tmp/open-gimbal-mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
rows=[json.loads(l) for l in open(sys.argv[1])]
views=json.load(open('runs/pan-view-comparison.json'))
gyros={r['id']:r for r in json.load(open('runs/pan-gyro-comparison.json'))}
cutoff='2026-10-27T03:02:56'
selected=[r for r in views if r['time']>'2026-10-27T02:26:30' and 2<abs(r['encoder'])<4]
after=[r for r in selected if r['time']>cutoff]
frames=[r for r in rows if r['event']=='vision_track' and r.get('valid')]
def pose_at(t):return mean_rotation([r for r in frames if t-1<=r['capture_epoch_ms']/1000<=t])
start=next(r for r in rows if r['event']=='position_start' and r['id']==after[0]['id'])
base=pose_at(timestamp(start));data=[]
for v in after:
 end=next(r for r in rows if r['event']=='position_result' and r['id']==v['id'])
 mat=pose_at(timestamp(end));vec=cv2.Rodrigues(mat@base.T)[0].ravel()*180/np.pi
 data.append(dict(id=v['id'],encoder=end['final_angle'],vector=vec.tolist()))
vectors=np.array([d['vector'] for d in data]);_,_,vt=np.linalg.svd(vectors,full_matrices=False);axis=vt[0]
if np.dot(axis,vectors[0])<0:axis=-axis
projection=vectors@axis;perpendicular=vectors-np.outer(projection,axis)
for d,a in zip(data,projection):d['optical_relative_deg']=float(a)
report=dict(setup=json.load(open('runs/pan-second-view-setup.json')),axis_camera=axis.tolist(),off_axis_rms_deg=float(np.sqrt(np.mean(np.sum(perpendicular**2,axis=1)))),poses=data,moves=[dict(id=r['id'],view='second' if r['time']>cutoff else 'first',start=r['start'],end=r['end'],encoder=r['encoder'],camera=r['camera'],camera_ratio=r['ratio'],gyro_ratio=gyros[r['id']]['gyro_per_encoder']) for r in selected],control_use='Experimental evidence only; no correction applied.')
Path('runs/pan-verified-view-change.json').write_text(json.dumps(report,indent=2))
fig,axs=plt.subplots(1,2,figsize=(12,5),constrained_layout=True)
for view,color in [('first','#909ca8'),('second','#2166a8')]:
 for sign,marker in [(1,'o'),(-1,'s')]:
  rr=sorted([r for r in report['moves'] if r['view']==view and sign*r['encoder']>0],key=lambda r:(r['start']+r['end'])/2)
  x=[(r['start']+r['end'])/2 for r in rr]
  axs[0].plot(x,[r['camera_ratio'] for r in rr],marker+'-',color=color,alpha=.85,label=view+' view, '+('increasing' if sign>0 else 'decreasing'))
  if view=='second':axs[0].scatter(x,[r['gyro_ratio'] for r in rr],marker='x',color='#d06b26',s=45)
axs[0].axhline(1,color='gray',ls=':');axs[0].set_xlabel('Mean reported pan encoder angle');axs[0].set_ylabel('Measured rotation / encoder displacement');axs[0].legend(fontsize=8)
for sign,color,label in [(1,'#2166a8','Increasing'),(-1,'#d06b26','Decreasing')]:
 ids={r['id'] for r in after if r['encoder']*sign>0};rr=sorted([d for d in data if d['id'] in ids],key=lambda d:d['encoder'])
 axs[1].plot([d['encoder'] for d in rr],[d['optical_relative_deg'] for d in rr],'-o',color=color,label=label)
xx=np.linspace(min(d['encoder'] for d in data),max(d['encoder'] for d in data),100)
axs[1].plot(xx,xx-start['start_angle'],':',color='gray',label='1:1 encoder conversion')
axs[1].set_xlabel('Reported pan encoder angle');axs[1].set_ylabel('Camera rotation relative to starting pose, degrees');axs[1].legend(fontsize=8)
for ax in axs:ax.grid(alpha=.2)
fig.suptitle('Verified second viewpoint: pan mismatch persists and varies with angle\nBlue/gray: optical measurements. Orange crosses: separate gyro telemetry with fitted drift.',fontsize=12)
fig.savefig('output/pan-verified-view-change.png',dpi=160)
print('New-view moves:',len(after),'off-axis RMS:',report['off_axis_rms_deg'])
for r in report['moves']:
 if r['view']=='second':print(round(r['start'],2),round(r['end'],2),'camera ratio',round(r['camera_ratio'],3),'gyro ratio',round(r['gyro_ratio'],3))
