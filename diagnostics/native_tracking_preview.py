"""60-second native capture/detection proof. Preview stays in RAM; no poses or motors."""
import json, struct, subprocess, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import cv2
import numpy as np
cv2.setNumThreads(1)
latest=None
preview=None
stats={'state':'Starting native capture','calibration':'Detector benchmark only; no pose measurements'}
lock=threading.Lock()
proc=subprocess.Popen(['/tmp/gimbal-native-stream'],stdout=subprocess.PIPE)
def exact(n):
 data=bytearray()
 while len(data)<n:
  chunk=proc.stdout.read(n-len(data))
  if not chunk:return None
  data.extend(chunk)
 return data

def ingest():
 global latest
 while True:
  h=exact(4)
  if h is None:break
  meta=json.loads(exact(struct.unpack('<I',h)[0]));raw=exact(meta['stride']*meta['height'])
  if raw is None:break
  frame=np.frombuffer(raw,np.uint8).reshape(meta['height'],meta['stride'])[:,:meta['width']].copy()
  with lock:latest=(meta,frame)
 proc.wait()
 with lock:stats['state']='Capture finished; camera released'

def detect():
 global preview
 detector=cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50),cv2.aruco.DetectorParameters())
 last=0;first=None;count=0;last_preview=0;timings=[]
 while proc.poll() is None:
  with lock:item=latest
  if item is None or item[0]['sequence']==last:time.sleep(.001);continue
  meta,frame=item;last=meta['sequence'];start=time.perf_counter()
  corners,ids,_=detector.detectMarkers(frame);timings.append((time.perf_counter()-start)*1000)
  if first is None:first=(meta['pts'],meta['sequence'],time.perf_counter())
  count+=1;elapsed=meta['pts']-first[0]
  with lock:
   stats.update(state='Native 1080p60 acquisition',capture_fps=round((last-first[1])/elapsed,2) if elapsed else 0,detection_fps=round((count-1)/elapsed,2) if elapsed else 0,detector_ms=round(float(np.mean(timings[-120:])),2),capture_drops=meta['drops'],marker_ids=[] if ids is None else ids.flatten().tolist(),processed=count,sequence=last)
  if time.monotonic()-last_preview>.1:
   img=cv2.cvtColor(frame,cv2.COLOR_GRAY2BGR)
   if ids is not None:cv2.aruco.drawDetectedMarkers(img,corners,ids)
   jpg=cv2.imencode('.jpg',cv2.resize(img,(960,540)),[cv2.IMWRITE_JPEG_QUALITY,80])[1].tobytes()
   with lock:preview=jpg
   last_preview=time.monotonic()
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_GET(self):
  if self.path=='/stats':
   with lock:body=json.dumps(stats).encode()
   mime='application/json'
  elif self.path.startswith('/preview'):
   with lock:body=preview or b''
   mime='image/jpeg'
  elif self.path=='/':
   body=b'''<!doctype html><title>Native tracking proof</title><style>body{font:17px system-ui;background:#172019;color:#eee;padding:24px}img{width:960px;max-width:100%}pre{white-space:pre-wrap}</style><h1>Native camera / independent preview</h1><p>1080p acquisition and marker detection run outside the browser. Preview updates up to 10 fps. No pose measurements or motor control.</p><img id="preview"><pre id="stats"></pre><script>async function tick(){document.getElementById('stats').textContent=JSON.stringify(await (await fetch('/stats')).json(),null,2);document.getElementById('preview').src='/preview?t='+Date.now();setTimeout(tick,100)}tick()</script>'''
   mime='text/html'
  else:self.send_error(404);return
  self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
server=ThreadingHTTPServer(('127.0.0.1',8767),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
reader=threading.Thread(target=ingest);worker=threading.Thread(target=detect)
try:
 reader.start();worker.start();reader.join();worker.join()
 print(json.dumps(stats),flush=True)
 # Retain the final diagnostic result briefly for UI inspection.
 time.sleep(20)
finally:
 if proc.poll() is None:proc.terminate();proc.wait()
 server.shutdown()
