"""Explicit live-base transport boundary; planner simulation never calls this."""
from collections import deque
import time
import re

class BaseRemote:
    def __init__(self, bridge):
        self.bridge = bridge
        self.hold = None
        self.closed = deque(maxlen=512)
        self.counter = 0

    def end(self, gesture=None, smooth=False):
        if gesture and gesture not in self.closed:
            self.closed.append(gesture)
        if self.hold and (gesture is None or gesture == self.hold['gesture']):
            old, self.hold = self.hold, None
            self.closed.append(old['gesture'])
            if self.bridge.port:
                command="BRELEASE" if smooth and old.get("smooth") else "BEND"
                self.bridge._write(f"{command} {old['arm']} {old['id']}")

    def watchdog(self):
        if self.hold and time.monotonic()-self.hold['updated'] >= .3:
            self.end()
            self.bridge.event('Base hold expired; release and press again.')

    def action(self, data):
        b=self.bridge
        with b.lock:
            kind=data.get('kind')
            gesture=data.get('gesture')
            if kind=='stop':
                self.end(); b._write('STOP'); return
            if kind=='end':
                if not isinstance(gesture,str) or not re.fullmatch(r'[a-zA-Z0-9-]{1,64}',gesture):
                    raise ValueError('Invalid base hold. Release and try again.')
                self.end(gesture, smooth=data.get("smooth") is True); return
            now=time.monotonic()
            if b.usb!='connected' or b.board.get('firmware')!='base-remote-v1' or now-b.updated>.5:
                self.end();raise ValueError('Connect the rig with base remote firmware and wait for fresh status.')
            if b.board.get('teach_active'):
                self.end();raise ValueError('On-rig teaching owns motion. Use Stop to cancel it before remote driving.')
            if kind=='enable':
                if not b.board.get('on_screen_enable'):
                    raise ValueError('Upload the updated firmware over USB to enable driving from the app.')
                if not b.board.get('status_fresh') or now-b.browser_seen>1:
                    raise ValueError('Reconnect the rig and wait for healthy encoder feedback.')
                if type(data.get('enable_id')) is not int or data['enable_id']!=b.board.get('enable_id'):
                    raise ValueError('Stop state changed. Click Enable driving again.')
                if not b.board.get('armed'):
                    b._write(f"BENABLE {data['enable_id']}")
                return
            if kind=='configure':
                if any(type(data.get(k)) is not bool for k in ('left','right','confirmed')):
                    raise ValueError('Choose both wheel directions and confirm only after testing them.')
                self.end();b._write("STOP")
                b._write(f"BCONFIG {int(data['left'])} {int(data['right'])} {int(data['confirmed'])}")
                b.event('Base direction configuration requested; confirmed='+str(data['confirmed']))
                return
            if not b.board.get('armed') or not b.board.get('status_fresh') or now-b.browser_seen>1:
                self.end();raise ValueError('Release controls. Waiting for connected, healthy rig feedback.')
            if not isinstance(gesture,str) or not re.fullmatch(r'[a-zA-Z0-9-]{1,64}',gesture) or gesture in self.closed:
                raise ValueError('This hold ended. Release and press again.')
            if kind=='start':
                mode=data.get('mode')
                if data.get('arm_id')!=b.board.get('arm_id'):
                    raise ValueError('Arm state changed. Release and press again.')
                if mode not in ('drive','left','right') or self.hold:
                    raise ValueError('Release the previous control before starting another hold.')
                if mode=='drive' and not b.board.get('calibrated'):
                    raise ValueError('Complete both wheel-direction checks before driving.')
                smoothing = mode=='drive' and b.board.get('rc_smoothing') and 'start_ms' in data
                suffix = ''
                if smoothing:
                    start, release, speed = (data.get(k) for k in ('start_ms','release_ms','speed'))
                    if not all(type(v) is int for v in (start,release,speed)) or not (0<=start<=2000 and 0<=release<=2000 and 25<=speed<=10000):
                        raise ValueError('Choose ramp times from 0 to 2 seconds and a speed from 25 to 10000 steps/s.')
                    suffix=f' {start} {release} {speed}'
                self.counter=max(self.counter,int(b.board.get('hold_id',0)))+1
                if self.counter>=2**31:raise ValueError('Restart the bridge before another hold.')
                self.hold=dict(gesture=gesture,id=self.counter,arm=b.board['arm_id'],sequence=0,updated=now,mode=mode,smooth=smoothing)
                b._write(f"BSTART {self.hold['arm']} {self.counter} {dict(drive=1,left=2,right=3)[mode]}{suffix}")
                b.event('Base '+mode+' hold started.')
                return
            h=self.hold
            if kind!='update' or not h or h['gesture']!=gesture:
                raise ValueError('Base hold is no longer active. Release and try again.')
            seq,left,right=data.get('sequence'),data.get('left'),data.get('right')
            if now-h['updated']>=.3 or h['arm']!=b.board.get('arm_id'):
                self.end();raise ValueError('Base hold expired. Release and press again.')
            if type(seq) is not int or seq<=h['sequence']:
                raise ValueError('Out-of-order control update ignored.')
            limit=b.board.get('max_step_rate',200)
            limit=min(limit,10000) if type(limit) is int and limit>0 else 200
            valid=all(type(v) is int and abs(v)<=limit for v in (left,right))
            valid=valid and (h['mode']!='left' or (right==0 and abs(left)<=100)) and (h['mode']!='right' or (left==0 and abs(right)<=100))
            if not valid:
                self.end();raise ValueError('Speed exceeds the connected firmware limit. Release and lower the speed.')
            h['sequence']=seq;h['updated']=now
            b._write(f"B {h['arm']} {h['id']} {seq} {left} {right}")
