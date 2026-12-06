"""Score actual keyboard/pointer edges against native StreamCam exposure times.
Angles default to camera +Y, independently observed on this camera for pan left.
Times bound crossing a stated optical threshold, never the instant torque changes.
"""
import argparse
import json
import sys
from pathlib import Path
import cv2
import numpy as np

def load(path):
    with Path(path).open() as f:
        for line in f:
            if line.startswith('{') and line.rstrip().endswith('}'):
                yield json.loads(line)

def pairs(rows):
    pending={}
    for r in sorted(rows,key=lambda v:v.get('edgeAt',v.get('at_ms',v.get('at',0)))):
        ev=r.get('event','')
        if ev=='head_input_edge':edge,side,t=r.get('edge'),r.get('direction'),r['edgeAt']
        elif ev.startswith('bench_'):edge,side,t=ev[6:],r.get('reason'),r['at']
        elif r.get('kind')=='browser_edge':edge,side,t=r.get('edge'),r.get('side'),r['at_ms']
        else:continue
        if side not in ('left','right'):continue
        if edge=='down':pending[side]=t
        if edge=='cancel':pending.pop(side,None)
        if edge=='up' and side in pending:yield pending.pop(side)/1000,t/1000,side

def degree(r,reference):
    return np.rad2deg(cv2.Rodrigues(r@reference.T)[0].reshape(3))

def score(raw,down,up,side,next_press=None):
    end=min(up+2.1,next_press-.05) if next_press else up+2.1
    src=[r for r in raw if down-1.2<=r['ts']<=end]
    good=[r for r in src if r['valid']]
    out=dict(side=side,key_at=round(down*1000),hold_ms=round((up-down)*1000),valid=len(good),frames=len(src),
             marker_sets=sorted(set(tuple(r['usable_faces']) for r in good)),ambiguous=sum(bool(r.get('ambiguous')) for r in src))
    if len(good)<10:return {**out,'reason':'insufficient optical samples'}
    t=np.array([r['ts'] for r in good]);rot=[np.array(r['rotation']) for r in good]
    base=(t>=down-1)&(t<=down-.05);post=(t>=end-.65)&(t<=end)
    out.update(valid_fps=round((len(good)-1)/float(t[-1]-t[0]),1),max_gap_ms=round(1000*float(max(np.diff(t)))),
               reprojection_p95_px=round(float(np.percentile([r['reprojection_px'] for r in good],95)),3))
    if sum(base)<10 or sum(post)<10 or t[-1]<end-.2:return {**out,'reason':'missing pre-press baseline or settled window'}
    # Use an actual baseline pose near the median. All rotations remain proper.
    first=rot[np.flatnonzero(base)[0]];rel=np.array([degree(r,first) for r in rot])
    idx=np.flatnonzero(base)[np.argmin(np.linalg.norm(rel[base]-np.median(rel[base],axis=0),axis=1))]
    angles=np.array([degree(r,rot[idx]) for r in rot]);angles-=np.median(angles[base],axis=0)
    axis=np.array([0.,1.,0.]);y=angles@axis;mad=float(np.median(np.abs(y[base]-np.median(y[base]))))
    # Median-of-three centered; bounds around crossings include both neighbors.
    smooth=np.array([np.median(y[max(0,i-1):i+2]) for i in range(len(y))])
    center=float(np.median(y[post]));noise=max(.6,4*1.4826*mad)
    out.update(quiet_y_sigma_deg=round(float(np.std(y[base])),3),threshold_deg=round(noise,3),
               final_camera_rotvec_deg=np.round(np.median(angles[post],axis=0),3).tolist(),
               end_y_deg=round(center,3),target_window_end_ms=round((end-up)*1000))
    if out['max_gap_ms']>150:return {**out,'reason':'optical coverage gap exceeds 150 ms'}
    sign=1 if side=='left' else -1
    hit=next((i for i in range(1,len(y)-2) if down<=t[i]<=up and min(sign*smooth[i:i+3])>=noise),None)
    if hit is None:return {**out,'reason':'no persistent change above threshold during hold'}
    bounds=lambda i,ref:[max(0,round((t[max(i-2,0)]-ref)*1000)),max(0,round((t[min(i+1,len(t)-1)]-ref)*1000))]
    out['threshold_onset_ms']=bounds(hit,down)
    out['y_at_release_deg']=round(float(np.interp(up,t,smooth)),3)
    # Find the first post-release point that stays within the final angle's
    # band for every remaining centered sample, with >= 500ms of coverage.
    inside=np.abs(smooth-center)<=noise
    i=next((j for j in range(len(y)) if up<=t[j]<=end-.5 and np.all(inside[j:])),None)
    out['within_final_band_ms']=None if i is None else bounds(i,up)
    out['signed_motion_confirmed']=bool(sign*center>noise)
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('optical');p.add_argument('history',nargs='+');args=p.parse_args()
    raw=list(load(args.optical));seen=set()
    for filename in args.history:
        events=list(pairs(load(filename)))
        for j,(down,up,side) in enumerate(events):
            if (down,up,side) in seen:continue
            seen.add((down,up,side));result=score(raw,down,up,side,min((d for d,_,_ in events if d>up),default=None))
            print(json.dumps(result,separators=(',',':')))
