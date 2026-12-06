"""Match UI key edges to genuine head angle samples on one USB-witnessed boot.
Times are encoder-sample bounds for detectable movement, not optical or exact zero-velocity times.
"""
import argparse
import json
import statistics
from pathlib import Path


def score(rows, down, up, side):
    records = [r['board'] for r in rows if r.get('kind')=='report' and down-3500 <= r.get('at',0) <= up+4500]
    if not records or len({b['boot_id'] for b in records})!=1:
        return {'reason':'Missing single-boot USB witness'}
    offset=statistics.median(b['cloud_time']-b['uptime_ms'] for b in records)
    start,end=down-offset,up-offset
    samples=sorted(dict((tick,raw/10) for b in records for tick,raw in b.get('head_samples',[])).items())
    before=[v for t,v in samples if start-1000<=t<start]
    after=[(t,v) for t,v in samples if start<=t<=end+2000]
    if len(before)<2 or len(after)<4 or after[-1][0]<end+1200:
        return {'reason':'Missing baseline or post-release encoder coverage'}
    wrap=lambda n:(n+180)%360-180
    anchor=before[-1]
    baseline=statistics.median(wrap(x-anchor) for x in before)
    travel=[(t,wrap(x-anchor)-baseline) for t,x in after]
    sign=1 if side=='left' else -1
    hit=next((i for i,(_,v) in enumerate(travel) if sign*v>=.39),None)
    window=[b for b in records if start-450<=b['uptime_ms']<=end+2000]
    base=all(b.get('battery_valid') is False and b.get('armed') is False and b.get('moving') is False and b.get('left_pulses')==b.get('right_pulses')==0 for b in window)
    owners={b.get('owner_tag') for b in window}
    same_owner=bool(window and len(owners)==1 and all(owners))
    prev=next((b for b in reversed(records) if b['uptime_ms']<=start),None)
    final=next((b for b in records if b['uptime_ms']>=end+1200),None)
    diff=lambda key,i: final[key][i]-prev[key][i] if final and prev and key in prev and key in final else None
    result={'side':side,'key_at':down,'hold_ms':up-down,'wheels_idle':base,'same_owner':same_owner,
            'encoder_delta_deg':round(statistics.median(v for t,v in travel[-3:]),2),'starts':diff('head_ok',0),'updates':diff('head_ok',1),
            'smooth_ends':diff('head_ok',2),'hard_stops':diff('head_ok',3),'watchdogs':diff('head_stop',0),
            'release_dispatched_ms':round(final['head_ok'][7]-end) if final and final.get('head_ok',[0]*8)[4] in (3,4) and diff('head_ok',2)==1 else None}
    if hit is None:
        return {**result,'passed':False,'reason':'No movement of 0.4 degrees in requested direction'}
    t=travel[hit][0]
    result['onset_ms']=[max(0,round(travel[hit-1][0]-start)) if hit else 0,round(t-start)]
    post=[(t,v) for t,v in travel if t>=end]
    stable=next((i for i,(t,v) in enumerate(post) if post[-1][0]-t>=500 and len(post[i:])>=3 and max(x for _,x in post[i:])-min(x for _,x in post[i:])<=.301 and max(b[0]-a[0] for a,b in zip(post[i:],post[i+1:]))<=450),None)
    result['settled_by_ms']=None if stable is None else round(post[stable][0]-end)
    result['passed']=bool(base and same_owner and result['watchdogs']==0 and result['starts']==result['smooth_ends']==1 and result['updates'] and stable is not None and t<end and sign*result['encoder_delta_deg']>=.4)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('usb',type=Path);p.add_argument('edge_history',type=Path)
    args=p.parse_args()
    rows=[json.loads(l) for l in args.usb.read_text().splitlines() if l.startswith('{') and l.endswith('}')]
    events=[json.loads(l) for l in args.edge_history.read_text().splitlines() if l.startswith('{') and l.endswith('}')]
    down=None
    for r in events:
        if r.get('event')=='head_input_edge' and r.get('direction') in ('left','right'):
            r={'event':'bench_'+r['edge'],'reason':r['direction'],'at':r['edgeAt']}
        if r.get('kind')=='browser_edge':
            r={'event':'bench_'+r['edge'],'reason':r['side'],'at':r['at_ms']}
        if r.get('event')=='bench_cancel':down=None
        if r.get('event')=='bench_down': down=r
        if down and r.get('event')=='bench_up' and r.get('reason')==down['reason']:
            print(json.dumps(score(rows,down['at'],r['at'],r['reason'])));down=None


if __name__=='__main__':main()
