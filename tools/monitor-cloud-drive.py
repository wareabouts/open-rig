"""Watch the registered rig's command and feedback streams without claiming it or writing to Firebase."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import threading
import time
from datetime import datetime, timezone
from urllib.request import Request,build_opener
from urllib.error import HTTPError

common=runpy.run_path(str(Path(__file__).with_name('monitor-cloud-idle.py')))
fields=('battery_voltage battery_percent encoder_sample_ok encoder_age_ms position_continuous left_counts right_counts '
        'left_target right_target arm_id hold_id last_stop_ms wifi_reason network_drops last_network_drop '
        'max_loop_us max_update_gap_ms error').split()
verbs={'BSTART','B','BEND','BRELEASE','JSTART','J','JEND','JSTOP','STOP','CONNECT','DISCONNECT','BYE','SESSION','PRESENT','HEARTBEAT','PAN_LEFT','PAN_RIGHT'}
def tag(s):return hashlib.sha256(s.encode()).hexdigest()[:16] if isinstance(s,str) and s else ''
def packet_inputs(v,orders,initial):
    """Known verbs and integer arguments only. Each repeated slot appears once per boot/session."""
    key=(tag(v.get('boot')),tag(v.get('session')))
    if not all(key) or not isinstance(v.get('events'),str) or type(v.get('seq')) is not int or type(v.get('at')) is not int:return
    floor=orders.get(key,0)
    for slot in v['events'].split('|'):
        part=slot.split(',',2)
        if len(part)!=3 or not all(re.fullmatch(r'\d{1,10}',p) for p in part[:2]):continue
        order,tick,cmd=int(part[0]),int(part[1]),part[2].split()
        if not cmd or order<=floor:continue
        orders[key]=max(order,orders.get(key,0))
        if cmd[0] not in verbs or any(not re.fullmatch(r'-?\d{1,10}',x) for x in cmd[1:]):continue
        yield dict(kind='input',ts=time.time(),packet_at=v['at'],packet_seq=v.get('seq'),
                   boot_tag=key[0],owner_tag=key[1],order=order,tick=tick,verb=cmd[0],
                   initial=initial,args=[int(x) for x in cmd[1:]])
def head_evidence(rows):
    """A chronological cross-check. Keep gaps, initial snapshots and absent support explicit."""
    reasons=('none','invalid_argument','not_connected','link_busy','stale_feedback','stale_heartbeat',
             'moving_or_stopping','wrong_hold','old_sequence','expired_update','outside_speed_limit',
             'physical_stop','bounded_pulse_complete')
    verbs=('none','start','update','end','stop')
    previous=None
    for row in rows:
        if row['kind']=='stream_gap':
            yield {k:row.get(k) for k in ('kind','ts','stream','reason','http')}
            if row.get('stream')=='report':previous=None
        elif row['kind']=='input' and row['verb'] in ('CONNECT','DISCONNECT','PAN_LEFT','PAN_RIGHT','JSTART','J','JEND','JSTOP','STOP','BYE'):
            yield {k:row.get(k) for k in ('kind','verb','initial','packet_seq','order','tick','args','boot_tag','owner_tag','ts')}
        elif row['kind']=='report':
            b=row['board']; key=(b.get('boot_id'),b.get('owner_tag'))
            before=previous or {}
            if before.get('boot_id')!=b.get('boot_id'):before={}
            event=dict(kind='rig',ts=row.get('ts'),uptime_ms=b.get('uptime_ms'),boot_id=key[0],owner_tag=key[1])
            timeline=('gimbal','gimbal_status_fresh','gimbal_error','last_stop','stop_count','gimbal_moving','gimbal_stopping',
                      'cloud_io_errors','cloud_late','cloud_owner','pan_test')
            for k in timeline:
                if k in b and b[k]!=before.get(k):event[k]=b[k]
            if not before:event['joystick_diagnostics_available']='head_ok' in b
            for k in ('head_ok','head_rej','head_stop','head_ble'):
                a=b.get(k);old=before.get(k)
                if not isinstance(a,list) or a==old:continue
                if not old:
                    event[k+'_baseline']=a;continue
                if k=='head_rej' and len(a)==6:
                    event['rejected']=dict(count=a[0],verb=verbs[a[1]] if 0<=a[1]<len(verbs) else a[1],
                        reason=reasons[a[2]] if 0<=a[2]<len(reasons) else a[2],hold=a[3],sequence=a[4],at_ms=a[5])
                elif k=='head_stop' and len(a)==3:
                    event['head_ended']=dict(count=a[0],reason=reasons[a[1]] if 0<=a[1]<len(reasons) else a[1],at_ms=a[2])
                elif k=='head_ok':event['accepted']=a
                elif k=='head_ble':event['ble_submissions']=a
            if len(event)>5:
                for k in ('cloud_rx','output_pan','output_tilt','gimbal_encoder_deg','gimbal_pitch_deg','gimbal_angle_age_ms','gimbal_feedback_age_ms'):
                    if k in b:event[k]=b[k]
                yield event
            previous=b

def run(seconds):
    command=common['command'];reg=json.loads(command('firebase','database:get','/rigRegistry','--project',common['PROJECT']))
    if len(reg)!=1:raise ValueError('Expected a single registered rig')
    unit,boardid=next(iter(reg.items()))
    if not re.fullmatch('[A-Za-z0-9]{20,36}',unit):raise ValueError('Unexpected rig identifier')
    token=command('gcloud','auth','print-access-token','--quiet')
    name=common['ROOT']/'runs'/('cloud-drive-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.jsonl')
    lock=threading.Lock();auth=threading.Lock();end=time.monotonic()+seconds
    with open(os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'w',1) as f:
        print(name,flush=True)
        def emit(row):
            with lock:f.write(json.dumps(row,separators=(',',':'))+'\n')
        def watch(which):
            nonlocal token
            prior=None;orders={};last_report=None;last_print=0;retry=1
            while time.monotonic()<end:
                reason='stream_end';status=None
                try:
                    url=common['ORIGIN']+'/rigLive/'+unit+'/'+which+'.json'
                    with auth:used_token=token
                    req=Request(url,headers={'Authorization':'Bearer '+used_token,'Accept':'text/event-stream'})
                    with build_opener(common['NoRedirect']()).open(req,timeout=30) as s:
                        if s.headers.get_content_type()!='text/event-stream':raise ValueError('Not an event stream')
                        print(which+' stream open',flush=True);event='';initial=True
                        for raw in s:
                            if time.monotonic()>=end:return
                            line=raw.decode().strip()
                            if line.startswith('event:'):event=line[6:].strip()
                            if event=='auth_revoked':raise HTTPError(url,401,'observer token expired',{},None)
                            if not line.startswith('data:') or event=='keep-alive':continue
                            if event!='put':raise ValueError('Incomplete stream')
                            e=json.loads(line[5:])
                            if e['path']!='/':raise ValueError('Partial report')
                            v=e['data']
                            if not isinstance(v,dict):continue
                            retry=1
                            if which=='report':
                                row=common['redact'](v,boardid)
                                if not row or last_report==v['at']:continue
                                last_report=v['at'];b=v['board'];row['board'].update({k:b[k] for k in fields if k in b})
                                row['board']['boot_tag']=tag(b.get('cloud_boot'));emit(row)
                                key=tuple(b.get(k) for k in ('boot_id','battery_valid','cloud_owner','moving','releasing','gimbal','gimbal_moving','gimbal_stopping','stop_count','rejected_commands','error'))
                                if key!=prior or time.monotonic()-last_print>20:
                                    print('report',b.get('boot_id'),'age',round(time.time()-v['at']/1000,1),'battery',b.get('battery_voltage'),'owner',b.get('cloud_owner'),'wheel rates',b.get('left_rate'),b.get('right_rate'),'head',b.get('gimbal'),b.get('gimbal_moving'),'stop',b.get('last_stop'),'errors',b.get('error'),b.get('gimbal_error'),flush=True)
                                    last_print=time.monotonic();prior=key
                            else:
                                for entry in packet_inputs(v,orders,initial):
                                    emit(entry)
                                    if entry['verb'] not in ('B','J','PRESENT','HEARTBEAT'):
                                        print('control',entry['verb'],'tick',entry['tick'],'initial snapshot' if initial else '',flush=True)
                            initial=False
                except (OSError,ValueError,KeyError) as ex:
                    reason=type(ex).__name__;status=getattr(ex,'code',None)
                    print(which,'observer interrupted',reason,status or '',flush=True)
                    if status==401:
                        with auth:
                            if token==used_token:
                                try:token=command('gcloud','auth','print-access-token','--quiet')
                                except RuntimeError:reason='observer_auth_unavailable'
                emit(dict(kind='stream_gap',stream=which,reason=reason,http=status,ts=time.time()))
                if status==403:return
                time.sleep(max(0,min(retry,end-time.monotonic())));retry=min(retry*2,30)
        threads=[threading.Thread(target=watch,args=(x,),daemon=True) for x in ('control','report')]
        for t in threads:t.start()
        for t in threads:t.join()

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--seconds',type=int,default=900)
    ap.add_argument('--head-summary',type=Path,metavar='TRACE',help='Print correlated firmware and database observations from a saved trace without network access.')
    args=ap.parse_args()
    if args.head_summary:
        with args.head_summary.open() as f:
            for event in head_evidence(map(json.loads,f)):print(json.dumps(event,separators=(',',':')))
    else:run(args.seconds)
