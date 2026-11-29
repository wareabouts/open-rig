"""Stationary fault injection for builds compiled with BASE_FAULT_TEST only.
The production build has no injection commands. Motor power must be disconnected.
"""
import argparse,json,pathlib,sys,time
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from rig_network import RigSocket
p=argparse.ArgumentParser();p.add_argument('--motor-power-disconnected',action='store_true',required=True);p.add_argument('--output',default='runs/base-sensor-recovery.jsonl');a=p.parse_args()
net=RigSocket('192.168.50.197','181f5d76efd0');net.sock.settimeout(.02)
frames=[];sequence=0;nonce=hold=None;lastBeat=lastUpdate=0;stopped=False;maxGap=0;lastFrame=0

def read_until(predicate,timeout=5):
 global sequence,lastBeat,lastUpdate,maxGap,lastFrame,stopped
 end=time.monotonic()+timeout
 while time.monotonic()<end:
  now=time.monotonic()
  if now-lastBeat>=.2:net.write(b'HEARTBEAT\n');lastBeat=now
  if nonce and not stopped and now-lastUpdate>=.075:
   sequence+=1;net.write(f'B {nonce} {hold} {sequence} 0 0\n'.encode());lastUpdate=now
  raw=net.read(4096)
  if raw:
   r=json.loads(raw);received=time.monotonic();r['host_received_s']=received;frames.append(r)
   if lastFrame:maxGap=max(maxGap,received-lastFrame)
   lastFrame=received
   assert not r['moving'],'Fault tests never request motion'
   if nonce and r['stop_count']>stops:stopped=True
   if predicate(r):return r
 raise AssertionError('Expected injected fault/recovery did not arrive')
try:
 r=read_until(lambda r:r['armed'] and r['status_fresh']);stops=r['stop_count'];nonce=r['arm_id'];hold=r['hold_id']+1
 errors=r['encoder_errors'][0]
 net.write(f'BSTART {nonce} {hold} 1\n'.encode())
 read_until(lambda r:r['hold_id']==hold)
 net.write(b'TEST_ENCODER_GAP\n')
 r=read_until(lambda r:r['encoder_errors'][0]>errors)
 assert r['stop_count']==stops and r['arm_id']==nonce and r['armed'] and r['status_fresh'],r
 r=read_until(lambda r:r['encoder_sample_ok'])
 assert not r['position_continuous'] and r['stop_count']==stops
 print('PASS: missed read recovers without cancelling the hold; counts marked uncertain',flush=True)
 net.write(b'TEST_I2C_STALL\n')
 r=read_until(lambda r:r['stop_count']>stops)
 assert '500 ms' in r['last_stop'] and not r['status_fresh'] and r['io_phase']==1,r
 assert r['encoder_age_ms'][0]>=500
 print('PASS: stalled I2C worker leaves Wi-Fi responsive; sustained stale feedback stops the hold',flush=True)
 r=read_until(lambda r:r['status_fresh'] and r['armed'])
 assert maxGap<.5,f'Telemetry stalled for {maxGap:.3f}s'
 print('PASS: sensor worker recovered; maximum telemetry gap',round(maxGap,3),'s',flush=True)
finally:
 try:net.write(b'STOP\n')
 finally:
  net.close();pathlib.Path(a.output).write_text(''.join(json.dumps(r)+'\n' for r in frames))
