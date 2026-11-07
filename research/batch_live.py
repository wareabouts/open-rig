"""Run one guarded batch operation against the existing Motion lab backend."""
import argparse
import json
import time
import urllib.request
import urllib.error
from pathlib import Path

BASE = 'http://127.0.0.1:8765'

def get(path):
    return json.load(urllib.request.urlopen(BASE + path, timeout=5))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('operation', choices=['observe', 'survey', 'snapshot', 'recover'])
    parser.add_argument('--axis', choices=['pan', 'tilt', 'roll'], default='pan')
    parser.add_argument('--speed', type=int, default=50)
    parser.add_argument('--duration', type=float, default=10)
    args = parser.parse_args()
    state = get('/api/state')
    headers = {'Origin': BASE, 'X-Control-Token': state['token'], 'Content-Type': 'application/json'}
    def post(path, data=None):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(BASE+path, data=json.dumps(data or {}).encode(), headers=headers), timeout=5))
        except urllib.error.HTTPError as exc:
            raise RuntimeError(json.load(exc).get('error',str(exc))) from exc
    # Disable expensive frame archiving while preserving the running capture and tracking.
    native = post('/api/native/recording', {'save_frame': False})
    session = native['session']
    def camera(after=0):
        return get('/api/native/status?session='+session+'&after='+str(after))
    record = {'operation': args.operation, 'axis': args.axis, 'speed': args.speed, 'duration': args.duration,
              'started_epoch': time.time(), 'log': state['log_path'], 'samples': []}
    path = Path('runs') / ('batch-'+args.operation+'-'+str(int(time.time()))+'.json')
    motion = False
    try:
        if args.operation == 'recover':
            post('/api/disconnect')
            post('/api/connect')
            post('/api/stop')
            state = post('/api/pan/read')
            record['recovery'] = {k:state.get(k) for k in ('phase','connected','telemetry')}
        elif args.operation == 'snapshot':
            urllib.request.urlretrieve(BASE+'/api/native/preview?session='+session+'&sequence='+str(native['preview']['sequence']), 'runs/batch-preview.jpg')
            record['native'] = {k:v for k,v in native.items() if k != 'results'}
        else:
            health = camera()
            poses = [r for r in health.get('results', []) if r.get('valid')]
            if not health.get('active') or not health.get('tracking') or not poses or time.time()-poses[-1]['capture_epoch_ms']/1000 > .4:
                raise RuntimeError('No fresh measured cube pose; leave hardware stationary and restore tracking.')
            last_valid = poses[-1]['capture_epoch_ms']/1000
            # Cached history is read before movement. Never parse hundreds of old
            # overlay/prediction payloads between the first two motion heartbeats.
            after = health.get('sequence', 0)
            sequence = 0
            previous_heartbeat = None
            if args.operation == 'survey':
                motion = True
                state = post('/api/axis/survey', {'axis': args.axis, 'speed':args.speed, 'duration':args.duration})
                identity = state['position']['id']
            deadline = time.monotonic() + args.duration + (12 if motion else 0)
            next_read = 0
            while time.monotonic() < deadline:
                if motion:
                    now = time.monotonic()
                    if previous_heartbeat is not None:
                        record.setdefault('heartbeat_gaps_seconds', []).append(now-previous_heartbeat)
                    previous_heartbeat = now
                    state = post('/api/position/heartbeat', {'id':identity,'sequence':sequence})
                    sequence += 1
                health = camera(after)
                frames = health.get('results', [])
                if frames:
                    after = max(r.get('sequence', 0) for r in frames)
                    valid = [r for r in frames if r.get('valid')]
                    if valid: last_valid = valid[-1]['capture_epoch_ms']/1000
                if not health.get('active') or time.time()-last_valid > .8:
                    raise RuntimeError('Measured cube pose lost for 0.8 seconds; stopped for camera repositioning.')
                if not motion and time.monotonic() >= next_read:
                    state = post('/api/pan/read')
                    next_read = time.monotonic()+.2
                record['samples'].append({'epoch':time.time(), 'frames':frames, 'telemetry':state.get('telemetry',{}).get('84'),
                                          'capture_fps':health.get('capture_fps'),'pose_fps':health.get('pose_fps')})
                if motion and not state['position']['active']:
                    record['result'] = state['position']
                    if state['position']['status'] != 'complete':raise RuntimeError(state['position'].get('message','Motion failed'))
                    break
                time.sleep(.06)
            else:
                if motion:raise RuntimeError('Motion deadline exceeded')
    except Exception as exc:
        record['error'] = str(exc)
    finally:
        if motion:
            try:post('/api/stop')
            except Exception as exc:record['stop_error'] = str(exc)
        try:
            final = get('/api/state')
            record['final'] = {k:final.get(k) for k in ('phase','moving','connected','position','telemetry')}
        except Exception as exc:
            record['final_read_error'] = str(exc)
        record['ended_epoch'] = time.time()
        path.write_text(json.dumps(record)+'\n')
        print(json.dumps({'path':str(path), 'error':record.get('error'), 'stop_error':record.get('stop_error'), 'result':record.get('result'), 'samples':len(record['samples'])}))
    if record.get('error') or record.get('stop_error'):raise SystemExit(1)

if __name__ == '__main__':main()
