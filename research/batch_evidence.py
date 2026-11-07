"""Summarize existing evidence without modifying original recordings or moving hardware."""
import csv
import json
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]


def main():
    rows = list(csv.DictReader((ROOT / 'runs/horizontal-wide-mapping.csv').open()))
    summary = {'scope': 'Historical evidence only; no current hardware state inferred.', 'horizontal': {}, 'local_pan': {}, 'speed': {}}
    for axis in ('pan', 'tilt', 'roll'):
        selected = [r for r in rows if r['axis'] == axis]
        valid = [r for r in selected if r['camera_valid'] == 'True']
        gaps, group = [], []
        for r in selected:
            if group and (r['run_id'] != group[-1]['run_id'] or r['camera_valid'] == 'True'):
                gaps.append(group)
                group = []
            if r['camera_valid'] != 'True':
                group.append(r)
        if group:
            gaps.append(group)
        summary['horizontal'][axis] = {
            'samples': len(selected), 'measured_pose_fraction': len(valid) / len(selected),
            'median_abs_camera_time_difference_ms': median(abs(float(r['camera_dt_ms'])) for r in valid),
            'longest_missing_pose_intervals': [
                {'seconds_between_samples': float(g[-1]['epoch']) - float(g[0]['epoch']),
                 'samples': len(g), 'run_id': g[0]['run_id'],
                 'start_encoder': {a: float(g[0]['encoder_' + a]) for a in ('pan','tilt','roll')},
                 'end_encoder': {a: float(g[-1]['encoder_' + a]) for a in ('pan','tilt','roll')}}
                for g in sorted(gaps, key=lambda g: float(g[-1]['epoch'])-float(g[0]['epoch']), reverse=True)[:3]
            ]}
    for config, filename in [('vertical','corrected-pan-validation.json'), ('horizontal','horizontal-pan-validation.json')]:
        data = json.loads((ROOT / 'runs' / filename).read_text())
        errors = [abs(r['anchored_error']) for r in data]
        summary['local_pan'][config] = {'moves': len(errors), 'mean_abs_relative_camera_error_deg': sum(errors)/len(errors), 'max_abs_relative_camera_error_deg': max(errors), 'encoder_scope': [164,179]}
    speeds = json.loads((ROOT / 'runs/speed-map.json').read_text())
    for axis in ('pan','tilt','roll'):
        data = [r for r in speeds if r['axis'] == axis and not r['error'] and abs(r['raw']) <= 510]
        summary['speed'][axis] = {'completed_legs': len(data), 'magnitudes': sorted(set(abs(r['raw']) for r in data)), 'camera_fitted_legs': sum(r['camera_deg_s'] is not None for r in data), 'scope': 'Short pulse rates, not sustained maxima; original fixture mass not recorded.'}
    summary['excluded_speed_trials'] = [dict(axis=r['axis'], raw=r['raw'], error=r['error'], reason='Outside supported command bound or transport failure') for r in speeds if r['error'] or abs(r['raw']) > 510]
    destination = ROOT / 'runs/batch-evidence-index.json'
    destination.write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
