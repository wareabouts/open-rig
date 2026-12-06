"""Read-only replay of a monitored USB-only pan test. Positive encoder delta is left on this head."""
import argparse
import json
from pathlib import Path


def evaluate(rows):
    for i, command in enumerate(rows):
        verb = command.get('verb')
        if command.get('kind') != 'input' or command.get('initial') or verb not in ('PAN_LEFT', 'PAN_RIGHT'):
            continue
        direction = 1 if verb == 'PAN_LEFT' else 2
        side = 'left' if direction == 1 else 'right'
        result = {'direction': side, 'verified': False}
        tick = command['tick']

        def same_owner(b):
            return (bool(command.get('owner_tag')) and b.get('cloud_owner') is True
                    and b.get('owner_tag') == command['owner_tag'] and b.get('boot_tag') == command['boot_tag']
                    and b.get('battery_valid') is False and b.get('armed') is False)

        def has_angle(b):
            return (b.get('gimbal') == 'connected' and b.get('gimbal_status_fresh')
                    and b.get('gimbal_angle_age_ms', 99999) < 1200
                    and isinstance(b.get('gimbal_encoder_deg'), list) and bool(b['gimbal_encoder_deg']))

        baseline = None
        for row in reversed(rows[:i]):
            if row['kind'] == 'stream_gap' or command['ts'] - row['ts'] > 1.5:
                break
            if row['kind'] == 'report':
                b = row['board']
                if same_owner(b) and has_angle(b) and b['uptime_ms'] <= tick and isinstance(b.get('pan_test'), list):
                    baseline = b
                break
        if not baseline:
            yield {**result, 'reason': 'No fresh pre-command angle from this controller'}
            continue
        for row in rows[i+1:]:
            if row['ts'] - command['ts'] > 7 or row['kind'] == 'stream_gap':
                break
            if row['kind'] != 'report':
                if row.get('verb') in ('PAN_LEFT','PAN_RIGHT','STOP','JSTART','BYE'):
                    break
                continue
            b = row['board']
            if not same_owner(b) or any(b.get(k) != baseline.get(k) for k in ('left_pulses','right_pulses','stop_count')):
                break
            receipt = b.get('pan_test', [])
            if len(receipt) != 5 or receipt[:2] != [x + 1 for x in baseline['pan_test'][:2]] or receipt[2:4] != [direction, 1]:
                continue
            if not has_angle(b) or b.get('gimbal_moving') or b.get('gimbal_stopping') or b['uptime_ms'] - b['gimbal_angle_age_ms'] <= receipt[4] + 500:
                continue
            delta = (b['gimbal_encoder_deg'][0] - baseline['gimbal_encoder_deg'][0] + 180) % 360 - 180
            signed = delta if direction == 1 else -delta
            result.update(verified=signed >= .4, encoder_delta_deg=round(delta, 2), browser_tick_to_rig_ms=receipt[4]-tick,
                          reason='Expected direction measured' if signed >= .4 else 'Wrong direction or no clear movement')
            break
        yield result if 'reason' in result else {**result, 'reason':'No uninterrupted receipt and post-stop angle from this controller'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace', type=Path)
    args = parser.parse_args()
    with args.trace.open() as source:
        results = list(evaluate(list(map(json.loads, source))))
    for result in results:
        print(json.dumps(result))
    raise SystemExit(0 if {r['direction'] for r in results if r['verified']} == {'left','right'} else 1)
