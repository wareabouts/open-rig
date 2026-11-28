#!/usr/bin/env python3
"""Download an offline powered diagnostic without clearing or arming it."""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import time
import serial


def analyze(data):
    rows=[];malformed=[]
    for n,line in enumerate(data.splitlines(),1):
        try: rows.append(json.loads(line))
        except (json.JSONDecodeError,UnicodeDecodeError):malformed.append(n)
    groups={}
    for row in rows:
        if row.get('type')!='sample':continue
        for side in ('left','right'):
            r=row[side];key=(row['stage'],side)
            g=groups.setdefault(key,dict(stage=row['stage'],side=side,samples=0,read_errors=0,field_errors=0,net_counts=0,travel_counts=0,max_gap_ms=0,previous=None))
            g['samples']+=1
            if r['raw']<0:g['read_errors']+=1;g['previous']=None;continue
            if r['status']&0x38!=0x20:g['field_errors']+=1;g['previous']=None;continue
            previous=g['previous']
            if previous and previous['boot']==row['boot']:
                gap=row['ms']-previous['ms'];g['max_gap_ms']=max(g['max_gap_ms'],gap)
                if 0<gap<=250:
                    delta=(r['raw']-previous['raw']+2048)%4096-2048
                    g['net_counts']+=delta;g['travel_counts']+=abs(delta)
            g['previous']=dict(raw=r['raw'],ms=row['ms'],boot=row['boot'])
    for g in groups.values():g.pop('previous')
    results=[r for r in rows if r.get('type')=='result']
    return dict(sha256=hashlib.sha256(data).hexdigest(),bytes=len(data),malformed_lines=malformed,
                complete=any(r.get('type')=='complete' for r in rows),
                results=results,stages=list(groups.values()),
                events=[r for r in rows if r.get('type')!='sample'],
                scope='Reported electrical directions and commanded pulses; no assumed distance, battery voltage, torque or calibrated forward sign.')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port');p.add_argument('--replay',type=Path);args=p.parse_args()
    if args.replay:
        data=args.replay.read_bytes();folder=args.replay.parent
    else:
        if not args.port:p.error('--port or --replay required')
        folder=Path('runs')/('powered-download-'+dt.datetime.now().strftime('%Y%m%d-%H%M%S'));folder.mkdir(parents=True)
        with serial.Serial(args.port,115200,timeout=.5,write_timeout=2) as port:
            port.dtr=False;port.rts=False
            time.sleep(.5);port.reset_input_buffer();port.write(b'EXPORT\n')
            deadline=time.monotonic()+30;expected=None;parts=[]
            while time.monotonic()<deadline:
                line=port.readline()
                if line.startswith(b'BEGIN_POWERED_LOG '):expected=int(line.split()[1]);continue
                if expected is not None:
                    if line.strip()==b'END_POWERED_LOG':break
                    parts.append(line)
            else:raise SystemExit('Export timed out. Board log is unchanged; reconnect USB and retry.')
            data=b''.join(parts)
            (folder/'powered.jsonl').write_bytes(data)
            if expected is None or len(data)!=expected:raise SystemExit('Incomplete export preserved locally. Board log is unchanged; retry download.')
    report=analyze(data);(folder/'summary.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(dict(folder=str(folder.resolve()),bytes=len(data),complete=report['complete'],malformed_lines=report['malformed_lines']),indent=2))

if __name__=='__main__':main()
