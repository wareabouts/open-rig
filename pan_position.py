"""Bounded encoder-feedback pan positioning, independent of HTTP/UI.

Only this runner owns motor writes while its task is active. Camera/heartbeat
leases authorize continued operation; encoder replies close the control loop.
"""
import asyncio
import math
import secrets
from dataclasses import dataclass, replace
from pan_mapping import PanMap
from gimbal_motion import velocity
from gimbal_telemetry import query
from trajectory import PanTimeline
from braking import PanBraking


def angle_delta(target, current):
    return (target-current+180) % 360-180


def wrap_angle(angle):
    return (angle+180) % 360-180


@dataclass(frozen=True)
class PositionRequest:
    target: float
    speed: int
    easing: str
    timeline: object = None
    require_camera: bool = True
    coordinate: str = "encoder"
    map_profile: str = "vertical"

    @classmethod
    def parse(cls, data):
        coordinate=data.get('coordinate','encoder')
        profile=data.get('map_profile','vertical')
        if profile not in ('vertical','horizontal'):raise ValueError('Choose a measured vertical or horizontal pan map.')
        if coordinate not in ('encoder','corrected'):raise ValueError('Choose Encoder or Corrected pan coordinates.')
        if coordinate=='corrected' and ('points' in data or data.get('require_camera') is False):raise ValueError('Corrected positioning requires camera tracking and a single target. Timeline coordinates remain encoder degrees.')
        timeline=PanTimeline(data['points'],data.get('duration')) if 'points' in data else None
        target, speed, easing=data.get('target'),data.get('speed'),data.get('easing')
        if timeline:target=timeline.points[-1]['pan'];easing='smooth'
        if type(target) not in (int,float) or not math.isfinite(target) or not -180<=target<=180:
            raise ValueError('Target pan must be a finite encoder angle between -180° and +180°.')
        if type(speed) is not int or not 5<=speed<=50:
            raise ValueError('Speed limit must be a whole raw control value from 5 to 50.')
        if easing not in ('linear','smooth'):
            raise ValueError('Choose Linear or Smooth easing.')
        return cls(wrap_angle(target),speed,easing,timeline,data.get("require_camera",True) is not False,coordinate,profile)

    def duration(self, distance):
        # Planning estimate only. Actual position always comes from the encoder.
        factor=1.5 if self.easing=='smooth' else 1
        duration=max(.6,abs(distance)/(.05*self.speed)*factor)
        if duration>7:
            raise ValueError('This target is too far for the selected speed within the 10-second limit. Increase speed or choose a closer target.')
        return duration


class PanServo:
    """Moving position reference with feedforward, feedback and output limiting."""
    def __init__(self, start, target, speed, easing):
        self.start=start
        self.target=start+angle_delta(target,start)
        if abs(self.target-start)>10:
            raise ValueError('Choose a target within 10° of the current pan angle. Use Current angle, then adjust it by a few degrees.')
        self.speed=speed
        self.easing=easing
        self.duration=PositionRequest(target,speed,easing).duration(self.target-start)
        self.integral=0.
        self.output=0.
        self.rate=0.
        self.previous=start
        self.position=start
        self.previous_time=0.

    def step(self, raw_angle, elapsed, planned=None):
        dt=max(.001,elapsed-self.previous_time)
        increment=angle_delta(raw_angle,self.previous)
        if abs(increment)>5:
            raise RuntimeError('Encoder jumped more than 5° between samples. Motion stopped; read the current angle and retry with a smaller move.')
        self.position+=increment
        self.previous=raw_angle
        self.rate=.65*self.rate+.35*increment/dt
        self.previous_time=elapsed
        u=min(1,max(0,elapsed/self.duration))
        progress=3*u*u-2*u*u*u if self.easing=='smooth' else u
        derivative=6*u*(1-u) if self.easing=='smooth' else 1
        if u>=1:derivative=0
        reference=self.start+(self.target-self.start)*progress
        feedforward=(self.target-self.start)/self.duration*derivative/.05
        if planned is not None:
            reference,reference_rate=planned[:2]
            feedforward=reference_rate/.05
        tracking_error=reference-self.position
        final_error=self.target-self.position
        if abs(final_error)<=.25 and u>=1:
            desired=0.
            self.integral=0.
        else:
            self.integral=max(-12,min(12,self.integral+4*tracking_error*dt))
            desired=-(feedforward+16*tracking_error+self.integral-8*self.rate)
            if u>=1 and abs(final_error)>.25 and abs(self.rate)<.5 and desired*final_error<0:
                desired=math.copysign(max(abs(desired),35),desired)
            desired=max(-self.speed,min(self.speed,desired))
        braking_target=planned[2] if planned is not None and len(planned)>2 else self.target
        remaining=braking_target-self.position
        desired,stop_distance,braking=PanBraking.constrain(desired,remaining,self.rate)
        if braking:self.integral=0.
        slew=(120 if self.easing=='smooth' else 400)*dt
        self.output=max(self.output-slew,min(self.output+slew,desired))
        # Deceleration may bypass the acceleration slew limit; otherwise an old
        # output can carry the holder past the braking boundary.
        if braking and abs(self.output)>abs(desired):self.output=desired
        if desired==0:self.output=0
        return dict(value=round(self.output),angle=self.position,error=final_error,
                    reference=reference,rate=self.rate,trajectory_complete=u>=1,
                    braking=braking,stop_distance=stop_distance,braking_target=braking_target)


def camera_angle(first, last):
    """Magnitude of relative 3D rotation, without assuming camera Y is pan."""
    if not first or not last:return None
    a,b=first.get('rotation'),last.get('rotation')
    if not a or not b:return None
    trace=sum(a[i][j]*b[i][j] for i in range(3) for j in range(3))
    return math.degrees(math.acos(max(-1,min(1,(trace-1)/2))))


class PanPositioner:
    MAX_SECONDS=10.
    TOLERANCE=.5

    def __init__(self, controller):
        self.c=controller
        self.identity=None
        self.sequence=-1
        self.seen=0.
        self.result=None
        self.require_camera=True
        self.mapping=None

    def now(self):return asyncio.get_running_loop().time()

    def guard(self):
        if self.c.stop_event.is_set():raise RuntimeError('Stopped by user or connection loss. Read the current angle before retrying.')
        if self.now()-self.seen>=self.c.HEARTBEAT_TIMEOUT:
            raise RuntimeError('Position heartbeat expired. Keep this controller tab active and retry.')
        observation=self.c.tracking_observation
        if self.require_camera and (not observation or not observation['pose'].get('valid') or self.now()-observation['time']>.6):
            raise RuntimeError('Camera tracking is missing, ambiguous, or stale. Face the marker toward the camera, start tracking, then retry. Your target is preserved.')

    async def read(self):
        self.guard()
        key=(0x84,None)
        future=asyncio.get_running_loop().create_future()
        self.c.read_waiters[key]=future
        try:
            await self.c.write(query('running_state'))
            reply=await asyncio.wait_for(future,.3)
            self.guard()
            value=reply.get('encoder_deg',{}).get('pan')
            if type(value) not in (int,float) or not math.isfinite(value) or not -180<=value<=180:
                raise RuntimeError('A valid pan encoder reading was not received. Read device diagnostics and reconnect before retrying.')
            if reply.get('overload_raw',0)!=0:
                raise RuntimeError('The gimbal reported motor overload. Stop, check the mount and balance, then reconnect before retrying.')
            if self.mapping:self.mapping.validate(reply)
            return value
        except asyncio.TimeoutError as exc:
            raise RuntimeError('Encoder feedback timed out. Motion stopped; reconnect the gimbal and read its angle before retrying.') from exc
        finally:
            self.c.read_waiters.pop(key,None)

    async def start(self,data):
        request=PositionRequest.parse(data)
        async with self.c.lock:
            if not self.c.connected or self.c.phase!='ready' or (self.c.motion and not self.c.motion.done()):
                raise ValueError('Connect and wait for Ready before positioning.')
            self.c.stop_event=asyncio.Event()
            self.seen=self.now()
            self.mapping=PanMap.load(request.map_profile) if request.coordinate=="corrected" else None
            if self.mapping:self.mapping.encoder(request.target)
            self.require_camera=request.require_camera
            self.guard()
            self.identity=secrets.token_urlsafe(24)
            self.sequence=-1
            self.c.error=None
            self.c.phase='positioning'
            self.result=dict(active=True,id=self.identity,status='preparing',target=request.target,speed=request.speed,easing=request.easing,message='Reading encoder and preparing Pan Follow.')
            self.c.motion=asyncio.create_task(self.run(request))

    async def heartbeat(self,data):
        if not self.identity and self.result and data.get('id')==self.result['id'] and self.result.get('active') is False:
            return
        if not self.identity or data.get('id')!=self.identity:
            raise ValueError('This positioning run has ended. Read the current angle and start another move.')
        seq=data.get('sequence')
        if type(seq) is not int or seq<=self.sequence:
            raise ValueError('Stale positioning heartbeat rejected.')
        self.guard()
        self.sequence=seq
        self.seen=self.now()

    def sample(self,**fields):
        self.result.update(fields)
        self.c.journal.add('position_sample',id=self.identity,**fields)

    async def run(self,request):
        c=self.c
        failure=None
        started=self.now()
        camera_start=None
        reached=False
        try:
            initial=await self.read()
            if self.mapping:
                self.result.update(coordinate='corrected',physical_target=request.target,physical_start=self.mapping.physical(initial),map_name=self.mapping.doc['name'])
                request=replace(request,target=self.mapping.encoder(request.target))
                self.result['target']=request.target
            distance=angle_delta(request.target,initial)
            if request.timeline and abs(angle_delta(request.timeline.points[0]["pan"],initial))>.5:
                raise ValueError("Move to the first keyframe before playback, or capture a new starting keyframe. Start must be within 0.5°.")
            # Validate the entire request before changing mode or commanding motion.
            PanServo(initial,request.target,request.speed,request.easing)
            camera_start=(c.tracking_observation or {}).get('pose')
            self.result.update(start_angle=initial,requested_delta=distance)
            self.result['timeline_points']=request.timeline.points if request.timeline else None
            c.journal.add('position_start',**self.result)
            c.restore_mode=await c.read_settings()
            self.guard()
            await c.write(c.mode_packet(c.restore_mode,0))
            actual=await c.read_settings()
            expected=bytearray(c.restore_mode);expected[14]=0
            if actual!=bytes(expected):raise RuntimeError('Pan Follow mode did not verify. The original mode will be restored.')
            c.mode=0
            # Observe mode-switch settling with zero velocity before planning.
            for _ in range(4):
                self.guard()
                await c.write(velocity(0))
                current=await self.read()
                if abs(angle_delta(current,initial))>3:
                    raise RuntimeError('Mode change moved more than 3°. Stopped; read the new angle and retry with the marker centered.')
                await asyncio.sleep(.06)
            servo=PanServo(current,request.target,request.speed,request.easing)
            if request.timeline:
                servo.duration=request.timeline.duration
                timeline_shift=initial-request.timeline.points[0]["angle"]-angle_delta(initial,request.timeline.points[0]["pan"])
            motion_start=self.now()
            stable_since=None
            while self.now()-motion_start<(request.timeline.duration+3 if request.timeline else self.MAX_SECONDS):
                current=await self.read()
                elapsed=self.now()-motion_start
                planned=None
                if request.timeline:
                    ref,rate=request.timeline.at(elapsed);planned=(ref+timeline_shift,rate,request.timeline.braking_target(elapsed)+timeline_shift)
                step=servo.step(current,elapsed,planned)
                if abs(angle_delta(current,initial))>13:
                    raise RuntimeError('Travel exceeded the 13° guard. Stopped; choose a closer target after reading the current angle.')
                await c.write(velocity(step['value']))
                self.sample(status='moving',elapsed=elapsed,current_angle=current,**step)
                if step['trajectory_complete'] and abs(step['error'])<=.25 and abs(step['rate'])<.45 and step['value']==0:
                    stable_since=stable_since or self.now()
                    if self.now()-stable_since>=1.2:
                        reached=True
                        break
                else:stable_since=None
                await asyncio.sleep(.04)
            if not reached:
                self.result['message']='Time limit reached before settling. Final error will be measured after stopping.'
            self.result['status']='settling'
            # Keep Pan Follow: restoring All Lock shifts the settled pose.
            # Failures still restore the previous mode in the cleanup below.
            c.restore_mode=None
            self.result['finish_mode']='Pan Follow'
        except Exception as exc:
            failure=str(exc) or type(exc).__name__
        finally:
            c.phase='stopping'
            try:await c.zeros()
            except Exception as exc:
                c.connected=False
                failure=f'{failure or ""} Stop failed: {str(exc) or type(exc).__name__}. Disconnect and reconnect before retrying.'
            try:await c.restore_test_mode()
            except Exception as exc:
                c.connected=False
                failure=f'{failure or ""} Mode restore failed: {str(exc) or type(exc).__name__}. Disconnect and reconnect before retrying.'
            # Verification occurs after stop and mode restoration, not at crossing.
            readings=[]
            if not failure:
                try:
                    for _ in range(16):
                        readings.append(await self.read())
                        await asyncio.sleep(.1)
                except Exception as exc:failure=str(exc) or type(exc).__name__
            if readings:
                offsets=[angle_delta(x,request.target) for x in readings[-4:]]
                final_error=sum(offsets)/len(offsets)
                spread=max(offsets)-min(offsets)
                achieved=abs(final_error)<=self.TOLERANCE and spread<=.3+1e-8
                self.result.update(final_angle=wrap_angle(request.target+final_error),final_error=final_error,settle_spread=spread,
                    camera_rotation_deg=camera_angle(camera_start,(c.tracking_observation or {}).get('pose')),
                    encoder_displacement=angle_delta(wrap_angle(request.target+final_error),self.result['start_angle']))
                self.result.update(status='reached' if achieved else 'missed',
                    message=(f'Target reached: final error {final_error:+.2f}°.' if achieved else f'Outside tolerance: final error {final_error:+.2f}°, final variation {spread:.2f}°. Read current angle and retry with a shorter move. If motion stalls, try a speed limit of 40–50.'))
            if readings and not failure and self.mapping:
                physical_final=self.mapping.physical(self.result['final_angle'])
                physical_error=physical_final-self.result['physical_target']
                self.result.update(physical_final=physical_final,physical_error=physical_error)
                self.result['status']='reached' if abs(physical_error)<=self.TOLERANCE and spread<=.3+1e-8 else 'missed'
                self.result['message']=f"Corrected pan {physical_final:+.2f}°; mapped endpoint error {physical_error:+.2f}°. Camera measurement is the independent accuracy check."
            if failure:
                self.result.update(status='stopped',message=failure)
                c.error=failure
                c.log('error',failure)
            self.result['duration']=self.now()-started
            self.result['active']=False
            c.journal.add('position_result',**self.result)
            c.log('info',self.result.get('message','Positioning stopped.'))
            self.identity=None
            self.mapping=None  # Correction is scoped to this run, never later raw axis probes.
            c.phase='ready' if c.connected and c.restore_mode is None else 'error'
