"""Native camera acquisition, full pose worker, and independent matched previews."""
import collections
import json
import re
import struct
import subprocess
import threading
import time
import uuid
from pathlib import Path
import cv2
import numpy as np

BINARY=Path(__file__).parent/'tools/native-camera'

def cameras():
    if not BINARY.exists():raise ValueError('Native camera helper is missing. Run native/build.sh in the project folder, then click Refresh cameras.')
    p=subprocess.run([str(BINARY),'list'],capture_output=True,text=True,timeout=10)
    if p.returncode:raise ValueError('Cannot list native cameras. Reconnect the camera and retry Refresh cameras. '+p.stderr[-300:])
    rows=json.loads(p.stdout)
    for row in rows:
        m=re.search(r'VendorID_(\d+) ProductID_(\d+)',row['model'])
        if m:row['label']+=f' ({int(m[1]):04x}:{int(m[2]):04x})'
    return rows

def read_exact(pipe,n):
    parts=bytearray()
    while len(parts)<n:
        chunk=pipe.read(n-len(parts))
        if not chunk:return None
        parts.extend(chunk)
    return parts

class CaptureSession:
    def __init__(self,device,width,height,fps,vision,vision_lock,publish):
        self.id=uuid.uuid4().hex
        self.device=device;self.width=width;self.height=height;self.fps=fps
        self.camera='native:'+device['id'];self.vision=vision;self.vision_lock=vision_lock;self.publish=publish
        self.lock=threading.RLock();self.ended=threading.Event();self.latest=None;self.render=None
        self.tracking=False;self.save_frames=False;self.error=None;self.heartbeat=time.monotonic()
        self.started=time.monotonic();self.track_started=None;self.processed=0;self.valid=0;self.last_sequence=0
        self.timings=collections.deque(maxlen=240);self.capture_times=collections.deque(maxlen=240);self.pose_times=collections.deque(maxlen=240)
        self.results=collections.deque(maxlen=600);self.previews=collections.OrderedDict();self.preview_result=None
        self.proc=subprocess.Popen([str(BINARY),device['id'],str(width),str(height),str(fps)],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.threads=[threading.Thread(target=f,daemon=True) for f in (self.read,self.process,self.encode,self.watch)]
        for thread in self.threads:thread.start()

    def stop(self):
        self.ended.set();self.tracking=False
        if self.proc.poll() is None:
            self.proc.terminate()
            try:self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait()
        for thread in self.threads:
            if thread is not threading.current_thread():thread.join(timeout=3)
        self.publish({'valid':False,'message':'Native camera stopped.','capture_epoch_ms':time.time()*1000})

    def read(self):
        try:
            while not self.ended.is_set():
                raw=read_exact(self.proc.stdout,4)
                if raw is None:break
                n=struct.unpack('<I',raw)[0]
                if not 0<n<8192:raise ValueError('Invalid native frame header')
                meta=json.loads(read_exact(self.proc.stdout,n))
                w,h,stride=meta['width'],meta['height'],meta['stride']
                if not 0<w<=1920 or not 0<h<=1920 or not w<=stride<=16384:raise ValueError('Invalid native frame dimensions')
                raw=read_exact(self.proc.stdout,stride*h)
                if raw is None:break
                if (w,h)!=(self.width,self.height):continue  # startup format before device timing is applied
                frame=np.frombuffer(raw,np.uint8).reshape(h,stride)[:,:w].copy()
                with self.lock:
                    self.latest=(meta,frame);self.capture_times.append(meta['pts'])
                    if not self.tracking:self.render=(meta,frame,None)
            if not self.ended.is_set():
                self.error='Native camera disconnected or capture failed. Click Turn camera off, reconnect it, then Enable camera.'
        except Exception as exc:self.error=f'Native capture failed: {exc}. Turn camera off and enable it again.'
        finally:self.ended.set()

    def frame_data(self):
        with self.lock:item=self.latest
        if item is None or time.time()*1000-item[0]['capture_epoch_ms']>500:
            raise ValueError('No fresh native frame. Reconnect the camera, then turn camera off/on to retry. Saved views are preserved.')
        meta,frame=item
        return dict(_native_image=frame,camera=self.camera,capture_epoch_ms=meta['capture_epoch_ms'],video_frame={'sequence':meta['sequence'],'pts':meta['pts'],'clock':'native capture'})

    def process(self):
        while not self.ended.is_set():
            with self.lock:item=self.latest;enabled=self.tracking
            if not enabled or item is None or item[0]['sequence']==self.last_sequence:
                self.ended.wait(.001);continue
            meta,frame=item;self.last_sequence=meta['sequence'];start=time.perf_counter()
            try:
                with self.vision_lock:
                    if not self.tracking:continue
                    r=self.vision.track(dict(_native_image=frame,camera=self.camera,capture_epoch_ms=meta['capture_epoch_ms'],video_frame={'sequence':meta['sequence'],'pts':meta['pts'],'clock':'native capture'},save_frame=self.save_frames))
                r['sequence']=meta['sequence'];r['processed_epoch_ms']=time.time()*1000
                r['received_epoch_ms']=r['processed_epoch_ms']-(time.perf_counter()-start)*1000
                with self.lock:
                    if not self.tracking:continue
                    self.processed+=1;self.valid+=int(r['valid']);self.timings.append((time.perf_counter()-start)*1000)
                    self.pose_times.append(meta['pts']);self.results.append(r);self.render=(meta,frame,r)
                self.publish(r)
            except Exception as exc:
                with self.lock:self.error=str(exc);self.tracking=False
                self.publish({'valid':False,'message':str(exc),'capture_epoch_ms':meta['capture_epoch_ms']})

    def encode(self):
        last=0
        while not self.ended.wait(.001):
            with self.lock:item=self.render
            if item is None or item[0]['sequence']==last:continue
            meta,frame,result=item;last=meta['sequence']
            jpg=cv2.imencode('.jpg',cv2.resize(frame,(960,round(960*frame.shape[0]/frame.shape[1]))),[cv2.IMWRITE_JPEG_QUALITY,85])[1].tobytes()
            with self.lock:
                self.previews[last]=jpg
                while len(self.previews)>12:self.previews.popitem(last=False)
                self.preview_result={'sequence':last,'pose':result,'capture_epoch_ms':meta['capture_epoch_ms']}

    def watch(self):
        while not self.ended.wait(.5):
            if time.monotonic()-self.heartbeat>10:
                self.error='Native camera released because its page stopped responding. Click Enable camera to reconnect.';break
            with self.lock:item=self.latest
            if (item and time.time()*1000-item[0]['capture_epoch_ms']>2000) or (not item and time.monotonic()-self.started>15):
                self.error='Native capture stalled. Reconnect the webcam and click Enable camera to retry.';break
        self.stop()

    def snapshot(self,after=0):
        def rate(times):return (len(times)-1)/(times[-1]-times[0]) if len(times)>1 and times[-1]>times[0] else 0
        with self.lock:
            self.heartbeat=time.monotonic()
            meta=self.latest[0] if self.latest else {}
            return dict(session=self.id,active=not self.ended.is_set(),tracking=self.tracking,camera=self.camera,label=self.device['label'],width=self.width,height=self.height,requested_fps=self.fps,
                capture_fps=rate(self.capture_times),pose_fps=rate(self.pose_times),processed=self.processed,valid=self.valid,
                processing_ms=float(np.mean(self.timings)) if self.timings else 0,capture_drops=meta.get('drops',0),sequence=meta.get('sequence',0),
                frame_age_ms=time.time()*1000-meta['capture_epoch_ms'] if meta else None,error=self.error,
                results=[r for r in self.results if r['sequence']>after],preview=self.preview_result)

class NativeCapture:
    def __init__(self,vision,vision_lock,publish):
        self.vision=vision;self.vision_lock=vision_lock;self.publish=publish;self.session=None;self.lock=threading.RLock()
    def stop(self):
        with self.lock:
            if self.session:self.session.stop()
            self.session=None
    def request(self,action,data):
        with self.lock:
            if action=='start':
                devices=cameras();device=next((d for d in devices if d['id']==data.get('device')),None)
                width,height,fps=data.get('width'),data.get('height'),data.get('fps')
                if device is None or (width,height) not in [(1920,1080),(1280,720),(640,480)] or fps not in (30,60):raise ValueError('Choose an available camera, resolution and FPS.')
                if not any(m['width']==width and m['height']==height and m['max_fps']>=fps-.1 for m in device['modes']):raise ValueError('This camera does not advertise that mode. Choose a lower resolution or FPS.')
                self.stop()
                with self.vision_lock:info=self.vision.select_profile({'camera':'native:'+device['id'],'size':[width,height]})
                self.session=CaptureSession(device,width,height,fps,self.vision,self.vision_lock,self.publish)
                return dict(**self.session.snapshot(),vision=info)
            if action=='stop':self.stop();return {'active':False}
            s=self.session
            if s is None or s.ended.is_set():raise ValueError('Enable the native camera first.')
            if action=='recording':
                s.save_frames=data.get('save_frame') is True;return s.snapshot()
            if action=='tracking':
                with self.vision_lock:
                    if data.get('enabled') and not self.vision.calibration:raise ValueError('Capture calibration views for this native camera, then Solve calibration before tracking.')
                    with s.lock:
                        s.tracking=bool(data.get('enabled'));s.save_frames=data.get('save_frame') is True;s.error=None;s.results.clear();s.pose_times.clear();s.timings.clear();s.processed=s.valid=0
                if not s.tracking:self.publish({'valid':False,'message':'Tracking stopped.','capture_epoch_ms':time.time()*1000})
                return s.snapshot()
            raise ValueError('Unknown native camera operation')
    def snapshot(self,after=0,session=None):
        with self.lock:
            if self.session and session!=self.session.id:return {'active':False,'error':'Camera changed in another tab. Enable camera here to reconnect.','results':[]}
            return self.session.snapshot(after) if self.session else {'active':False,'results':[]}
    def preview(self,sequence,session=None):
        with self.lock:
            if self.session and self.session.id==session:
                with self.session.lock:return self.session.previews.get(sequence)
    def preview_packet(self,after,session):
        # One immutable packet pairs the JPEG with the pose from that exact frame.
        with self.lock:
            s=self.session
            if not s or s.id!=session:return None
            with s.lock:
                descriptor=s.preview_result
                if not descriptor or descriptor['sequence']<=after:return None
                jpg=s.previews.get(descriptor['sequence'])
                if jpg is None:return None
                header=json.dumps(descriptor,separators=(',',':')).encode()
                return struct.pack('<I',len(header))+header+jpg
    def frame_data(self):
        with self.lock:
            if not self.session:raise ValueError('Enable native camera before capturing a board view.')
            return self.session.frame_data()
