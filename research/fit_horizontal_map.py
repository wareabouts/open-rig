"""Fit a monotone local encoder-to-camera-angle map from completed training moves."""
import json
from pathlib import Path
import numpy as np
rows=json.loads(Path('runs/horizontal-pan-comparison.json').read_text())
x=np.array([164.,167.,170.,173.,176.,179.])
def weights(v):
 if not x[0]<=v<=x[-1]:raise ValueError('Training point outside map')
 i=min(len(x)-2,max(0,np.searchsorted(x,v)-1));w=np.zeros(len(x));t=(v-x[i])/(x[i+1]-x[i]);w[i]=1-t;w[i+1]=t;return w
A=np.array([weights(r['end_encoder'])-weights(r['start_encoder']) for r in rows]);y=np.array([np.sign(r['encoder_delta'])*r['camera_delta'] for r in rows]);keep=[0,1,3,4,5];values=np.zeros(6);values[keep]=np.linalg.lstsq(A[:,keep],y,rcond=None)[0]
assert np.all(np.diff(values)>0)
model=dict(version=1,name='Horizontal setup · local pan map',encoder_nodes=x.tolist(),physical_nodes=values.tolist(),zero_encoder=170,configuration=dict(work_mode=0,tilt_encoder=.5,roll_encoder=2.6,tolerance_deg=1.5,orientation_packed_raw=0),training_source='runs/horizontal-pan-training.json',training_moves=len(rows),training_rms_deg=float(np.sqrt(np.mean((A@values-y)**2))),scope='Empirical pan correction for the measured horizontal configuration only; no extrapolation. Physical zero is encoder +170 degrees.')
Path('runs/vision/pan-map-horizontal.json').write_text(json.dumps(model,indent=2));print(json.dumps(model,indent=2))
