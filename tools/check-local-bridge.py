"""Measure the hosted controller's local bridge endpoints without commanding motion.
Requires the reviewed pyserial environment, USB-only power, and a paired Mac.
"""
import atexit
import argparse
import json
import runpy
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from pathlib import Path

import serial


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('seconds', type=int)
    args.add_argument('--serial', default='/dev/cu.usbserial-0001')
    args.add_argument('--port', default=8766, type=int)
    args.add_argument('--check-ble', action='store_true',help='Request a gimbal connection only, without motion.')
    args.add_argument('--max-gap-ms', type=int, help='Fail if any observed feedback interval exceeds this limit.')
    args.add_argument('--require-head', action='store_true', help='Require fresh gimbal feedback through the end of the test.')
    args.add_argument('--warm-cloud', action='store_true',
                      help='Wait for an established cloud socket before switching to local Wi-Fi.')
    a = args.parse_args()
    rig = runpy.run_path(str(Path(__file__).with_name('check-cloud-rig.py')))
    port = serial.Serial(None, baudrate=115200, timeout=.5, exclusive=True)
    port.dtr = port.rts = False
    port.port = a.serial
    port.open()
    atexit.register(port.close)
    initial = rig['report'](port, lambda b: b.get('wifi_connected') and b.get('wifi_ip'), 25)
    if not rig['isolated'](initial) or initial.get('cloud_owner'):
        raise SystemExit('Requires battery absent, motors idle, and no cloud owner.')
    if a.warm_cloud:
        initial = rig['report'](port, lambda b: b.get('cloud_state') == 'online'
                                and b.get('wifi_ip') and rig['isolated'](b) and not b.get('cloud_owner'), 65)
    print(json.dumps(dict(starting_build=initial['build'], starting_cloud=initial['cloud_state'],
                          starting_gimbal=initial['gimbal'], starting_heap=initial['free_byte_heap'])), flush=True)
    base = f'http://127.0.0.1:{a.port}'
    token = ''
    def request(path, data=None):
        req = Request(base+path, None if data is None else json.dumps(data).encode(),
                      headers={'X-Session-Token': token})
        try:
            with urlopen(req,timeout=5) as r:
                return json.load(r)
        except HTTPError as e:
            raise RuntimeError(f"{path} rejected: {json.load(e).get('error',e.code)}") from None
    token = request('/api/session')['token']
    if request('/api/state')['usb'] not in ('disconnected', 'error'):
        raise SystemExit('Another local controller is active.')
    lease = request('/api/site-pair', {'host':initial['wifi_ip'],'id':initial['rig_id']})['lease']
    def site(path, **extra):
        return request('/api/site-rig', dict(path=path,lease=lease,at=int(time.time()*1000),**extra))
    started = last = time.monotonic()
    all_status_ages=[];late_polls=0
    prev = None
    head_first=None;head_gap_start=None;head_longest_gap=0.;head_fresh=0
    ble_requested=False;head_states=set();blocked=[];wire=[];rssis=[]
    gaps, heaps, blocks, failures, phases = [], [], [], [], set()
    pulses = (initial['left_pulses'], initial['right_pulses'])
    try:
        while time.monotonic()-started < a.seconds:
            state = site('/api/state')
            b = state['board']
            if b:
                all_status_ages.append(state['board_age'])
                if state['board_age']>=.5:late_polls+=1
                if (b['boot_id'] != initial['boot_id'] or b['moving'] or b['gimbal_moving'] or
                        (b['left_pulses'],b['right_pulses']) != pulses or b['battery_valid']):
                    raise RuntimeError('Board reset, motion, or battery detected. Ending test.')
                now = time.monotonic()
                head_ok = b.get('gimbal')=='connected' and b.get('gimbal_status_fresh') is True
                if head_ok:
                    head_first=now if head_first is None else head_first
                    if head_gap_start is not None:head_longest_gap=max(head_longest_gap,now-head_gap_start)
                    head_gap_start=None
                    head_fresh+=1
                elif head_first is not None and head_gap_start is None:
                    head_gap_start=now
                if (a.check_ble or a.require_head) and not ble_requested and now-started>5:
                    site('/api/action',body={'action':'connect_gimbal'});ble_requested=True
                if b['uptime_ms'] != prev:
                    gaps.append(now-last); last=now; prev=b['uptime_ms']
                    heaps.append(b['free_byte_heap'])
                    blocks.append(b['largest_heap_block']); failures.append(b['alloc_fails'])
                    phases.add(b['cloud_state']);head_states.add(b['gimbal']);blocked.append(b.get('network_send_blocked',0))
                    rssis.append(b['wifi_rssi_dbm'])
                    wire.append(len(json.dumps(list(b.values()),separators=(',',':'))))
                # Same cutoff as the hosted manual controls. Never renew from an old sample.
                if state['board_age']<.5:
                    site('/api/action', body={'action':'heartbeat'})
            time.sleep(.08)
        if a.require_head and (head_first is None or head_gap_start is not None or head_longest_gap>2):
            raise RuntimeError('Gimbal feedback did not remain available. See reported states and gap.')
        if not gaps or time.monotonic()-last>1:
            raise RuntimeError('Fresh status stopped.')
        if a.max_gap_ms is not None and max(gaps)*1000>a.max_gap_ms:
            raise RuntimeError(f'Local session stayed connected, but a feedback interval exceeded {a.max_gap_ms} ms.')
    finally:
        try: site('disconnect')
        finally:
            if gaps:
                gaps.sort()
                print(json.dumps(dict(build=initial['build'],seconds=round(time.monotonic()-started,2),
                    distinct_samples=len(gaps),gap_p95_ms=round(gaps[int(.95*(len(gaps)-1))]*1000),
                    max_sample_gap_ms=round(max(gaps)*1000),min_heap=min(heaps),min_contiguous=min(blocks),
                    allocation_failures_added=failures[-1]-failures[0],cloud_phases=sorted(phases),
                    max_board_age_ms=round(max(all_status_ages)*1000),late_polls=late_polls, polls=len(all_status_ages),wheel_pulse_change=0,
                    gimbal_states=sorted(head_states),head_connected_seconds=round(last-head_first,1) if head_first else 0,
                    head_longest_gap=round(head_longest_gap,2),head_fresh_polls=head_fresh,blocked_added=blocked[-1]-blocked[0],worst_rssi=min(rssis),
                    median_values_bytes=sorted(wire)[len(wire)//2])),flush=True)


if __name__=='__main__':
    main()
