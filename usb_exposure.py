"""Allowlisted UVC exposure operations on the explicitly selected USB camera."""
import re, subprocess, threading, json
from pathlib import Path
class USBExposure:
    controls=('auto-exposure-mode','auto-exposure-priority','exposure-time-abs')
    def __init__(self):self.lock=threading.Lock();self.original={}
    def run(self,args):
        p=subprocess.run([str(Path(__file__).parent/'tools/uvc-util'),*args],capture_output=True,text=True,timeout=8)
        if p.returncode or p.stderr.strip():raise ValueError('USB exposure request failed. Stop other camera apps, reconnect the webcam, then click Read USB settings. '+p.stderr.strip()[:200])
        return p.stdout
    def target(self,label):
        m=re.search(r'\(([0-9a-fA-F]{4}):([0-9a-fA-F]{4})\)$',str(label))
        if not m:raise ValueError('This camera has no identifiable USB address. Select a physical USB webcam, enable it, then Read USB settings.')
        vid,pid=m.groups();key=f'0x{vid.lower()}:0x{pid.lower()}'
        lines=[l for l in self.run(['-d']).splitlines() if key in l.lower()]
        if len(lines)!=1:raise ValueError('USB camera is missing or its address is shared by multiple cameras. Connect only one of this model, refresh cameras, and retry.')
        return key
    def read(self,key):
        values={c:int(self.run(['-V',key,'-o',c]).strip()) for c in self.controls}
        info=self.run(['-V',key,'-S','exposure-time-abs'])
        bounds={k:int(re.search(r'\b'+k+r': (\d+)',info)[1]) for k in ['minimum','maximum','step-size']}
        return dict(values=values,minimum_ms=bounds['minimum']/10,maximum_ms=bounds['maximum']/10,step_ms=bounds['step-size']/10)
    def write(self,key,values):
        for control in self.controls:self.run(['-V',key,'-s',f'{control}={values[control]}'])
    def request(self,action,data):
        with self.lock:
            key=self.target(data.get('camera_label'))
            before=self.read(key)
            if key not in self.original:
                self.original[key]=before['values'].copy()
                folder=Path('runs/usb-exposure');folder.mkdir(parents=True,exist_ok=True)
                import time
                (folder/f'{time.time_ns()}.json').write_text(json.dumps(dict(device=key,values=self.original[key]),indent=2))
            if action=='read':return dict(device=key,**before)
            if action not in ['apply','restore']:raise ValueError('Unknown exposure action')
            values=before['values'].copy()
            if action=='restore':values=self.original[key].copy()
            else:
                if data.get('mode') not in ['manual','auto']:raise ValueError('Choose Manual or Auto exposure.')
                values['auto-exposure-mode']=1 if data['mode']=='manual' else 8
                if data['mode']=='manual':
                    ms=float(data.get('milliseconds',0));units=round(ms*10)
                    if not before['minimum_ms']<=ms<=before['maximum_ms'] or abs(units/10-ms)>1e-6 or (units-round(before['minimum_ms']*10))%round(before['step_ms']*10):raise ValueError('Exposure is outside the camera range or step. Use the range shown below the exposure field.')
                    values['exposure-time-abs']=units
                    values['auto-exposure-priority']=0
            try:
                # Set shutter in manual mode first, including when restoring auto.
                self.run(['-V',key,'-s','auto-exposure-mode=1'])
                self.run(['-V',key,'-s',f"exposure-time-abs={values['exposure-time-abs']}"])
                self.run(['-V',key,'-s',f"auto-exposure-priority={values['auto-exposure-priority']}"])
                self.run(['-V',key,'-s',f"auto-exposure-mode={values['auto-exposure-mode']}"])
                after=self.read(key)
                if after['values']['auto-exposure-mode']!=values['auto-exposure-mode'] or (values['auto-exposure-mode']==1 and after['values']['exposure-time-abs']!=values['exposure-time-abs']):raise ValueError('Camera did not retain requested exposure.')
            except Exception as exc:
                try:
                    self.run(['-V',key,'-s','auto-exposure-mode=1'])
                    self.run(['-V',key,'-s',f"exposure-time-abs={before['values']['exposure-time-abs']}"])
                    self.write(key,before['values'])
                except Exception:raise ValueError('Exposure update and restoration failed. Reconnect the camera and click Read USB settings before retrying.') from exc
                raise ValueError('Exposure update failed; previous settings restored. Click Read USB settings and retry.') from exc
            return dict(device=key,**after)
