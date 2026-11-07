"""Bounded sweeps. A plateau is evidence of command saturation, not a hard stop."""
import asyncio
import math
import secrets
from collections import deque
from gimbal_motion import velocity
from pan_position import angle_delta

AXES = ('pan', 'tilt', 'roll')

def encoders(state):
    values = state.get('encoder_deg', {})
    if any(type(values.get(a)) not in (int, float) or not math.isfinite(values[a]) or not -180 <= values[a] <= (180 if a == 'pan' else 360) for a in AXES):
        raise RuntimeError('Invalid encoder feedback. Reconnect and read diagnostics before retrying.')
    return {a: values[a] for a in AXES}

class Travel:
    def __init__(self, start):
        self.previous = start
        self.total = {a: 0. for a in AXES}
        self.history = deque()

    def sample(self, now, current):
        changes = {a: angle_delta(current[a], self.previous[a]) for a in AXES}
        if any(abs(v) > 5 for v in changes.values()):
            raise RuntimeError('Encoder jumped more than 5°. Sweep stopped; read the pose before retrying.')
        self.total = {a: self.total[a] + changes[a] for a in AXES}
        self.previous = current
        self.history.append((now, dict(self.total)))
        while len(self.history) > 1 and self.history[1][0] < now - 1:
            self.history.popleft()
        if max(abs(v) for v in self.total.values()) >= 60:
            return '60° travel budget reached'
        if len(self.history) > 2 and now - self.history[0][0] >= .9:
            if all(max(v[a] for _, v in self.history) - min(v[a] for _, v in self.history) < .3 for a in AXES):
                return 'Motion plateau detected'
        return None

def camera_guard(p):
    o = p.c.tracking_observation
    if not o or p.now() - o['time'] > .8:
        raise RuntimeError('Camera frames stopped. Restart camera tracking before another sweep.')

async def start_survey(p, data):
    axis, speed, duration = data.get('axis'), data.get('speed'), data.get('duration')
    if axis not in AXES or type(speed) is not int or not 10 <= abs(speed) <= 50:
        raise ValueError('Choose an axis and a raw speed from ±10 to ±50.')
    if type(duration) not in (int, float) or not math.isfinite(duration) or not 1 <= duration <= 30:
        raise ValueError('Choose a sweep duration from 1 to 30 seconds.')
    c = p.c
    async with c.lock:
        if not c.connected or c.phase != 'ready' or c.motion and not c.motion.done():
            raise ValueError('Connect and wait for Ready before sweeping.')
        camera_guard(p)
        c.stop_event = asyncio.Event()
        p.seen = p.now()
        p.require_camera = False
        p.identity = secrets.token_urlsafe(24)
        p.sequence = -1
        c.error = None
        c.phase = 'positioning'
        p.result = dict(active=True, id=p.identity, kind='range_survey', status='preparing', message='Reading the sweep starting pose.')
        c.motion = asyncio.create_task(run_survey(p, axis, speed, duration))

async def run_survey(p, axis, speed, duration):
    c = p.c
    failure = None
    start = None
    travel = None
    reason = 'Time budget reached'
    began = p.now()
    try:
        await p.read()
        start = encoders(c.telemetry['84'])
        travel = Travel(start)
        c.journal.add('range_survey_start', id=p.identity, axis=axis, speed=speed, duration=duration, encoder=start)
        deadline = p.now() + duration
        while p.now() < deadline:
            p.guard()
            camera_guard(p)
            await c.write(velocity(**{a: speed if a == axis else 0 for a in AXES}))
            await p.read()
            camera_guard(p)
            current = encoders(c.telemetry['84'])
            result = travel.sample(p.now(), current)
            p.result.update(status='moving', message=f'{axis.title()} sweep {speed:+d}. Travel {max(abs(v) for v in travel.total.values()):.1f}°.', encoder_delta=travel.total)
            c.journal.add('range_survey_sample', id=p.identity, elapsed=p.now()-began, encoder=current, travel=travel.total, gyro=c.telemetry['84'].get('gyro_deg'))
            if result:
                reason = result
                break
            await asyncio.sleep(.04)
    except Exception as exc:
        failure = str(exc) or type(exc).__name__
        reason = 'Aborted by safety guard or transport failure'
    finally:
        c.phase = 'stopping'
        try:
            await c.zeros()
        except Exception as exc:
            c.connected = False
            failure = ((failure + ' ') if failure else '') + f'Stop delivery failed: {str(exc) or type(exc).__name__}'
            reason = 'Stop delivery incomplete'
        if not failure:
            try:
                for _ in range(8):
                    await p.read()
                    await asyncio.sleep(.1)
            except Exception as exc:
                failure = str(exc) or type(exc).__name__
        end = c.telemetry.get('84', {}).get('encoder_deg')
        result = dict(axis=axis, speed=speed, duration=duration, encoder_start=start, encoder_end=end, encoder_delta=travel.total if travel else None, reason=reason)
        message = failure or f'{reason}. Stopped. A plateau does not establish a mechanical endpoint.'
        p.result.update(result, active=False, status='stopped' if failure else 'complete', message=message)
        c.journal.add('range_survey_result', id=p.identity, **result, error=failure)
        c.log('error' if failure else 'info', message, survey=result)
        c.error = failure
        p.identity = None
        c.phase = 'ready' if c.connected else 'disconnected'
