"""Opt-in stationary hardware regression. Disconnect battery/buck OUT+ first.
Uses paired Wi-Fi plus USB to inject inactive-UART noise. Never sends wheel rates.
"""
import argparse
import json
import pathlib
import sys
import time
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import serial
from rig_network import RigSocket

p=argparse.ArgumentParser()
p.add_argument('--usb',default='/dev/cu.usbserial-0001')
p.add_argument('--host',default='192.168.50.197')
p.add_argument('--id',default='181f5d76efd0')
p.add_argument('--motor-power-disconnected',action='store_true',required=True)
p.add_argument('--soak-seconds',type=int,default=45)
p.add_argument('--output',default='runs/connected-drive-check.jsonl')
a=p.parse_args()
frames=[];net=None
uart=serial.Serial(port=None,baudrate=115200,timeout=.2,write_timeout=2)
uart.dtr=False;uart.rts=False;uart.port=a.usb;uart.open()
def read_until(read,predicate,seconds=5,heartbeat=None):
 end=time.monotonic()+seconds;last=0
 while time.monotonic()<end:
  if heartbeat and time.monotonic()-last>.15:heartbeat();last=time.monotonic()
  try:r=json.loads(read())
  except (ValueError,UnicodeDecodeError):continue
  if r.get('build') not in ('connected-drive-v4','recorded-drive-v5','responsive-drive-v6','recovering-drive-v7'):continue
  frames.append(r)
  if predicate(r):return r
 raise AssertionError('Expected hardware status did not arrive; inspect saved diagnostic frames')
try:
 uart.write(b'HELLO\n')
 r=read_until(uart.readline,lambda r:r['oled_ok'] and r['status_fresh'])
 net=RigSocket(a.host,a.id)
 beat=lambda:net.write(b'HEARTBEAT\n')
 read=lambda:net.read(4096)
 r=read_until(read,lambda r:r['armed'],heartbeat=beat)
 assert not r['moving'] and r['calibrated']
 print('PASS: Wi-Fi connection becomes ready without motion; directions retained')
 nonce=r['arm_id'];stops=r['stop_count'];ignored=r['serial_ignored_bytes']
 uart.write(bytes(range(256))*40+b'STOP\n')
 r=read_until(read,lambda r:r['serial_ignored_bytes']>=ignored+769,heartbeat=beat)
 assert r['armed'] and r['arm_id']==nonce and r['stop_count']==stops and not r['moving']
 until=time.monotonic()+2
 while time.monotonic()<until:
  r=read_until(read,lambda r:True,heartbeat=beat)
  assert r['armed'] and r['arm_id']==nonce and r['stop_count']==stops and not r['moving']
 print('PASS: injected 10,245 UART bytes; ignored',r['serial_ignored_bytes']-ignored,'received bytes without stopping Wi-Fi')
 net.write(b'STOP\n');r=read_until(read,lambda r:not r['armed'])
 assert not r['moving']
 r=read_until(read,lambda r:r['armed'],heartbeat=beat);assert r['arm_id']!=nonce
 rejected=r['rejected_commands']
 net.write(f'BSTART {nonce} 1 1\n'.encode())
 r=read_until(read,lambda r:r['rejected_commands']>rejected,heartbeat=beat)
 assert not r['moving']
 print('PASS: Stop cancels the session; ready returns; pre-Stop command rejected')
 until=time.monotonic()+a.soak_seconds
 while time.monotonic()<until:
  r=read_until(read,lambda r:True,heartbeat=beat)
  assert r['armed'] and not r['moving'] and r['oled_ok'] and r['status_fresh']
 print('PASS: sustained Wi-Fi readiness for',a.soak_seconds,'seconds')
 # Exercise a new hold at zero rate, never send a B velocity command.
 net.write(f"BSTART {r['arm_id']} 1 1\n".encode())
 r=read_until(read,lambda r:r['hold_id']==1,heartbeat=beat);assert not r['moving']
 net.write(f"BEND {r['arm_id']} 1\n".encode())
 print('PASS: fresh hold accepted after Stop, without motor movement')
 net.close();net=None;uart.reset_input_buffer()
 r=read_until(uart.readline,lambda r:not r['armed']);assert not r['moving']
 print('PASS: connection loss stops the rig')
finally:
 if net:
  try:net.write(b'STOP\n')
  finally:net.close()
 uart.close()
 path=pathlib.Path(a.output);path.parent.mkdir(exist_ok=True)
 path.write_text(''.join(json.dumps(r)+'\n' for r in frames))
 print('Diagnostics:',path)
