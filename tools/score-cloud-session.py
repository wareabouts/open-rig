"""Score simultaneous, sanitized Firebase and USB journals. No network or hardware access."""
import argparse
import json
import math
import runpy
import statistics
from pathlib import Path

pan_score = runpy.run_path(str(Path(__file__).with_name('score-held-pan.py')))['score']


def load(path):
    rows = []
    lines=path.read_text().splitlines(keepends=True)
    for i,line in enumerate(lines):
        if line.lstrip().startswith('{'):  # The history exporter also prints plain-text headings.
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                if i!=len(lines)-1 or line.endswith('\n'):
                    raise
                # The live writer has only partly flushed the last row.
                # Score the complete prefix and leave the open end unverified.
                break
    return rows


def stats(values):
    values = sorted(values)
    if not values:
        return {'n': 0, 'p95_ms': None, 'max_ms': None}
    return {'n': len(values), 'p95_ms': round(values[math.ceil(len(values)*.95)-1]),
            'max_ms': round(values[-1])}


def key(board):
    return board.get('boot_id'), board.get('boot_tag'), board.get('owner_tag')


def valid_owner(board):
    return (board.get('cloud_owner') is True and board.get('wifi_connected') is True
            and type(board.get('boot_id')) is int and all(key(board)[1:]))


def wheels_idle(boards):
    if not boards:
        return None
    flags = ('battery_valid', 'armed', 'moving', 'releasing')
    rates = ('left_rate', 'right_rate')
    pulses = ('left_pulses', 'right_pulses')
    required = flags + rates + pulses
    if any(any(b.get(k) is None for k in required) for b in boards):
        return None
    return (all(all(b[k] is False for k in flags) and all(b[k] == 0 for k in rates) for b in boards)
            and all(len({b[k] for b in boards}) == 1 for k in pulses))


def clock_tuple(row):
    b = row['board']
    return (b['cloud_time'], b['uptime_ms'], row['at'], round(row['ts']*1000))


def spans(rows, build, gap_ms):
    """A gap in any clock, a lost owner, or an interrupted report stream splits the span."""
    result = []
    current = []
    reasons = []
    for row in rows:
        if row.get('kind') == 'stream_gap' and row.get('stream') == 'report':
            reasons.append('report stream interrupted')
            current = []
        if row.get('kind') != 'report':
            continue
        b = row['board']
        if b.get('build') != build or not valid_owner(b):
            if current:reasons.append('rig build, Wi-Fi or ownership no longer qualifies')
            current = []
            continue
        times = clock_tuple(row)
        if current:
            old = current[-1]
            deltas = [y-x for x, y in zip(clock_tuple(old), times)]
            if key(b) != key(old['board']):
                reasons.append('rig boot or owner changed')
                current = []
            elif max(deltas) > gap_ms or min(deltas) < 0:
                reasons.append('report coverage gap or clock discontinuity')
                current = []
            elif b['uptime_ms'] == old['board']['uptime_ms']:
                continue
        if not -250 <= times[3]-times[0] <= gap_ms:
            reasons.append('report stale on arrival or clocks disagree')
            current = []
            continue
        if not current:
            current = []
            result.append(current)
        current.append(row)
    return result, sorted(set(reasons))


def edge_pairs(events):
    pending = {}
    pairs, incomplete, seen = [], [], set()
    for r in events:
        if r.get('kind') == 'browser_edge':
            edge, side, at = r.get('edge'), r.get('side'), r.get('at_ms')
        elif r.get('event') == 'head_input_edge':
            edge, side, at = r.get('edge'), r.get('direction'), r.get('edgeAt')
        elif r.get('event', '').startswith('bench_'):
            edge, side, at = r['event'][6:], r.get('reason'), r.get('at')
        else:
            continue
        if side not in ('left', 'right') or type(at) not in (int, float):
            continue
        if (at, edge, side) in seen:
            continue
        seen.add((at, edge, side))
        if edge == 'down':
            if side in pending:
                incomplete.append(pending[side])
            pending[side] = {'side': side, 'down': at, 'boot': r.get('boot')}
        elif edge in ('cancel', 'up'):
            start = pending.pop(side, None)
            if start and at > start['down'] and edge == 'up':
                pairs.append({**start, 'up': at})
            else:
                incomplete.append(start or {'side': side, 'up': at})
    return pairs, incomplete + list(pending.values())


def transport(rows):
    b = [r['board'] for r in rows]
    c = [clock_tuple(r) for r in rows]
    return {'samples': len(rows), 'arrival_gap': stats(z[3]-a[3] for a, z in zip(c, c[1:])),
            'firmware_sample_gap': stats(z[1]-a[1] for a, z in zip(c, c[1:])),
            'firebase_write_gap': stats(z[2]-a[2] for a, z in zip(c, c[1:])),
            'sample_to_firebase': stats(times[2]-v['cloud_time'] for times, v in zip(c,b)),
            'firebase_to_observer': stats(times[3]-times[2] for times in c),
            'sample_to_observer': stats(times[3]-v['cloud_time'] for times,v in zip(c,b))}


def dispatch(rows, down, up, hold):
    """Counter edges bound dispatch when Start was already overwritten in head_ok."""
    records = [r['board'] for r in rows if down-5000 <= r['board']['cloud_time'] <= up+2000]
    before = [b for b in records if b['cloud_time'] <= down and len(b.get('head_ok', [])) == 8]
    if not before:
        return None
    prev = before[-1]
    for b in records:
        a = b.get('head_ok', [])
        if b['cloud_time'] < down or len(a) != 8:
            continue
        delta = a[0]-prev['head_ok'][0]
        if delta == 1:
            if hold is None or a[5] != hold:
                return None
            offset = b['cloud_time']-b['uptime_ms']
            if a[4] == 1:
                exact = round(offset + a[7] - down)
                return {'exact_ms': exact} if exact >= -100 else None
            return {'bounds_ms': [max(0, round(prev['cloud_time']-down)), round(b['cloud_time']-down)]}
        if delta != 0:
            return None
        prev = b
    return None


def evaluate(cloud, usb, edges, build, seconds, gap_ms, encoder_gap_ms=500):
    cspans, cnotes = spans(cloud, build, gap_ms)
    uspans, unotes = spans(usb, build, gap_ms)
    windows = []
    for c in cspans:
        for u in uspans:
            if key(c[0]['board']) != key(u[0]['board']):
                continue
            start = max(clock_tuple(c[0])[0],clock_tuple(u[0])[0])
            end = min(clock_tuple(c[-1])[0],clock_tuple(u[-1])[0])
            if end <= start:
                continue
            windows.append((start, end, c, u))
    windows.sort(key=lambda w: w[0])
    def session(w):
        start,end,c,u = w
        within = lambda rows: [r for r in rows if start<=r['board']['cloud_time']<=end]
        cw,uw = within(c),within(u)
        # Count only elapsed time independently covered on both clocks of both sources.
        duration = min([end-start]+[min(y-x for x,y in zip(clock_tuple(rows[0]),clock_tuple(rows[-1])))
                                    if len(rows)>1 else 0 for rows in (cw,uw)])
        b = c[0]['board']
        return {'start_ms': start,'end_ms': end,'seconds': round(duration/1000,3),'boot': b['boot_id'],
                'owner_tag': b['owner_tag'],'cloud': transport(cw), 'usb_arrival_gap': stats((y['ts']-x['ts'])*1000 for x,y in zip(uw,uw[1:])),
                'wheels_idle': wheels_idle([r['board'] for r in cw+uw])}
    sessions = [session(w) for w in windows]
    pairs, incomplete = edge_pairs(edges)
    outcomes = []
    for edge in pairs:
        down,up,side=edge['down'],edge['up'],edge['side']
        w=next((w for w in windows if w[0]<=down and up+1200<=w[1] and edge['boot'] in (None,w[2][0]['board']['boot_id'])),None)
        if not w:
            outcomes.append({**edge,'status':'inconclusive','reason':'Missing common uninterrupted owner, boot or post-release witness'})
            continue
        _,_,c,u=w
        k=key(c[0]['board'])
        commands=[r for r in cloud if r.get('kind')=='input' and not r.get('initial') and r.get('verb')=='JSTART'
                  and (r.get('boot_tag'),r.get('owner_tag')) == k[1:] and down-100<=r.get('packet_at',0)<=up+200]
        hold=commands[0]['args'][0] if len(commands)==1 and commands[0].get('args') else None
        metrics=pan_score(u,down,up,side)
        ticks=sorted({t for r in u for t,_ in r['board'].get('head_samples',[])})
        offset=statistics.median(r['board']['cloud_time']-r['board']['uptime_ms'] for r in u)
        times=[t+offset for t in ticks if down-1000<=t+offset<=up+1800]
        encoder_gap=max((y-x for x,y in zip(times,times[1:])),default=None)
        covered=(times and times[0]<down and times[-1]>=up+1200 and encoder_gap is not None and encoder_gap<=encoder_gap_ms)
        cloud_dispatch=dispatch(c,down,up,hold)
        usb_dispatch=dispatch(u,down,up,hold)
        bounds=[d.get('exact_ms',d.get('bounds_ms',[None,None])[-1]) for d in (cloud_dispatch,usb_dispatch) if d]
        start_by=min(bounds) if bounds else None
        # A drifting head can cross a threshold before the command even left the browser.
        angles={t+offset:raw/10 for r in u for t,raw in r['board'].get('head_samples',[])}
        pre=[v for t,v in sorted(angles.items()) if down-1000<=t<down]
        wrap_degrees=lambda v:(v+180)%360-180
        baseline=[wrap_degrees(v-pre[-1]) for v in pre] if pre else []
        pre_range=round(max(baseline)-min(baseline),2) if len(baseline)>=2 else None
        signed_after=[]
        if baseline and start_by is not None:
            sign=1 if side=='left' else -1
            signed_after=[sign*(wrap_degrees(v-pre[-1])-statistics.median(baseline))
                          for t,v in angles.items() if down+start_by<=t<=up]
        direction_seen=bool(pre_range is not None and pre_range<=.301 and signed_after and max(signed_after)>=.39
                            and hold is not None and metrics.get('same_owner') and metrics.get('starts')==1)
        result={**edge,'session_index':next(i for i,span in enumerate(windows) if span is w),
                'encoder_motion_before_release':direction_seen,'baseline_range_deg':pre_range,'usb_encoder':metrics,'encoder_max_gap_ms':encoder_gap,
                'cloud_start_dispatch':cloud_dispatch,'usb_start_dispatch':usb_dispatch,
                'edge_to_cloud_packet_creation_ms':commands[0]['packet_at']-down if len(commands)==1 else None,
                'edge_to_observed_cloud_input_ms':round(commands[0]['ts']*1000-down) if len(commands)==1 else None}
        if not covered or pre_range is None or pre_range>.301 or hold is None or 'passed' not in metrics or metrics.get('watchdogs') is None or not result['cloud_start_dispatch'] or not result['usb_start_dispatch']:
            reasons=[]
            if pre_range is None or pre_range>.301:reasons.append('No stable pre-command encoder baseline')
            if not covered:reasons.append('Encoder witness has a gap or lacks baseline/post-release samples')
            if hold is None:reasons.append('Missing unique cloud JSTART for the browser gesture')
            if 'passed' not in metrics or metrics.get('watchdogs') is None:reasons.append('Missing accepted command or stop counters')
            if not result['cloud_start_dispatch'] or not result['usb_start_dispatch']:reasons.append('Missing dispatch witness')
            result.update(status='inconclusive',reason='. '.join(reasons))
        else:
            result['status']='pass' if metrics['passed'] and direction_seen else 'fail'
        outcomes.append(result)
    cloud_owned=[r for r in cloud if r.get('kind')=='report' and r['board'].get('build')==build and valid_owner(r['board'])]
    longest=max((s['seconds'] for s in sessions if s['wheels_idle'] is True),default=0)
    for i,s in enumerate(sessions):
        same=[r for r in outcomes if r.get('session_index')==i]
        s['verified_pans']={side:sum(r['side']==side and r['status']=='pass' for r in same) for side in ('left','right')}
    return {'build':build,'target_seconds':seconds,'max_gap_allowed_ms':gap_ms,'longest_idle_base_seconds':longest,
            'continuous_session_verified':longest>=seconds,'windows':sessions,'cloud_evidence_notes':cnotes,'usb_evidence_notes':unotes,
            'cloud_arrival_gaps_including_outages':stats((y['ts']-x['ts'])*1000 for x,y in zip(cloud_owned,cloud_owned[1:])
                                                       if key(x['board'])==key(y['board'])),
            'gestures':outcomes,'incomplete_edges':incomplete,
            'encoder_gap_allowed_ms':encoder_gap_ms,
            'encoder_confirmed_directions':{side:sum(bool(r.get('encoder_motion_before_release')) and r['side']==side for r in outcomes) for side in ('left','right')},
            'verified_pans':{side:sum(r['status']=='pass' and r['side']==side for r in outcomes) for side in ('left','right')}}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('cloud',type=Path);p.add_argument('usb',type=Path);p.add_argument('edges',type=Path,nargs='*')
    p.add_argument('--build',default='combined-rc-v47');p.add_argument('--seconds',type=int,default=180)
    p.add_argument('--max-gap-ms',type=int,default=3500,help='Largest supported witness gap, on every clock.')
    p.add_argument('--max-encoder-gap-ms',type=int,default=500)
    a=p.parse_args()
    if min(a.seconds,a.max_gap_ms,a.max_encoder_gap_ms)<=0:p.error('Time and gap must be positive.')
    result=evaluate(load(a.cloud),load(a.usb),[row for p in a.edges for row in load(p)],a.build,a.seconds,a.max_gap_ms,a.max_encoder_gap_ms)
    print(json.dumps(result,indent=2))
