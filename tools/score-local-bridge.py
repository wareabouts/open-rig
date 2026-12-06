"""Summarize authenticated local sessions in a Mac bridge journal, without dumping board data."""
from argparse import ArgumentParser
from datetime import datetime
import json


def sessions(rows):
    active = None
    for row in rows:
        event = row.get('event','')
        if event.startswith('Authenticated Wi-Fi connection'):
            if active:
                yield active
            active = dict(start=row['time'], end='journal ended', samples=[], expirations=0)
        elif active:
            if 'state' in row:
                active['samples'].append(row)
            if event.startswith('Page heartbeat expired'):
                active['expirations'] += 1
            if event.startswith(('WIFI connection lost','USB disconnected')):
                active['end'] = event
                yield active
                active = None
    if active:
        yield active


def score(session):
    rows = session.pop('samples')
    if not rows:
        return dict(session,samples=0)
    boards = [r['state'] for r in rows]
    times = [datetime.fromisoformat(r['time']).timestamp() for r in rows]
    gaps = sorted(1000*(b-a) for a,b in zip(times,times[1:]))
    largest_delay = max((r['local_timing']['sample_delay_ms'] for r in rows if 'local_timing' in r), default=None)
    return dict(session, build=boards[-1].get('build'), samples=len(rows),
                seconds=round(times[-1]-times[0],1), p95_gap_ms=round(gaps[int(.95*(len(gaps)-1))]) if gaps else None,
                max_gap_ms=round(gaps[-1]) if gaps else None, max_logged_delay_ms=largest_delay,
                head_fresh_samples=sum(b.get('gimbal_status_fresh') is True for b in boards),
                min_byte_heap=min((b['free_byte_heap'] for b in boards if 'free_byte_heap' in b),default=None),
                alloc_failures_added=boards[-1].get('alloc_fails',0)-boards[0].get('alloc_fails',0),
                local_frames=rows[-1].get('local_frames'))


if __name__ == '__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('journal')
    parser.add_argument('--since',help='ISO timestamp with UTC offset')
    args=parser.parse_args()
    since=datetime.fromisoformat(args.since) if args.since else None
    with open(args.journal) as file:
        for session in sessions(json.loads(line) for line in file if line.strip()):
            if since is None or datetime.fromisoformat(session['start'])>=since:
                print(json.dumps(score(session)))
