"""Stationary full-rate command-stream test. Motor power MUST be disconnected.
Sends only zero-rate commands, at the app's normal 75 ms update cadence.
"""
import argparse,json,pathlib,sys,threading,time
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from rig_network import RigSocket
p=argparse.ArgumentParser();p.add_argument('--motor-power-disconnected',action='store_true',required=True);p.add_argument('--seconds',type=int,default=30);p.add_argument('--cycles',type=int,default=1);p.add_argument('--output',default='runs/base-stream-check.jsonl');a=p.parse_args()
net=RigSocket('192.168.50.197','181f5d76efd0');frames=[];done=threading.Event();worker=None;failures=[];timings=[];started=time.monotonic()
def read_until(predicate,seconds=5):
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  raw=net.read(4096)
  if raw:
   r=json.loads(raw);r['host_received_s']=time.monotonic()-started;frames.append(r)
   if predicate(r):return r
 raise AssertionError('Timed out waiting for status')
try:
 for cycle in range(a.cycles):
  done.clear()
  net.write(b'HEARTBEAT\n');r=read_until(lambda r:r.get('armed'))
  nonce=r['arm_id'];hold=r['hold_id']+1;stops=r['stop_count'];rejects=r['rejected_commands']
  net.write(f'BSTART {nonce} {hold} 1\n'.encode())
  def produce():
   sequence=0;heartbeat=0;next_update=time.monotonic()
   try:
    while not done.is_set():
     now=time.monotonic()
     if now>=heartbeat:net.write(b'HEARTBEAT\n');heartbeat=now+.2
     sequence+=1;sent=time.monotonic();net.write(f'B {nonce} {hold} {sequence} 0 0\n'.encode());timings.append({'cycle':cycle+1,'sequence':sequence,'sent_s':sent-started,'write_s':time.monotonic()-sent})
     next_update+=.075;done.wait(max(0,next_update-time.monotonic()))
   except Exception as exc:failures.append(str(exc))
  worker=threading.Thread(target=produce);worker.start();end=time.monotonic()+a.seconds
  while time.monotonic()<end:
   r=read_until(lambda r:True)
   assert not failures,failures
   assert r['armed'] and r['arm_id']==nonce and r['stop_count']==stops and r['rejected_commands']==rejects, {k:r.get(k) for k in ['uptime_ms','error','last_stop','stop_count','rejected_commands','arm_id']}
   assert not r['moving']
  done.set();worker.join(timeout=2)
  assert not worker.is_alive(),'Command sender stalled'
  assert not failures,failures
  stopped_at=time.monotonic();net.write(b'STOP\n')
  r=read_until(lambda r:r['stop_count']>stops and not r['armed'])
  latency=time.monotonic()-stopped_at
  print('Cycle',cycle+1,'Stop acknowledgement seconds:',round(latency,3), 'RSSI:',r.get('wifi_rssi_dbm'),'sleep:',r.get('wifi_sleep'),flush=True);assert latency<.5, f'Stop acknowledgement took {latency:.3f}s after command stream'
  print('PASS:',a.seconds,'seconds at 75 ms updates + 200 ms heartbeats; Stop acknowledged in',round(latency,3),'s')

finally:
 done.set()
 if worker:worker.join(timeout=2)
 try:net.write(b'STOP\n')
 except OSError:pass
 net.close();pathlib.Path(a.output+'.timing.json').write_text(json.dumps(timings));print('Max host send gap:',round(max((b['sent_s']-a['sent_s'] for a,b in zip(timings,timings[1:]) if a['cycle']==b['cycle']),default=0),4));pathlib.Path(a.output).write_text(''.join(json.dumps(r)+'\n' for r in frames));print('Diagnostics:',a.output)
