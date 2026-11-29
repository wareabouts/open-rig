"""Stationary Wi-Fi regression through the running app's HTTP control endpoints.
Requires disconnected motor power. Every requested wheel rate is zero.
"""
import argparse
import json
import pathlib
import threading
import time
import urllib.error
import urllib.request
import uuid

p = argparse.ArgumentParser()
p.add_argument('--motor-power-disconnected', action='store_true', required=True)
p.add_argument('--seconds', type=int, default=20)
p.add_argument('--cycles', type=int, default=5)
p.add_argument('--output', default='runs/base-app-stream.jsonl')
a = p.parse_args()
root = 'http://127.0.0.1:8766'
token = json.load(urllib.request.urlopen(root + '/api/session'))['token']
frames, errors, latencies = [], [], []
done = threading.Event()

def api(path, payload=None):
    request = urllib.request.Request(root + path, data=None if payload is None else json.dumps(payload).encode(), headers={'Content-Type':'application/json', 'Origin':root, 'X-Session-Token':token})
    try:
        with urllib.request.urlopen(request, timeout=2) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(exc.read().decode()) from exc

def wait_for(predicate, timeout=5):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        state = api('/api/state')
        if predicate(state):
            return state
        time.sleep(.03)
    raise AssertionError('Expected app state did not arrive')

def poll():
    try:
        while not done.is_set():
            state = api('/api/state')
            frames.append({'host_s':time.monotonic(), **state})
            if state['usb'] != 'connected':
                raise AssertionError(state['error'])
            api('/api/action', {'action':'heartbeat'})
            done.wait(.25)
    except Exception as exc:
        errors.append(str(exc))

worker = None
try:
    api('/api/connect_wifi', {'host':'192.168.50.197', 'id':'181f5d76efd0'})
    wait_for(lambda s:s['usb']=='connected')
    worker = threading.Thread(target=poll)
    worker.start()
    for cycle in range(a.cycles):
        state = wait_for(lambda s:s['board'].get('armed') and s['board_age'] < .5)
        board = state['board']
        assert board['calibrated'] and board['status_fresh'] and board['oled_ok']
        stops, rejects = board['stop_count'], board['rejected_commands']
        gesture = str(uuid.uuid4())
        api('/api/base', {'kind':'start','gesture':gesture,'mode':'drive','arm_id':board['arm_id']})
        end = time.monotonic() + a.seconds
        sequence = 0
        while time.monotonic() < end:
            assert not errors, errors
            sequence += 1
            before = time.monotonic()
            api('/api/base', {'kind':'update','gesture':gesture,'sequence':sequence,'left':0,'right':0})
            latencies.append(time.monotonic()-before)
            latest = frames[-1]['board']
            # The poller can still hold the preceding cycle's snapshot.
            if latest['uptime_ms'] >= board['uptime_ms']:
                assert not latest['moving'] and latest['stop_count']==stops and latest['rejected_commands']==rejects, latest.get('last_stop')
            time.sleep(max(0, .075-(time.monotonic()-before)))
        # Match the app Stop action, including its preceding end-hold request.
        api('/api/base', {'kind':'end','gesture':gesture})
        before = time.monotonic()
        api('/api/base', {'kind':'stop'})
        wait_for(lambda s:s['board'].get('stop_count',0)>stops)
        latency = time.monotonic()-before
        assert latency < .5, f'App Stop acknowledgement took {latency:.3f}s'
        print(f'PASS cycle {cycle+1}: {a.seconds}s updates; app Stop {latency:.3f}s', flush=True)
    assert not errors, errors
    print('Maximum HTTP update time:', round(max(latencies),3),'seconds')
finally:
    done.set()
    if worker: worker.join(timeout=3)
    try: api('/api/disconnect_usb', {})
    finally: pathlib.Path(a.output).write_text(''.join(json.dumps(r)+'\n' for r in frames))
