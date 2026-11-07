"""Compare per-leg pan scale, without joining different camera viewpoints or fitting a controller."""
import csv
import json
from collections import defaultdict
from pathlib import Path
import cv2
import numpy as np

out=[]
for configuration,filename in [('horizontal','horizontal-wide-mapping.csv'),('vertical','vertical-batch-mapping.csv')]:
    grouped=defaultdict(list)
    for row in csv.DictReader((Path('runs')/filename).open()):
        if row['axis']=='pan' and row['camera_valid']=='True':
            grouped[row.get('record',row.get('run_id'))].append(row)
    for key,rows in grouped.items():
        if len(rows)<20:continue
        matrices=[np.array([[float(r['R'+str(i)+str(j)]) for j in range(3)] for i in range(3)]) for r in rows]
        vectors=np.array([cv2.Rodrigues(m@matrices[0].T)[0].ravel()*180/np.pi for m in matrices])
        _,_,v=np.linalg.svd(vectors,full_matrices=False)
        physical=vectors@v[0]
        encoder=np.degrees(np.unwrap(np.radians([float(r['encoder_pan']) for r in rows])))
        if np.ptp(encoder)<5:continue
        if np.corrcoef(encoder,physical)[0,1]<0:physical=-physical
        fit=np.polyfit(encoder-encoder[0],physical,1)
        residual=physical-np.polyval(fit,encoder-encoder[0])
        out.append(dict(configuration=configuration,record=key,view=rows[0].get('view','historical'),
                        command=int(rows[0]['command']),encoder_start=float(encoder[0]),encoder_end=float(encoder[-1]),
                        measured_samples=len(rows),camera_degrees_per_encoder_degree=float(fit[0]),linear_residual_rms_deg=float(np.sqrt(np.mean(residual**2))),
                        scope='Per-leg diagnostic. Linear residual includes curvature, pose error and timestamp uncertainty; not a calibration.'))
Path('runs/batch-pan-scale-comparison.json').write_text(json.dumps(out,indent=2)+'\n')
for row in out:
    if row['configuration']=='vertical':print(json.dumps(row))
