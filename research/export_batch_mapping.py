"""Export fresh telemetry with nearest measured camera pose, preserving view boundaries."""
import bisect
import csv
import json
from datetime import datetime
from pathlib import Path

fields = ['record','view','run_status','axis','command','epoch','camera_valid','camera_dt_ms','faces','fit']
fields += [kind+'_'+axis for kind in ('encoder','attitude') for axis in ('pan','tilt','roll')]
fields += ['R'+str(i)+str(j) for i in range(3) for j in range(3)]
count = 0
viewpoints = json.loads(Path('runs/batch-viewpoints.json').read_text())
with Path('runs/vertical-batch-mapping.csv').open('w') as stream:
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    for path in sorted(Path('runs').glob('batch-survey-*.json')):
        record = json.loads(path.read_text())
        frames = {f['sequence']:f for s in record['samples'] for f in s['frames'] if f.get('capture_epoch_ms',0)/1000>=record['started_epoch']}
        frames = sorted(frames.values(),key=lambda f:f['capture_epoch_ms'])
        times = [f['capture_epoch_ms']/1000 for f in frames]
        seen = set()
        for sample in record['samples']:
            telemetry = sample.get('telemetry')
            if not telemetry:continue
            epoch = datetime.fromisoformat(telemetry['received_at']).timestamp()
            if epoch in seen or epoch < record['started_epoch']:continue
            seen.add(epoch)
            index = bisect.bisect_left(times,epoch)
            choices = frames[max(0,index-1):index+1]
            frame = min(choices,key=lambda f:abs(f['capture_epoch_ms']/1000-epoch)) if choices else {}
            dt = frame.get('capture_epoch_ms',0)/1000-epoch
            valid = bool(frame.get('valid') and frame.get('rotation') and abs(dt)<.1)
            view = max((v for v in viewpoints if v['start_epoch'] <= record['started_epoch']),key=lambda v:v['start_epoch'])['id']
            row = dict(record=path.name,view=view,
                       run_status='aborted' if record.get('error') else 'complete',axis=record['axis'],command=record['speed'],
                       epoch=epoch,camera_valid=valid,camera_dt_ms=dt*1000 if frame else None,
                       faces=json.dumps(frame.get('visible_ids',[])),fit=frame.get('reprojection_px'))
            for axis in ('pan','tilt','roll'):
                row['encoder_'+axis]=telemetry['encoder_deg'][axis]
                row['attitude_'+axis]=telemetry['gyro_deg'][axis]
            if valid:
                for i in range(3):
                    for j in range(3):row['R'+str(i)+str(j)] = frame['rotation'][i][j]
            writer.writerow(row)
            count += 1
print('Exported',count,'unique per-run telemetry samples; view boundaries and invalid poses retained.')
