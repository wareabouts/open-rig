"""Validated pan keyframes and monotone cubic Bezier timing."""
import math

def delta(a,b):return (a-b+180)%360-180

def number(x):return type(x) in (int,float) and math.isfinite(x)

def bezier(u,handles):
    x1,y1,x2,y2=handles
    def cubic(t,a,b):return 3*(1-t)**2*t*a+3*(1-t)*t*t*b+t**3
    lo,hi=0.,1.
    for _ in range(32):
        t=(lo+hi)/2
        if cubic(t,x1,x2)<u:lo=t
        else:hi=t
    t=(lo+hi)/2
    dx=3*(1-t)**2*x1+6*(1-t)*t*(x2-x1)+3*t*t*(1-x2)
    dy=3*(1-t)**2*y1+6*(1-t)*t*(y2-y1)+3*t*t*(1-y2)
    return cubic(t,y1,y2),dy/max(dx,1e-6)

class PanTimeline:
    def __init__(self,points,duration=None):
        if not isinstance(points,list) or not 2<=len(points)<=8:raise ValueError('Timeline needs 2–8 keyframes.')
        self.points=[]
        for i,p in enumerate(points):
            if not isinstance(p,dict) or not number(p.get('time')) or not number(p.get('pan')):raise ValueError(f'Keyframe {i+1}: enter a finite time and pan angle.')
            t,a=p['time'],p['pan'];h=p.get('curve',[1/3,0,2/3,1])
            if not -180<=a<=180 or not 0<=t<=60:raise ValueError(f'Keyframe {i+1}: angle must be within ±180° and time within 0–60 seconds.')
            if i==0 and t!=0 or i and t-self.points[-1]['time']<.5:raise ValueError(f'Keyframe {i+1}: start at 0 and leave at least 0.5 seconds between points.')
            if not isinstance(h,list) or len(h)!=4 or not all(number(x) and 0<=x<=1 for x in h) or h[0]>h[2] or h[1]>h[3]:raise ValueError(f'Keyframe {i+1}: Bezier handles must increase within the curve box.')
            unwrapped=a if not i else self.points[-1]['angle']+delta(a,self.points[-1]['pan'])
            self.points.append(dict(time=t,pan=a,angle=unwrapped,curve=h))
        if max(p['angle'] for p in self.points)-min(p['angle'] for p in self.points)>10+1e-6:raise ValueError('Timeline pan span must stay within 10°.')
        self.duration=self.points[-1]['time'] if duration is None else duration
        if not number(self.duration) or not self.points[-1]['time']<=self.duration<=60:raise ValueError('Timeline length must include the last keyframe and be at most 60 seconds.')
    def at(self,t):
        if t>=self.points[-1]['time']:return self.points[-1]['angle'],0.
        for a,b in zip(self.points,self.points[1:]):
            if t<=b['time']:
                duration=b['time']-a['time'];u=max(0,(t-a['time'])/duration);v,d=bezier(u,b['curve']);change=b['angle']-a['angle']
                return a['angle']+change*v,change*d/duration
        return self.points[0]['angle'],0.

    def braking_target(self,t):
        """Next stop/reversal, allowing same-direction keys to flow through."""
        for i in range(1,len(self.points)):
            point=self.points[i]
            if point['time']<t:continue
            if i==len(self.points)-1:return point['angle']
            incoming=point['angle']-self.points[i-1]['angle']
            outgoing=self.points[i+1]['angle']-point['angle']
            if incoming*outgoing<=0:return point['angle']
        return self.points[-1]['angle']
