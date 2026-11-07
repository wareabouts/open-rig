"""Summarize measured camera evidence for the batch driver, excluding cached history."""
import json
from pathlib import Path
import cv2
import numpy as np

def mean_rotation(frames):
    u, _, v = np.linalg.svd(np.mean([f['rotation'] for f in frames], axis=0))
    return u @ np.diag([1, 1, np.linalg.det(u @ v)]) @ v

out = []
for path in sorted(Path('runs').glob('batch-*.json')):
    if not path.name.startswith(('batch-observe-', 'batch-survey-')):continue
    r = json.loads(path.read_text())
    frames = {f['sequence']: f for s in r['samples'] for f in s['frames'] if f.get('capture_epoch_ms', 0)/1000 >= r['started_epoch']}
    frames = sorted(frames.values(), key=lambda f:f['capture_epoch_ms'])
    valid = [f for f in frames if f.get('valid') and f.get('rotation')]
    row = {'file':str(path), 'operation':r['operation'], 'axis':r['axis'], 'command':r['speed'],
           'error':r.get('error'), 'result':r.get('result'), 'frames':len(frames), 'valid_frames':len(valid)}
    if valid:
        latest = valid[-1]['capture_epoch_ms']
        settled = [f for f in valid if f['capture_epoch_ms'] >= latest-500]
        mean = mean_rotation(settled)
        row['last_valid_half_second_rotation'] = mean.tolist()
        row['last_valid_window_is_settled_candidate'] = not bool(r.get('error'))
        row['last_valid_window_p95_scatter_deg'] = float(np.percentile([np.linalg.norm(cv2.Rodrigues(np.array(f['rotation'])@mean.T)[0])*180/np.pi for f in settled],95))
        row['capture_to_processing_median_ms'] = float(np.median([f['processed_epoch_ms']-f['capture_epoch_ms'] for f in valid]))
    out.append(row)
Path('runs/batch-results-summary.json').write_text(json.dumps(out,indent=2)+'\n')
for r in out:print(json.dumps({k:v for k,v in r.items() if k not in ('last_valid_half_second_rotation','result')}))
