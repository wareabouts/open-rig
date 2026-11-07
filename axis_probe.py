"""Short axis characterization with encoder, camera and heartbeat guards."""
import asyncio, math, secrets
from gimbal_motion import velocity
from pan_position import angle_delta,camera_angle

async def start_probe(p,data):
    axis=data.get('axis');value=data.get('speed');duration=data.get('duration')
    if axis not in ('pan','tilt','roll'):raise ValueError('Choose pan, tilt or roll.')
    limit=50 if axis=='roll' else 100
    if type(value) is not int or not 0<abs(value)<=limit:raise ValueError(f'{axis.title()} probe limit is ±{limit} raw.')
    if type(duration) not in (int,float) or not math.isfinite(duration) or not .1<=duration<=1.5 or axis=='roll' and duration>.5:
        raise ValueError('Choose 0.1–1.5 seconds; roll probes are limited to 0.5 seconds.')
    c=p.c
    async with c.lock:
        if not c.connected or c.phase!='ready' or c.motion and not c.motion.done():raise ValueError('Connect and wait for Ready.')
        c.stop_event=asyncio.Event();p.seen=p.now();p.require_camera=True;p.guard()
        p.identity=secrets.token_urlsafe(24);p.sequence=-1;c.error=None;c.phase='positioning'
        p.result=dict(active=True,id=p.identity,status='preparing',kind='axis_probe',axis=axis,speed=value,message='Reading the starting pose.')
        c.motion=asyncio.create_task(run_probe(p,axis,value,duration))

async def run_probe(p,axis,value,duration):
    c=p.c;failure=None;start=None;camera=None;began=p.now()
    try:
        await p.read();start=dict(c.telemetry['84']['encoder_deg']);camera=c.tracking_observation['pose']
        c.journal.add('axis_probe_start',id=p.identity,axis=axis,speed=value,duration=duration,encoder=start)
        deadline=p.now()+duration
        while p.now()<deadline:
            p.guard();args={'pan':0,'tilt':0,'roll':0};args[axis]=value
            await c.write(velocity(**args));await p.read()
            current=c.telemetry['84']['encoder_deg']
            if any(abs(angle_delta(current[a],start[a]))>(8 if a=='pan' else 4) for a in start):raise RuntimeError('Travel guard reached. Use a shorter pulse before retrying.')
            optical=camera_angle(camera,c.tracking_observation['pose'])
            if optical is not None and optical>12:raise RuntimeError('Camera observed more than 12° travel. Use a shorter pulse.')
            p.result.update(status='moving',message=f'{axis.title()} probe {value:+d}',current_angle=current['pan'])
            c.journal.add('axis_probe_sample',id=p.identity,encoder=current,elapsed=p.now()-began)
            await asyncio.sleep(.04)
    except Exception as exc:failure=str(exc) or type(exc).__name__
    finally:
        c.phase='stopping'
        try:await c.zeros()
        except Exception as exc:
            c.connected=False
            failure=f'{failure or ""} Stop failed: {str(exc) or type(exc).__name__}. Disconnect and reconnect before retrying.'
        if not failure:
            try:
                for _ in range(12):await p.read();await asyncio.sleep(.1)
            except Exception as exc:failure=str(exc) or type(exc).__name__
        end=dict(c.telemetry.get('84',{}).get('encoder_deg',{}))
        result=dict(axis=axis,speed=value,duration=duration,encoder_start=start,encoder_end=end,
                    encoder_delta={a:angle_delta(end[a],start[a]) for a in start} if start and end else None,
                    camera_rotation_deg=camera_angle(camera,c.tracking_observation['pose']) if c.tracking_observation else None)
        p.result.update(result,active=False,status='stopped' if failure else 'complete',message=failure or 'Probe stopped. Measured movement is saved in the session log.')
        c.journal.add('axis_probe_result',id=p.identity,**result,error=failure)
        c.log('error' if failure else 'info',p.result['message'],probe=result)
        c.error=failure;p.identity=None;c.phase='ready' if c.connected else 'disconnected'
