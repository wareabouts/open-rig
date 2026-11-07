"""Summarize the fixed stationary live tracking window, without changing camera state."""
import json
from pathlib import Path
import numpy as np
import time
start=(time.time()-31)*1000
rows=[]
for line in open('runs/20261029T021529.188389Z-status.jsonl'):
 if '"vision_track"' not in line:continue
 r=json.loads(line)
 if start<=r.get('capture_epoch_ms',0)<start+30000:
  if rows and r.get('sequence',0)<=rows[-1].get('sequence',0):rows=[]
  if r.get('sequence'):rows.append(r)
if len(rows)<2:raise SystemExit('Not enough frames yet')
valid=[r for r in rows if r.get('valid')]
span=(rows[-1]['capture_epoch_ms']-rows[0]['capture_epoch_ms'])/1000
processing=np.array([r['processed_epoch_ms']-r['received_epoch_ms'] for r in rows])
latency=np.array([r['processed_epoch_ms']-r['capture_epoch_ms'] for r in rows])
sequences=[r['sequence'] for r in rows]
result=dict(window_seconds=span,frames=len(rows),valid_frames=len(valid),pose_fps=(len(rows)-1)/span,capture_sequence_fps=(sequences[-1]-sequences[0])/span,skipped_capture_sequences=sequences[-1]-sequences[0]+1-len(rows),processing_mean_ms=float(processing.mean()),processing_p95_ms=float(np.percentile(processing,95)),capture_to_result_mean_ms=float(latency.mean()),capture_to_result_p95_ms=float(np.percentile(latency,95)))
if valid:
 result.update(rotation_std_deg=np.std([r['relative_rotation_deg'] for r in valid],axis=0).tolist(),translation_std_mm=np.std([r['translation_mm'] for r in valid],axis=0).tolist(),reprojection_mean_px=float(np.mean([r['reprojection_px'] for r in valid])),visible_face_counts=sorted(set(len(r['visible_ids']) for r in valid)))
print(json.dumps(result,indent=2))
if span>=29:Path('diagnostics/native-fast-preview-benchmark.json').write_text(json.dumps(result,indent=2))
