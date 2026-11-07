"""Experimental SDK p48 orientation toggle with the shared stop/heartbeat guards."""
import asyncio,secrets
from range_survey import camera_guard,encoders
from pan_position import angle_delta

TOGGLE=bytes.fromhex('aa55060000484eff')

async def start_switch(p):
    c=p.c
    async with c.lock:
        if not c.connected or c.phase!='ready' or c.motion and not c.motion.done():
            raise ValueError('Connect and wait for Ready before switching orientation.')
        camera_guard(p)
        if not c.tracking_observation['pose'].get('valid'):
            raise ValueError('Show the cube clearly in the camera before testing the orientation switch.')
        c.stop_event=asyncio.Event();p.seen=p.now();p.require_camera=False;p.mapping=None
        p.identity=secrets.token_urlsafe(24);p.sequence=-1;c.error=None;c.phase='positioning'
        p.result=dict(active=True,id=p.identity,kind='orientation_switch',status='preparing',message='Checking the starting pose for the SDK orientation toggle.')
        c.motion=asyncio.create_task(run_switch(p))

async def run_switch(p):
    c=p.c;failure=None;before=None;after=None
    try:
        await p.read();before=encoders(c.telemetry['84']);gyro=c.telemetry['84'].get('gyro_deg',{})
        starting_orientation = ('horizontal' if abs(angle_delta(before['tilt'],0))<=5 else
                                'vertical' if abs(angle_delta(before['tilt'],90))<=5 else None)
        if starting_orientation is None or any(abs(gyro.get(a,999))>5 for a in ('tilt','roll')):
            raise ValueError('Orientation probes require a near-level horizontal or vertical starting pose. Return roll and tilt near their starting positions first.')
        camera_guard(p)
        p.result['starting_orientation']=starting_orientation
        c.journal.add('orientation_switch_start',id=p.identity,encoder=before,command=TOGGLE.hex(),starting_orientation=starting_orientation)
        await c.write(TOGGLE);deadline=p.now()+6
        p.result.update(status='observing',message='SDK orientation toggle sent once; observing encoder and camera feedback.')
        while p.now()<deadline:
            p.guard();camera_guard(p);await p.read();after=encoders(c.telemetry['84'])
            c.journal.add('orientation_switch_sample',id=p.identity,encoder=after,gyro=c.telemetry['84'].get('gyro_deg'))
            await asyncio.sleep(.1)
    except Exception as exc:failure=str(exc) or type(exc).__name__
    finally:
        c.phase='stopping'
        try:await c.zeros()
        except Exception as exc:failure=(failure or '')+' Stop delivery failed: '+str(exc);c.connected=False
        p.result.update(active=False,status='stopped' if failure else 'complete',message=failure or 'Orientation probe complete. Check measured change before classifying the command.',encoder_start=before,encoder_end=after)
        c.journal.add('orientation_switch_result',**p.result);c.error=failure;c.log('error' if failure else 'info',p.result['message'])
        p.identity=None;c.phase='ready' if c.connected else 'disconnected'
