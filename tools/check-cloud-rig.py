"""Check the USB rig's own Firebase telemetry. No heartbeats or movement commands.

Default is read-only. --pair-usb-only provisions an unpaired USB-only board
with a per-device credential and requires the physical switch to be off.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import time
from urllib.request import Request, urlopen

import serial

PROJECT='openrig-cd7c9'
KEY='AIzaSyAQ2vxsLr-md3q-yoyf_4rK6bnsRPcHcYw'
DIR=Path(__file__).resolve().parents[1]/'hosting'

def report(port, check, timeout=10):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        try:
            b=json.loads(port.readline())
        except (ValueError, UnicodeError):
            continue
        if isinstance(b,dict) and b.get('firmware')=='base-remote-v1' and check(b):
            return b
    raise SystemExit('No matching fresh USB report. Check firmware, cable, Wi-Fi and Cloud status in OpenRig.')

def isolated(b):
    return (all(b.get(k) is False for k in ('moving','releasing','armed','gimbal_moving','teach_active','battery_valid')) and
            0<=b.get('battery_adc_mv',999)<200)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('port')
    ap.add_argument('--pair-usb-only',action='store_true',help='Confirm USB is the only power source and pair this board')
    args=ap.parse_args()
    port=serial.Serial(port=None,baudrate=115200,timeout=.45,exclusive=True)
    port.dtr=port.rts=False
    port.port=args.port
    with port:
        b=report(port,lambda _:True)
        board=b.get('rig_id','')
        if not re.fullmatch('[a-f0-9]{12}',board) or not b.get('cloud_boot'):
            raise SystemExit('Install cloud-capable firmware first.')
        unit=b.get('cloud_unit','')
        if not unit:
            if not (args.pair_usb_only and isolated(b)):
                raise SystemExit('Use hosted pairing, or confirm physical isolation before selecting --pair-usb-only.')
            with urlopen(Request('https://identitytoolkit.googleapis.com/v1/accounts:signUp?key='+KEY,
                         data=b'{"returnSecureToken":true}',headers={'Content-Type':'application/json'}),timeout=12) as response:
                identity=json.load(response)
            unit=identity['localId']
            secret=identity['refreshToken']
            if not re.fullmatch('[a-zA-Z0-9]{20,36}',unit) or not re.fullmatch(r'[-.\w]{40,660}',secret):
                raise SystemExit('Unexpected credential format. No change made to the board.')
            b=report(port,lambda _:True)
            if b.get('rig_id')!=board or b.get('cloud_unit') or not isolated(b):
                raise SystemExit('Board state changed before pairing.')
            port.write(f'CLOUD {unit} {secret}\n'.encode())
            report(port,lambda b:b.get('cloud_unit')==unit and b.get('rig_id')==board,25)
            subprocess.run(['firebase','database:set','/rigRegistry/'+unit,'--data',json.dumps(board),
                            '--force','--project',PROJECT],cwd=DIR,check=True,stdout=subprocess.DEVNULL)
        if not re.fullmatch('[a-zA-Z0-9]{20,36}',unit):raise SystemExit('Unexpected device identity.')
        print('USB device identity confirmed. Waiting for Wi-Fi and Firebase.',flush=True)
        status = None
        def online(b):
            nonlocal status
            if b.get('cloud_unit') != unit: return False
            current=(b.get('wifi_connected'),b.get('cloud_state'),b.get('cloud_http'),b.get('cloud_tls'))
            if current!=status:
                print(f'Wi-Fi {current[0]}, cloud {current[1]}, HTTP {current[2]}, TLS {current[3]}',flush=True)
                status=current
            return current[0] and current[1]=='online'
        b=report(port,online,75)
        previous=0
        for i in range(2):
            r=subprocess.run(['firebase','database:get','/rigLive/'+unit+'/report','--project',PROJECT],
                             cwd=DIR,check=True,capture_output=True,text=True,timeout=20)
            data=json.loads(r.stdout)
            remote=(data or {}).get('board',{})
            if not (data and remote.get('cloud_boot')==b['cloud_boot'] and remote.get('rig_id')==board
                    and remote.get('build')==b['build'] and remote.get('wifi_connected') is True
                    and data['at']>previous and -500<=time.time()*1000-data['at']<15000):
                raise SystemExit('Missing fresh report from this boot. Check Wi-Fi, time sync and pairing.')
            if any(remote.get(k) is not False for k in ('armed','moving','gimbal_moving')):
                raise SystemExit('Idle state could not be verified in remote telemetry.')
            previous=data['at']
            print(f"Verified Firebase report {i+1}/2 from {remote['build']} boot {remote.get('boot_id')}, uptime {remote['uptime_ms']} ms, base and gimbal idle.",flush=True)
            if not i:time.sleep(7)

if __name__=='__main__':main()
