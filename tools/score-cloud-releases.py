"""Bound release-to-stopped timing using retained control events and board uptime samples."""
import argparse
import json
from pathlib import Path

def active(board,axis):
    if axis=='base':
        return bool(board['moving'] or board['releasing'] or board['left_rate'] or board['right_rate'])
    return bool(board['gimbal_moving'] or board['gimbal_stopping'])

def score(rows):
    inputs=[r for r in rows if r['kind']=='input' and not r['initial']]
    reports=[r['board'] for r in rows if r['kind']=='report']
    out=[]
    for i,r in enumerate(inputs):
        verb=r['verb']
        if verb not in ('BRELEASE','BEND','JEND','JSTOP'):continue
        axis='base' if verb.startswith('B') else 'gimbal'
        start,update=('BSTART','B') if axis=='base' else ('JSTART','J')
        key=(r['boot_tag'],r['owner_tag']); tick=r['tick']
        # A bare STOP can be emitted by focus/visibility or switching workspaces.
        # Require a matching active gesture and a nonzero target before attributing a release.
        prev=[]
        for e in reversed(inputs[:i]):
            if (e['boot_tag'],e['owner_tag'])!=key:continue
            if e['verb'] in ('BYE','STOP','BRELEASE' if axis=='base' else 'JEND','BEND' if axis=='base' else 'JSTOP'):break
            prev.append(e)
            if e['verb']==start:break
        if not prev or prev[-1]['verb']!=start or not any(e['verb']==update and any(e['args'][-2:]) for e in prev):continue
        gesture=prev[-1]
        if verb!='JSTOP' and r['args']!=gesture['args'][:len(r['args'])]:continue
        limit=min((e['tick'] for e in inputs[i+1:] if (e['boot_tag'],e['owner_tag'])==key and e['verb'] in (start,'BYE','STOP')),default=tick+10000)
        seg=[b for b in reports if b.get('boot_tag')==key[0] and gesture['tick']<=b['uptime_ms']<min(limit,tick+10000)]
        motion=None;closed=None;why='missing moving or stopped sample'
        for b in seg:
            if b['owner_tag']!=key[1]:
                if motion:why='ownership lost during measurement';break
                continue
            if axis=='gimbal' and (b['gimbal']!='connected' or not b['gimbal_status_fresh']):
                if motion:why='gimbal feedback unavailable';break
                continue
            if motion and b['stop_count']!=motion['stop_count']:
                why='stop counter changed during measurement';break
            if active(b,axis):motion=b
            elif motion:
                if b['uptime_ms']<tick:motion=None;why='motion ended before release event';continue
                closed=b;break
        d=dict(axis=axis,release=verb,tick=tick)
        if closed is None:d['unresolved']=why
        else:d.update(low_ms=max(0,motion['uptime_ms']-tick),high_ms=closed['uptime_ms']-tick,
                      configured_ramp_ms=gesture['args'][4 if axis=='base' else 2] if len(gesture['args'])>(4 if axis=='base' else 2) else None)
        out.append(d)
    return out

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('trace',type=Path)
    for x in score([json.loads(l) for l in ap.parse_args().trace.read_text().splitlines()]):print(json.dumps(x))
