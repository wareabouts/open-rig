"""Summarize bounded sweeps without confusing encoder wrap with travel."""
import json, sys, statistics
from pathlib import Path
rows=[json.loads(l) for l in Path(sys.argv[1]).read_text().splitlines()]
results=[]
for r in rows:
    if r['event']!='range_survey_result':continue
    samples=[s for s in rows if s['event']=='range_survey_sample' and s['id']==r['id']]
    rates=[]
    for a,b in zip(samples,samples[1:]):
        dt=b['elapsed']-a['elapsed']
        if dt>0 and b['elapsed']>1:rates.append((b['travel']['pan']-a['travel']['pan'])/dt)
    result={**r,'sample_count':len(samples),'median_pan_rate':statistics.median(rates) if rates else None}
    if samples:result['gyro_start_end']=[samples[0].get('gyro'),samples[-1].get('gyro')]
    results.append(result)
print(json.dumps(results,indent=2))
