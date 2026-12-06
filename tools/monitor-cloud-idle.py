"""Read-only hardware check for a hosted cloud controller. Never claims the rig.
Open the connection dialog in the hosted app. The board must be USB powered.
Use --replay PATH to score a previously captured sanitized trace offline.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
from datetime import datetime, timezone
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
PROJECT = 'openrig-cd7c9'
ORIGIN = 'https://openrig-cd7c9-default-rtdb.firebaseio.com'
FIELDS = ('build boot_id uptime_ms wifi_connected wifi_rssi_dbm battery_valid armed moving releasing '
          'gimbal_moving teach_active left_rate right_rate left_pulses right_pulses cloud_owner cloud_time '
          'stop_count last_stop cloud_state cloud_http cloud_tls rejected_commands').split()

class IdleWindow:
    def __init__(self, seconds, build):
        self.target, self.build = seconds, build
        self.best = self.duration = self.samples = 0
        self.reset()

    def reset(self):
        self.first = self.previous = self.key = None
        self.duration = self.samples = 0

    def observe(self, row):
        if row.get('kind') != 'report':
            self.reset()
            return False
        b = row['board']
        ok = (b.get('build') == self.build and b.get('wifi_connected') is True
              and b.get('cloud_owner') is True and bool(b.get('owner_tag'))
              and all(b.get(k) is False for k in ('battery_valid','armed','moving','releasing','gimbal_moving'))
              and not b.get('teach_active') and b.get('left_rate') == b.get('right_rate') == 0
              and all(type(b.get(k)) is int for k in ('uptime_ms','boot_id','stop_count','left_pulses','right_pulses'))
              and -0.25 <= row['ts'] - row['at']/1000 < 3.5)
        if not ok:
            self.reset()
            return False
        key = tuple(b[k] for k in ('boot_id','owner_tag','stop_count','left_pulses','right_pulses'))
        times = (row['at'],b['uptime_ms'],row['ts']*1000)
        if self.key != key or any(t < p or t-p > 3500 for t,p in zip(times,self.previous or times)):
            self.reset()
        self.key = key
        self.first = self.first or times
        self.previous = times
        self.samples += 1
        self.duration = min(t-f for t,f in zip(times,self.first))/1000
        self.best = max(self.best,self.duration)
        return self.duration >= self.target

def summarize(rows):
    """Summarize only reports from the qualifying window, excluding boot/preflight peaks."""
    a,b=rows[0]['board'],rows[-1]['board']
    print(f"{len(rows)} reports on boot {b['boot_id']}; "
          f"stops {a['stop_count']} → {b['stop_count']}; "
          f"wheel pulses {b['left_pulses']-a['left_pulses']}, {b['right_pulses']-a['right_pulses']}")
    gaps=[r['at']-l['at'] for l,r in zip(rows,rows[1:])]
    if gaps:
        source="USB" if rows[0].get("source")=="usb" else "Firebase"
        print(f"Largest gap between {source} reports: {max(gaps)} ms")
    for key in ('cloud_get_ms','cloud_put_ms','cloud_gap_ms','cloud_upload_age'):
        # Each report samples the last completed request. Shorter requests between reports may be missed.
        values=sorted(r['board'][key][0] for r in rows if key in r['board'])
        if values: print(f"{key} sampled median/p95/max (ms): {values[len(values)//2]}/{values[(95*len(values)-1)//100]}/{values[-1]}")
    for key in ('cloud_io_errors','cloud_late','cloud_slow_presence','rejected_commands'):
        if key not in a or key not in b:continue
        delta=[y-x for x,y in zip(a[key],b[key])] if isinstance(b[key],list) else b[key]-a[key]
        print(f"{key} change: {delta}")


HEAD_FIELDS = ('gimbal gimbal_moving gimbal_stopping gimbal_status_fresh gimbal_status_delayed '
               'gimbal_status_age_ms gimbal_feedback_age_ms gimbal_status_count gimbal_angle_age_ms '
               'gimbal_encoder_deg gimbal_pitch_deg gimbal_error mode_code output_pan output_tilt '
               'head_samples head_hold_marks head_ok head_rej head_ble head_stop head_pan_test pan_test cloud_rx menu_open stop_button_pressed').split()

def redact(report, board_id):
    if not isinstance(report,dict) or not isinstance(report.get('board'),dict):return None
    b = report['board']
    if b.get('rig_id') != board_id:raise ValueError('Registered board mismatch')
    # Known firmware diagnostic arrays/values only. Raw session IDs and commands stay out of the file.
    extra = ('cloud_get_ms cloud_put_ms cloud_gap_ms cloud_late cloud_late_age cloud_seq_gap '
             'cloud_ws cloud_ws_frame cloud_ws_ignored cloud_ws_tx cloud_ws_write_rc cloud_ws_ack cloud_settled_head cloud_report_gap_ms cloud_upload_age cloud_nodelay cloud_io_status cloud_io_errors cloud_io_idf cloud_io_errno cloud_slow_presence free_byte_heap largest_heap_block serial_report_drops '
             'alloc_fails alloc_size_caps cpu_idle_pct cloud_tls_failure cloud_cert_flags tls_tx_bytes cloud_auth_gen').split()
    clean = {k:b[k] for k in FIELDS+extra+HEAD_FIELDS if k in b}
    owner = b.get('cloud_session') or ''
    if isinstance(b.get('cloud_boot'),str) and b['cloud_boot']:
        clean['boot_tag']=hashlib.sha256(b['cloud_boot'].encode()).hexdigest()[:16]
    clean['owner_tag'] = hashlib.sha256(owner.encode()).hexdigest()[:16] if b.get('cloud_owner') and owner else ''
    return dict(kind='report',ts=time.time(),at=report['at'],board=clean)

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*unused):return None

def command(*args):
    r=subprocess.run(args,cwd=ROOT/'hosting',capture_output=True,text=True,timeout=25)
    if r.returncode:raise RuntimeError('Failed to read Firebase with the existing developer login')
    return r.stdout.strip()

def usb_witness(args):
    # Open before Connect cloud. Opening a USB serial adapter may reset the board.
    import serial  # Already used by the project's USB diagnostic tools.
    port=serial.Serial(port=None,baudrate=115200,timeout=.55,exclusive=True)
    port.dtr=port.rts=False
    port.port=args.usb_port
    end=time.monotonic()+args.timeout
    name=ROOT/'runs'/('usb-cloud-idle-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.jsonl')
    scorer=IdleWindow(args.seconds,args.build)
    board_id=None
    with port,open(os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'w',1) as f:
        print('Passive USB witness:',name,flush=True)
        while time.monotonic()<end:
            try:b=json.loads(port.readline())
            except (UnicodeError,ValueError):continue
            if not isinstance(b,dict) or b.get('build')!=args.build:continue
            if board_id is None:
                if any(b.get(k) is not False for k in ('battery_valid','armed','moving','releasing','teach_active','gimbal_moving')):
                    raise RuntimeError('USB-only idle state was not confirmed. No serial commands sent.')
                board_id=b['rig_id']
            row=redact({'board':b,'at':b['cloud_time']},board_id)
            row['source']='usb'
            f.write(json.dumps(row,separators=(',',':'))+'\n')
            if scorer.observe(row):
                print(f'Same stationary cloud owner witnessed over USB for {scorer.duration:.2f} s ({scorer.samples} reports).')
                return True
    print(f'USB witness timed out. Longest window: {scorer.best:.2f} s.')
    return False


def run(args):
    scorer=IdleWindow(args.seconds,args.build)
    if args.replay:
        window=[]
        with open(args.replay) as f:
            for line in f:
                row=json.loads(line);passed=scorer.observe(row)
                if scorer.samples<=1:window=[]
                if scorer.samples:window.append(row)
                if passed:
                    summarize(window);break
        print(f'Longest observed idle-control window: {scorer.best:.2f} s',flush=True)
        return scorer.best>=args.seconds
    if args.usb_port:return usb_witness(args)
    reg=json.loads(command('firebase','database:get','/rigRegistry','--project',PROJECT))
    if len(reg)!=1:raise ValueError('Expected one registered rig')
    unit,board_id=next(iter(reg.items()))
    if not re.fullmatch('[A-Za-z0-9]{20,36}',unit):raise ValueError('Invalid rig identity')
    name=ROOT/'runs'/('cloud-idle-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.jsonl')
    deadline=time.monotonic()+args.timeout
    last_at=last_print=0
    with open(os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'w',1) as f:
        print('Logging to',name,flush=True)
        while time.monotonic()<deadline:
            tok=command('gcloud','auth','print-access-token','--quiet')
            req=Request(ORIGIN+'/rigLive/'+unit+'/report.json',headers={'Accept':'text/event-stream','Authorization':'Bearer '+tok})
            try:
                with build_opener(NoRedirect).open(req,timeout=20) as stream:
                    if stream.headers.get_content_type()!='text/event-stream':raise ValueError('Not a stream')
                    print('Read-only report stream open',flush=True)
                    event=''
                    for raw in stream:
                        if time.monotonic()>=deadline:break
                        line=raw.decode().strip()
                        if line.startswith('event:'):event=line[6:].strip()
                        if not line.startswith('data:') or event=='keep-alive':continue
                        if event!='put':raise ValueError('Reopening stream for full report')
                        envelope=json.loads(line[5:])
                        if envelope['path']!='/':raise ValueError('Reopening stream for full report')
                        row=redact(envelope['data'],board_id)
                        if row is None or row['at']==last_at:continue
                        last_at=row['at'];f.write(json.dumps(row,separators=(',',':'))+'\n')
                        passed=scorer.observe(row)
                        if time.monotonic()-last_print>=15 or passed:
                            last_print=time.monotonic();b=row['board']
                            print(f"{b['build']} boot {b['boot_id']} owner={b['cloud_owner']} idle streak={scorer.duration:.2f}s best={scorer.best:.2f}s stops={b['stop_count']} samples={scorer.samples}",flush=True)
                        if passed:return True
            except (OSError,ValueError,KeyError) as e:
                print('Stream interrupted:',type(e).__name__,flush=True)
            scorer.reset();f.write(json.dumps(dict(kind='stream_end',ts=time.time()))+'\n');time.sleep(.5)
    print(f'Test timed out. Longest idle window {scorer.best:.2f} s.',flush=True)
    return False

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--build',default='combined-rc-v40')
    p.add_argument('--seconds',type=int,default=180)
    p.add_argument('--timeout',type=int,default=540)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--replay',type=Path)
    mode.add_argument('--usb-port',help='Optional read-only serial witness. Open before claiming cloud control.')
    raise SystemExit(0 if run(p.parse_args()) else 1)
