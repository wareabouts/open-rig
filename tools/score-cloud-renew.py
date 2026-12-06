"""Check remote evidence from a single boot after an explicit USB-triggered credential renewal."""
import argparse, json
from pathlib import Path

def windows(rows,boot,gen,owner):
    previous=None;start=None;key=None
    for row in rows:
        if row.get('kind')=='stream_gap' and row.get('stream')=='report':
            previous=start=key=None
        if row.get('kind')!='report':continue
        b=row['board']
        valid=(b.get('boot_id')==boot and b.get('cloud_auth_gen')==gen and b.get('tls_tx_bytes')==2048
               and b.get('gimbal')=='connected' and b.get('gimbal_status_fresh') is True and b.get('wifi_connected') is True
               and all(b.get(k) is False for k in ('armed','moving','releasing','gimbal_moving','gimbal_stopping','teach_active','battery_valid'))
               and all(b.get(k)==0 for k in ('left_rate','right_rate','left_pulses','right_pulses'))
               and (not owner or b.get('cloud_owner') is True and bool(b.get('owner_tag'))))
        times=(row['at'],b['uptime_ms'],int(row['ts']*1000))
        if not valid or not -250<=times[2]-times[0]<3500:
            previous=start=key=None;continue
        nowkey=(b['boot_id'],b.get('owner_tag') if owner else None,b['stop_count'] if owner else None)
        gap=3500 if owner else 10000
        if previous is None or key!=nowkey or any(not 0<=t-p<=gap for t,p in zip(times,previous)):
            start=times;count=0;peak=0
        else:
            peak=max(peak,times[0]-previous[0])
        count+=1;key=nowkey;previous=times
        yield dict(seconds=min(t-s for t,s in zip(times,start))/1000,samples=count,worst_report_gap_ms=peak,reported_errors=b['cloud_io_errors'],
                   alloc_fails=b.get('alloc_fails'),first_uptime_ms=start[1],last_uptime_ms=times[1])
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('trace',type=Path);p.add_argument('--boot',type=int,required=True)
    p.add_argument('--generation',type=int,required=True);p.add_argument('--owner',action='store_true');a=p.parse_args()
    best=max(windows(map(json.loads,a.trace.read_text().splitlines()),a.boot,a.generation,a.owner),key=lambda r:r['seconds'],default={})
    print(json.dumps(best));raise SystemExit(0 if best.get('seconds',0)>=180 else 1)
