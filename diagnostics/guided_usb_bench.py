#!/usr/bin/env python3
"""Durable USB-only diagnostic recorder. Never issues motor commands."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import time
import serial


def summarize(records):
    groups = {}
    events = []
    boots = set()
    for row in records:
        if 'boot' in row: boots.add(row['boot'])
        if row.get('type') != 'sample':
            if row.get('type') in ('stage_end','complete','boot','logger_lost','button_down','oled_error'):
                events.append(row)
            continue
        key = (row['stage'], row['side'])
        g = groups.setdefault(key, dict(samples=0, read_errors=0, field_errors=0,
             positive_counts=0, negative_counts=0, net_counts=0, discontinuities=0,
             max_read_us=0, previous=None, min_count=0, max_count=0))
        g['samples'] += 1
        g['max_read_us'] = max(g['max_read_us'],row['read_us'])
        if not row['ok']:
            g['read_errors'] += 1; g['previous'] = None; continue
        if not row['field_ok']:
            g['field_errors'] += 1; g['previous'] = None; continue
        previous = g['previous']
        if previous and previous['boot']==row['boot'] and 0 < row['ms']-previous['ms'] <= 500:
            delta = (row['raw']-previous['raw']+2048)%4096-2048
            # Larger sample jumps are flagged, not silently accepted as motion.
            if abs(delta)>1024: g['discontinuities'] += 1
            else:
                g['net_counts'] += delta
                g['positive_counts'] += max(0,delta)
                g['negative_counts'] += max(0,-delta)
                g['min_count']=min(g['min_count'],g['net_counts'])
                g['max_count']=max(g['max_count'],g['net_counts'])
        elif previous: g['discontinuities'] += 1
        g['previous']=row
    result = []
    for (stage,side),g in groups.items():
        g.pop('previous')
        g.update(stage=stage,side=side,observed_span_degrees=(g['max_count']-g['min_count'])*360/4096)
        g['findings']=[]
        if g['read_errors']:g['findings'].append('I2C reads failed: inspect this leg power, ground, SDA/SCL and connectors with USB disconnected.')
        if g['field_errors']:g['findings'].append('Magnet status unhealthy: inspect magnet centering, gap and orientation.')
        if g['discontinuities']:g['findings'].append('Sampling gaps or large jumps: repeat slowly; continuous turn count is unverified.')
        if stage.startswith(side+'_') and stage.endswith(('forward','backward')) and g['observed_span_degrees']<5:
            g['findings'].append('Less than 5 degrees observed: motion not demonstrated; check shaft-to-magnet coupling or repeat.')
        if stage in ('stationary',side+'_cable') and g['observed_span_degrees']>2:
            g['findings'].append('Over 2 degrees while asked to hold still: check for actual movement, magnet motion or noisy readings.')
        result.append(g)
    return dict(scope='USB logic and hand-turned sensors only; no motor, load, voltage or mechanical accuracy certification',
                boot_count=len(boots),button_presses=sum(r['type']=='button_down' for r in events),
                complete=any(r['type']=='complete' for r in events),events=events,stages=result)


def save_summary(path,records):
    report=summarize(records)
    temp=path.with_suffix('.tmp');temp.write_text(json.dumps(report,indent=2));temp.replace(path)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--button-only',action='store_true');parser.add_argument('--port');parser.add_argument('--replay',type=Path)
    args=parser.parse_args()
    if args.replay:
        records=[json.loads(line)['device'] for line in args.replay.read_text().splitlines() if 'device' in json.loads(line)]
        save_summary(args.replay.with_name('summary.json'),records);return
    if not args.port:parser.error('--port required to record')
    folder=Path('runs')/('usb-guided-'+dt.datetime.now().strftime('%Y%m%d-%H%M%S'));folder.mkdir(parents=True)
    print('Recording to '+str(folder.resolve()),flush=True)
    records=[];last_sync=0;last_report=0;last_heartbeat=0;started=False;complete_at=None
    with (folder/'serial.jsonl').open('a',buffering=1) as log, serial.Serial(args.port,115200,timeout=.2,write_timeout=1) as port:
        # Wait for actual firmware signature, never send a start to unrelated firmware.
        # Reset into normal boot, keeping GPIO0 released, to capture provenance.
        port.dtr=False;port.rts=True;time.sleep(.15);port.rts=False
        opened=time.monotonic();buffer=bytearray()
        try:
            while True:
                now=time.monotonic()
                if now-last_heartbeat>=1 and started:
                    port.write(b'H');last_heartbeat=now
                chunk=port.read(4096)
                buffer.extend(chunk)
                if len(buffer)>65536:raise RuntimeError('Oversized serial line; recording stopped, inspect raw firmware output.')
                while b'\n' in buffer:
                    raw,_,rest=buffer.partition(b'\n');buffer=bytearray(rest)
                    text=raw.decode('utf-8',errors='replace').strip()
                    entry={'host_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'host_monotonic':time.monotonic(),'raw':text}
                    try:
                        data=json.loads(text)
                        if isinstance(data,dict):entry['device']=data;records.append(data)
                    except json.JSONDecodeError:data={}
                    log.write(json.dumps(entry)+'\n')
                    if data.get('type')=='boot':
                        print(text,flush=True)
                        if data.get('firmware')=='usb-guided-v2':
                            log.flush();os.fsync(log.fileno());port.write(b'HB' if args.button_only else b'HG');started=True
                    if data.get('type') in ('stage_start','stage_end','button_progress','advance_rejected','logger_lost','complete'):
                        print(text,flush=True);save_summary(folder/'summary.json',records)
                    if data.get('type')=='complete':complete_at=time.monotonic()
                if now-last_sync>=1:log.flush();os.fsync(log.fileno());last_sync=now
                if now-last_report>=5:save_summary(folder/'summary.json',records);last_report=now
                if not started and now-opened>15:raise RuntimeError('No diagnostic boot signature. Reset ESP32 with EN, then restart this logger.')
                if complete_at and now-complete_at>2:break
        except (KeyboardInterrupt,serial.SerialException,RuntimeError) as exc:
            print('Recording ended: '+str(exc),flush=True)
        finally:
            log.flush();os.fsync(log.fileno());save_summary(folder/'summary.json',records)
            print('Saved raw log and summary in '+str(folder.resolve()),flush=True)

if __name__=='__main__':main()
