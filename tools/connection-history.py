"""Print recent hosted controller diagnostics with the project's signed-in Firebase CLI. Read-only."""
import argparse
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

PROJECT = 'openrig-cd7c9'
HOSTING = Path(__file__).resolve().parents[1] / 'hosting'

def read(path):
    result = subprocess.run(['firebase', 'database:get', path, '--project', PROJECT],
                            cwd=HOSTING, capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise SystemExit('Could not read diagnostics. Check Firebase CLI access to OpenRig.')
    return json.loads(result.stdout) or {}

def stamp(at):
    return datetime.fromtimestamp(at/1000,timezone.utc).strftime('%H:%M:%S.%f')[:-3]

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--unit',help='Registered rig identifier when more than one is present.')
    parser.add_argument('--attempts',type=int,default=1)
    args=parser.parse_args()
    ids=read('/rigRegistry')
    unit=args.unit or (next(iter(ids)) if len(ids)==1 else '')
    if unit not in ids or not re.fullmatch(r'[A-Za-z0-9]{20,36}',unit):
        raise SystemExit('Choose a registered rig with --unit.')
    data=read('/rigDiagnostics/'+unit)
    records=sorted((r for r in (data if isinstance(data,list) else data.values()) if r),key=lambda r:r['started'],reverse=True)
    if not records:print('No browser traces uploaded yet. Refresh the hosted app and connect once.')
    for r in records[:max(1,args.attempts)]:
        rows=json.loads(r['events'])
        print(f"Attempt at {stamp(r['started'])} UTC, {len(rows)} retained events")
        for x in rows:
            allowed=('at','event','reason','chip','drive','age','serverAge','readMs','writeMs','mine','ready','fresh','armed','stop','why','hidden','focus','dialog','live','online','http','tls','up','beatAge','getMs','putMs','gapMs','reportGapMs','uploadAge','cloud_ws','cloud_ws_ack','cloud_ws_tx','cloud_ws_frame','cloud_ws_write_rc','late','lateAge','seqGap','ioErrors','ioStatus','ioIdf','ioErrno','slowPresence','boot','seq','owned','base','head','battery','headState','headFresh','headStopping','headAge','angleAge','headReplies','headFault','output','angles','stopButton','menu','teach','rejected','allocFails','heapBlock','authGen','packetSeq','controlOrder','issueTick','holdId','updateSeq','input','head_ok','head_rej','head_ble','head_stop','cloud_rx','pan_test','source','panEnabled','panTestEnabled','edgeAt','edgeSource','direction','edge')
            print(json.dumps({k:x[k] for k in allowed if k in x},ensure_ascii=True))
