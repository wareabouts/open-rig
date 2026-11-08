"""Measurement/teaching authority. No motor command or recall implementation.
Only the serial/network reader may feed hardware samples; demo data has a separate session.
"""
from collections import deque
import copy
import json
import math
from pathlib import Path
import threading
import time
import uuid

DEFAULT_CALIBRATION = dict(leftMetresPerCount=math.pi*.08/4096, rightMetresPerCount=math.pi*.08/4096,
                           leftSign=1, rightSign=1, track=.6, offset=.22, maxWheelSpeed=.5, measured=False)

def calibration(value):
    if not isinstance(value,dict): raise ValueError('Enter a calibration profile.')
    result={}
    bounds={'leftMetresPerCount':(1e-7,.01),'rightMetresPerCount':(1e-7,.01),'track':(.05,3),'offset':(0,2),'maxWheelSpeed':(.01,3)}
    for key,(lo,hi) in bounds.items():
        v=value.get(key)
        if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ValueError(f'Check {key}: expected {lo}–{hi}.')
        result[key]=v
    for key in ('leftSign','rightSign'):
        if type(value.get(key)) is not int or value[key] not in (-1,1):raise ValueError('Encoder direction signs must be +1 or -1.')
        result[key]=value[key]
    result['measured']=value.get('measured') is True
    result['rigId']=str(value.get('rigId',''))[:80]
    if result['maxWheelSpeed']*.2>=2048*min(result['leftMetresPerCount'],result['rightMetresPerCount']):raise ValueError('Lower wheel speed: encoder travel must stay below half a revolution during a 200 ms sample gap.')
    result['id']=str(uuid.uuid4())
    return result

def validate_frame(f):
    if not isinstance(f,dict) or f.get('telemetry')!=1 or not isinstance(f.get('bootId'),str) or not 1<=len(f['bootId'])<=80:raise ValueError('Unsupported telemetry frame.')
    for key in ('sequence','uptimeMs'):
        if type(f.get(key)) is not int or not 0<=f[key]<=2**53-1:raise ValueError('Invalid telemetry clock or sequence.')
    if not isinstance(f.get('wheels'),dict):raise ValueError('Missing wheel readings.')
    for side in ('left','right'):
        w=f['wheels'].get(side)
        if not isinstance(w,dict) or type(w.get('valid')) is not bool:raise ValueError('Missing wheel health.')
        if w['valid'] and (type(w.get('count')) is not int or abs(w['count'])>2**52 or type(w.get('epoch')) is not int or type(w.get('ageMs')) is not int or not 0<=w['ageMs']<=1500):raise ValueError('Invalid wheel sample.')
    g=f.get('gimbal')
    if not isinstance(g,dict) or type(g.get('valid')) is not bool:raise ValueError('Missing gimbal health.')
    if g['valid']:
        if type(g.get('ageMs')) is not int or not 0<=g['ageMs']<=1500:raise ValueError('Invalid gimbal sample age.')
        for key in ('encoderTenths','gyroTenths'):
            if not isinstance(g.get(key),list) or len(g[key])!=3 or any(type(v) is not int or not -32768<=v<=32767 for v in g[key]):raise ValueError('Invalid raw gimbal readings.')
    return copy.deepcopy(f)

class MeasurementSession:
    def __init__(self,source,clock=time.monotonic):
        self.source=source;self.clock=clock;self.profile=calibration(DEFAULT_CALIBRATION)
        self.frame=None;self.received=0;self.reference=None;self.reason='Establish a reference after fresh feedback arrives.'
        self.pose={'x':0.,'y':0.,'heading':0.};self.history=deque(maxlen=40);self.last_capture=None;self.last_event=None
    def invalidate(self,reason):
        self.reference=None;self.reason=reason;self.history.clear()
    def configure(self,profile):
        self.profile=calibration(profile);self.invalidate('Calibration changed. Establish a new reference with the rig stationary.')
    def ingest(self,frame):
        now=self.clock()
        try:f=validate_frame(frame)
        except ValueError as exc:
            self.invalidate(str(exc)+' Check firmware and reconnect.');raise
        previous=self.frame
        if not isinstance(f.get('rigId'),str) or not f['rigId']:raise ValueError('Missing rig identity.')
        if previous:
            if f['bootId']!=previous['bootId'] or f['rigId']!=previous['rigId']:self.invalidate('Rig restarted. Establish a new physical reference.')
            elif f['sequence']<=previous['sequence'] or f['uptimeMs']<=previous['uptimeMs']:
                self.invalidate('Out-of-order feedback. Reconnect and establish a new reference.');raise ValueError(self.reason)
            elif now-self.received>.5 or (f['uptimeMs']-previous['uptimeMs'])>500:self.invalidate('Feedback gap. Establish a new reference; travel during the gap is unknown.')
        self.frame=f;self.received=now
        health=self.health()
        if health:self.invalidate(health)
        elif previous and self.reference:
            if any(f['wheels'][s]['epoch']!=previous['wheels'][s]['epoch'] for s in ('left','right')):
                self.invalidate('Encoder continuity changed. Inspect the sensor and establish a new reference.')
            else:
                dt=(f['uptimeMs']-previous['uptimeMs'])/1000
                travel=[(f['wheels'][s]['count']-previous['wheels'][s]['count'])*self.profile[s+'MetresPerCount']*self.profile[s+'Sign'] for s in ('left','right')]
                if dt<=0 or max(map(abs,travel))/dt>self.profile['maxWheelSpeed']*1.5:
                    self.invalidate('Encoder jump exceeds the configured wheel speed. Inspect counts/calibration, then re-reference.')
                else:self.integrate(*travel)
        if not health:self.history.append((now,copy.deepcopy(f)))
    def health(self):
        f=self.frame
        if not f:return 'No telemetry. Connect updated firmware or start the demo.'
        if self.clock()-self.received>.5:return 'Feedback is stale. Reconnect; then establish a new reference.'
        if f.get('fault'):return 'Rig fault: '+str(f['fault'])[:160]+'. Inspect the rig before re-referencing.'
        for side in ('left','right'):
            if not f['wheels'][side]['valid'] or f['wheels'][side]['ageMs']+(self.clock()-self.received)*1000>250:return side.title()+' encoder unavailable or stale. Check magnet and wiring, then re-reference.'
        if not f['gimbal']['valid'] or f['gimbal']['ageMs']+(self.clock()-self.received)*1000>250:return 'Gimbal readings unavailable or stale. Connect the gimbal and wait for readback.'
        return None
    def stationary(self):
        if self.health():return False
        now=self.clock();window=[f for t,f in self.history if now-t<=1.2]
        times=[t for t,_ in self.history if now-t<=1.2]
        if len(window)<5 or times[-1]-times[0]<.7:return False
        for side in ('left','right'):
            values=[f['wheels'][side]['count'] for f in window]
            if (max(values)-min(values))*self.profile[side+'MetresPerCount']>.001:return False
        for axis in range(3):
            vals=[f['gimbal']['encoderTenths'][axis] for f in window]
            if any(abs((v-vals[0]+1800)%3600-1800)>2 for v in vals):return False
        return True
    def establish(self):
        issue=self.health()
        if issue:raise ValueError(issue)
        if not self.stationary():raise ValueError('Hold the rig and gimbal still for at least one second, then retry Reference.')
        if self.source=='hardware' and (not self.profile['measured'] or self.profile['rigId']!=self.frame['rigId']):raise ValueError('Save a measured calibration profile before establishing a physical reference.')
        self.reference={'id':str(uuid.uuid4()),'bootId':self.frame['bootId'],'calibrationId':self.profile['id']}
        self.pose={'x':0.,'y':0.,'heading':0.};self.reason='';return self.snapshot()
    def integrate(self,left,right):
        heading=math.radians(self.pose['heading']);turn=(left-right)/self.profile['track'];distance=(left+right)/2
        axleX=self.pose['x']+self.profile['offset']*math.sin(heading);axleY=self.pose['y']+self.profile['offset']*math.cos(heading)
        if abs(turn)<1e-10:axleX+=distance*math.sin(heading);axleY+=distance*math.cos(heading)
        else:axleX+=distance/turn*(math.cos(heading)-math.cos(heading+turn));axleY+=distance/turn*(math.sin(heading+turn)-math.sin(heading))
        heading+=turn;self.pose={'x':axleX-self.profile['offset']*math.sin(heading),'y':axleY-self.profile['offset']*math.cos(heading),'heading':math.degrees(heading)}
    def snapshot(self):
        issue=self.health()
        if issue and self.frame:self.invalidate(issue)
        stationary=self.stationary()
        reason=issue or (self.reason if not self.reference else None) or (None if stationary else 'Hold the rig and gimbal still for one second before capture.')
        return {'source':self.source,'state':'ready' if not reason else 'blocked','reason':reason,'reference':copy.deepcopy(self.reference),'stationary':stationary,'canCapture':not bool(reason),'ageMs':round((self.clock()-self.received)*1000) if self.frame else None,'calibration':copy.deepcopy(self.profile),'baseEstimate':copy.deepcopy(self.pose) if self.reference else None,'frame':copy.deepcopy(self.frame),'lastCapture':self.last_capture}
    def capture(self,name,trigger='web'):
        state=self.snapshot()
        if not state['canCapture']:raise ValueError(state['reason'])
        if not isinstance(name,str) or not name.strip() or len(name)>60:raise ValueError('Give this taught pose a name of 1–60 characters.')
        return {'id':str(uuid.uuid4()),'name':name.strip(),'source':self.source,'trigger':trigger,'capturedAt':time.time(),'reference':copy.deepcopy(self.reference),'calibration':copy.deepcopy(self.profile),'baseEstimate':copy.deepcopy(self.pose),'raw':copy.deepcopy(self.frame),'cameraOrientation':None,'recallEnabled':False}

class MeasurementService:
    def __init__(self,path=None,clock=time.monotonic):
        self.lock=threading.RLock();self.clock=clock;self.path=Path(path) if path else None
        self.sessions={s:MeasurementSession(s,clock) for s in ('hardware','simulation')};self.library=[];self.demo=None;self.demo_last=clock();self.error=''
        if self.path and self.path.exists():
            try:
                data=json.loads(self.path.read_text());self.library=data['poses']
                if not isinstance(self.library,list) or len(self.library)>256 or any(not isinstance(p,dict) or p.get('source') not in self.sessions for p in self.library):raise ValueError('Invalid pose library')
                for source,p in data.get('profiles',{}).items():
                    if source in self.sessions:self.sessions[source].configure(p)
            except (OSError,ValueError,KeyError,TypeError):self.library=[];self.error='Saved teaching library is invalid. Download the original file, or recover the previous save. Current data has not been overwritten.'
    def persist(self):
        if self.error:raise ValueError(self.error)
        if self.path:
            tmp=self.path.with_suffix('.tmp')
            try:
                self.path.parent.mkdir(parents=True,exist_ok=True)
                tmp.write_text(json.dumps({'version':1,'poses':self.library,'profiles':{s:v.profile for s,v in self.sessions.items()}},allow_nan=False))
                if self.path.exists():self.path.with_suffix('.backup.json').write_bytes(self.path.read_bytes())
                tmp.replace(self.path)
            except OSError as exc:raise ValueError('Could not save the teaching library. Check free disk space and write access to '+str(self.path.parent)+', then retry. The previous save is retained.') from exc
    def capture(self,source,name,trigger='web'):
        if len(self.library)>=256:raise ValueError('Teaching library has 256 poses. Export it before removing older poses.')
        pose=self.sessions[source].capture(name,trigger);self.library.append(pose)
        try:self.persist()
        except Exception:self.library.pop();raise
        self.sessions[source].last_capture={'ok':True,'name':pose['name'],'id':pose['id']};return pose
    def ingest(self,frame):
        with self.lock:
            s=self.sessions['hardware'];s.ingest(frame)
            event=frame.get('captureEvent')
            identity=(frame['bootId'],event)
            previous_event=s.last_event
            if type(event) is int and event>=0:s.last_event=identity
            if type(event) is int and event>0 and previous_event and previous_event[0]==frame['bootId'] and event>previous_event[1]:
                try:self.capture('hardware','Rig button '+str(event),'rig-button')
                except (ValueError,OSError) as exc:s.last_capture={'ok':False,'reason':str(exc)}
                s.last_capture['event']=event
                return {'event':event,'saved':s.last_capture['ok']}
            return None
    def disconnect(self):
        with self.lock:self.sessions['hardware'].invalidate('Connection closed. Reconnect and establish a new reference.');self.sessions['hardware'].frame=None
    def update_demo(self):
        if not self.demo:return
        now=self.clock();dt=min(.1,now-self.demo_last)
        if dt<.08:return
        self.demo_last=now;d=self.demo
        if d['freeze']:return
        d['sequence']+=1;d['uptimeMs']+=round(dt*1000)
        for s in ('left','right'):d[s]+=d['speed'][s]*dt
        d['pan']+=d['aimSpeed']*dt
        frame={'telemetry':1,'rigId':'demo-rig','bootId':d['bootId'],'sequence':d['sequence'],'uptimeMs':d['uptimeMs'],'wheels':{s:{'count':round(d[s]),'epoch':0,'valid':not(d['fault']==s),'ageMs':0} for s in ('left','right')},'gimbal':{'valid':True,'ageMs':0,'encoderTenths':[0,0,round(d['pan'])],'gyroTenths':[0,0,round(d['pan'])]}}
        self.sessions['simulation'].ingest(frame)
    def snapshot(self):
        with self.lock:
            self.update_demo();return {'sessions':{s:v.snapshot() for s,v in self.sessions.items()},'poses':copy.deepcopy(self.library),'storageError':self.error,'recallEnabled':False}
    def action(self,payload):
        with self.lock:
            self.update_demo()
            source=payload.get('source','simulation')
            if source not in self.sessions:raise ValueError('Choose hardware or simulation.')
            s=self.sessions[source];action=payload.get('action')
            if action=='demo':
                mode=payload.get('mode')
                if mode in ('start','reboot'):
                    self.demo={'bootId':str(uuid.uuid4()),'sequence':0,'uptimeMs':0,'left':0.,'right':0.,'pan':0.,'speed':{'left':0,'right':0},'aimSpeed':0,'freeze':False,'fault':None};self.demo_last=self.clock()-.1
                    self.sessions['simulation'].invalidate('Demo restarted. Establish a new simulated reference.')
                elif self.demo:
                    d=self.demo;d['speed']={'left':0,'right':0};d['aimSpeed']=0;d['freeze']=False;d['fault']=None
                    if mode=='forward':d['speed']={'left':1000,'right':1000}
                    elif mode=='turn':d['speed']={'left':500,'right':-500}
                    elif mode=='aim':d['aimSpeed']=100
                    elif mode=='freeze':d['freeze']=True
                    elif mode=='fault':d['fault']='left'
                    elif mode=='off':self.demo=None;s=self.sessions['simulation'];s.frame=None;s.invalidate('Demo stopped.')
                    elif mode!='stop':raise ValueError('Unknown demo action.')
                else:raise ValueError('Start the telemetry demo first.')
            elif action=='reference':s.establish()
            elif action=='invalidate':s.invalidate('Rig lifted, slipped or manually repositioned. Establish a new reference.')
            elif action=='calibrate':
                profile=copy.deepcopy(payload.get('profile'))
                if not isinstance(profile,dict):raise ValueError('Enter a calibration profile.')
                if source=='hardware' and profile.get('measured') and not s.frame:raise ValueError('Connect the rig before assigning measured calibration.')
                profile['rigId']=s.frame['rigId'] if s.frame else ''
                before=s.profile;s.configure(profile)
                try:self.persist()
                except Exception:s.profile=before;raise
            elif action=='capture':self.capture(source,payload.get('name'))
            elif action=='recover':
                backup=self.path.with_suffix('.backup.json') if self.path else None
                if not backup or not backup.exists():raise ValueError('No previous library save exists. Download the original file before repairing it.')
                recovered=MeasurementService(backup,self.clock)
                if recovered.error:raise ValueError('The recovery copy is also invalid. Download the original file for repair.')
                try:
                    if self.path.exists():self.path.with_suffix('.before-recovery.json').write_bytes(self.path.read_bytes())
                except OSError as exc:raise ValueError('Could not preserve the original library. Check disk space and directory write access, then retry recovery.') from exc
                old_library,old_error=self.library,self.error;self.library=recovered.library;self.error=''
                try:self.persist()
                except Exception:self.library,self.error=old_library,old_error;raise
                for session in self.sessions.values():session.invalidate('Library recovered. Establish a new reference before teaching.')
            elif action=='remove':
                before=self.library;self.library=[p for p in before if p['id']!=payload.get('id')]
                try:self.persist()
                except Exception:self.library=before;raise
            else:raise ValueError('Unsupported teaching action. Physical recall is not enabled.')
            return self.snapshot()
