"""Short bidirectional velocity measurements with unchanged transport watchdogs."""
import asyncio, math, secrets
from gimbal_motion import velocity
from pan_position import angle_delta, camera_angle
from range_survey import encoders

LEVELS=(50,75,100,150,200,280,400,480,510)

def duration_for(speed):
    if type(speed) is not int or speed not in LEVELS:
        raise ValueError('Choose a measured speed level: 50, 75, 100, 150, 200, 280, 400, 480 or 510.')
    return min(2.5,350/speed)

def probe_parameters(axis, speed, extended=False):
    duration = duration_for(speed)
    if axis not in ('pan','tilt','roll'):
        raise ValueError('Choose pan, tilt or roll.')
    if type(extended) is not bool:
        raise ValueError('Extended measurement must be true or false.')
    if not extended:
        return duration, 30, 35, 10
    # Explicit experimental windows based on the measured pulse rates and coast.
    # Limits remain finite; pan480/510 are deliberately absent from this batch.
    windows = {
        'pan': {50:6, 200:2, 400:1.5},
        'tilt': {50:6, 200:4, 400:2.3, 510:1.8},
        'roll': {50:6, 200:2.5, 280:2, 400:1.5, 510:1.2},
    }
    if speed not in windows[axis]:
        raise ValueError('This axis/speed has no extended test window. Use a listed batch level or the original short probe.')
    return windows[axis][speed], 45, 50, 40

def slope(samples):
    if len(samples)<3:return None
    t=[v[0] for v in samples];y=[v[1] for v in samples]
    mt=sum(t)/len(t);my=sum(y)/len(y)
    den=sum((x-mt)**2 for x in t)
    return sum((x-mt)*(v-my) for x,v in zip(t,y))/den if den else None

async def start_speed(p,data):
    axis=data.get('axis');speed=data.get('speed')
    duration,travel_limit,optical_limit,settle_count=probe_parameters(axis,speed,data.get('extended',False))
    c=p.c
    async with c.lock:
        if not c.connected or c.phase!='ready' or c.motion and not c.motion.done():raise ValueError('Connect and wait for Ready.')
        c.stop_event=asyncio.Event();p.seen=p.now();p.require_camera=True;p.guard()
        p.identity=secrets.token_urlsafe(24);p.sequence=-1;c.error=None;c.phase='positioning'
        p.result=dict(active=True,id=p.identity,kind='speed_probe',status='preparing',message='Reading starting pose.')
        c.motion=asyncio.create_task(run_speed(p,axis,speed,duration,travel_limit,optical_limit,settle_count))

async def run_speed(p,axis,speed,duration,travel_limit=30,optical_limit=35,settle_count=10):
    c=p.c;failure=None;results=[];anchor=None;camera=None
    def metric(state):
        return state['gyro_deg']['tilt'] if axis=='tilt' else state['encoder_deg']['pan' if axis=='pan' else 'tilt']
    async def sample(leg,phase,begin):
        await p.read();state=c.telemetry['84'];current=encoders(state)
        if anchor and any(abs(angle_delta(current[a],anchor[a]))>travel_limit for a in anchor):
            raise RuntimeError(f'{travel_limit}° encoder travel guard reached. Return toward the starting pose at low speed.')
        optical=camera_angle(camera,c.tracking_observation['pose'])
        if optical is not None and optical>optical_limit:raise RuntimeError(f'{optical_limit}° camera travel guard reached. Return at low speed.')
        value=metric(state)
        if not math.isfinite(value):raise RuntimeError('Invalid speed measurement. Reconnect and read diagnostics.')
        t=p.now()-begin
        c.journal.add('speed_probe_sample',id=p.identity,axis=axis,speed=leg,phase=phase,elapsed=t,encoder=current,gyro=state['gyro_deg'],camera_rotation_deg=optical)
        return t,value,current
    try:
        await p.read();anchor=encoders(c.telemetry['84']);camera=c.tracking_observation['pose']
        # Tested endpoints are posture-specific. Keep tilt tests in the central region.
        if axis=='tilt' and not -15<=c.telemetry['84']['gyro_deg']['tilt']<=10:
            raise RuntimeError('Tilt speed tests must start between −15° and +10° gyro tilt. Return near level using a slow sweep.')
        c.journal.add('speed_probe_start',id=p.identity,axis=axis,speed=speed,duration=duration,encoder=anchor,travel_limit=travel_limit,optical_limit=optical_limit,settle_count=settle_count)
        for direction in (1,-1):
            signed=speed*direction;begin=p.now();samples=[];last=None;unwrapped=0.;base=metric(c.telemetry['84'])
            deadline=begin+duration
            while p.now()<deadline:
                p.guard();await c.write(velocity(**{a:signed if a==axis else 0 for a in ('pan','tilt','roll')}))
                t,value,current=await sample(signed,'moving',begin)
                delta=angle_delta(value,base if last is None else last)
                if abs(delta)>5:raise RuntimeError('Feedback changed over 5° between samples. Lower the test speed.')
                unwrapped+=delta;last=value;samples.append((t,unwrapped))
                expected=(-1 if axis=='pan' else 1)*direction
                if unwrapped*expected < -.8:
                    raise RuntimeError('Motion reversed against the requested direction. Test stopped; do not increase this speed.')
                p.result.update(status='moving',message=f'{axis.title()} {signed:+d}: measuring speed and stop travel.')
                await asyncio.sleep(.04)
            before=metric(c.telemetry['84']);stop_at=p.now()-begin
            c.journal.add('speed_probe_stop',id=p.identity,axis=axis,speed=signed,elapsed=stop_at,metric=before)
            await c.zeros()
            settled=[]
            for _ in range(settle_count):
                _,value,_=await sample(signed,'settling',begin);settled.append(value);await asyncio.sleep(.08)
            extra=sum(angle_delta(v,before) for v in settled[-4:])/4
            steady=[s for s in samples if s[0]>=.25]
            result=dict(speed=signed,rate_deg_s=slope(steady),fit_seconds=steady[-1][0]-steady[0][0] if len(steady)>1 else 0,
                        samples=len(steady),travel_deg=unwrapped,post_stop_travel_deg=extra)
            results.append(result);c.journal.add('speed_probe_leg',id=p.identity,axis=axis,**result)
            p.guard()
    except Exception as exc:failure=str(exc) or type(exc).__name__
    finally:
        c.phase='stopping'
        try:await c.zeros()
        except Exception as exc:
            c.connected=False;failure=((failure+' ') if failure else '')+f'Stop failed: {str(exc) or type(exc).__name__}'
        message=failure or ' / '.join(f'{r["speed"]:+d}: {r["rate_deg_s"]:.2f}°/s; stop travel {r["post_stop_travel_deg"]:+.2f}°' if r['rate_deg_s'] is not None else f'{r["speed"]:+d}: too few samples' for r in results)
        p.result.update(active=False,status='stopped' if failure else 'complete',message=message,legs=results)
        c.journal.add('speed_probe_result',id=p.identity,axis=axis,speed=speed,duration=duration,legs=results,error=failure)
        c.log('error' if failure else 'info',message);c.error=failure;p.identity=None;c.phase='ready' if c.connected else 'disconnected'
