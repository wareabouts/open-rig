"""Exploratory broad-range camera/joint comparison; no control correction fitted."""
import os
os.environ.setdefault('MPLCONFIGDIR','/tmp/gimbal-mpl')
import csv,json,numpy as np,cv2,matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
rows=list(csv.DictReader(open('runs/horizontal-wide-mapping.csv')))
fig,axes=plt.subplots(1,3,figsize=(13,4));stats={}
for ax,command,channel in zip(axes,('pan','tilt','roll'),('encoder_pan','attitude_tilt','encoder_tilt')):
 allrows=[r for r in rows if r['axis']==command];rs=[r for r in allrows if r['camera_valid']=='True']
 matrices=[np.array([[float(r['R'+str(i)+str(j)]) for j in range(3)] for i in range(3)]) for r in rs]
 ref=matrices[0];vectors=np.array([cv2.Rodrigues(m@ref.T)[0].ravel() for m in matrices]);_,_,v=np.linalg.svd(vectors,full_matrices=False);axis=v[0]
 camera=np.unwrap(vectors@axis)*180/np.pi
 encoder=np.unwrap(np.radians([float(r[channel]) for r in rs]))*180/np.pi;encoder-=encoder[0]
 if np.corrcoef(encoder,camera)[0,1]<0:camera=-camera
 ax.scatter(encoder,camera,s=3,c=np.array([int(r['command']) for r in rs]),cmap='coolwarm',vmin=-50,vmax=50,alpha=.35)
 lim=[min(encoder.min(),camera.min()),max(encoder.max(),camera.max())];ax.plot(lim,lim,'k--',linewidth=1,label='1:1 guide')
 ax.set(title=command.title(),xlabel=('Attitude tilt' if command=='tilt' else 'Joint encoder')+' change (°)',ylabel='Measured camera rotation (°)');ax.grid(alpha=.2)
 stats[command]=dict(samples=len(allrows),camera_valid=len(rs),coverage=len(rs)/len(allrows),axis_camera=axis.tolist(),note='Exploratory fixed-axis projection, receive/capture pairing within100ms; not an absolute calibration.')
fig.suptitle('Horizontal-start sweeps · measured camera poses only · red +50 / blue −50',fontsize=12)
fig.tight_layout();fig.savefig('output/horizontal-wide-mapping.png',dpi=160)
open('runs/horizontal-wide-coverage.json','w').write(json.dumps(stats,indent=2));print(json.dumps(stats))
