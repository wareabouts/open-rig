"""Download persistent base logs over USB with bridge disconnected and motors off."""
import argparse,json,pathlib,time
import serial
p=argparse.ArgumentParser();p.add_argument('--port',default='/dev/cu.usbserial-0001');p.add_argument('--output',default='runs/base-onboard.jsonl');a=p.parse_args()
uart=serial.Serial(port=None,baudrate=115200,timeout=.3);uart.dtr=False;uart.rts=False;uart.port=a.port;uart.open();records=[];begun=False
try:
 uart.write(b'BLOG\n');deadline=time.monotonic()+45
 while time.monotonic()<deadline:
  line=uart.readline().decode(errors='replace').strip()
  if 'BASELOG BEGIN' in line:begun=True;continue
  if line=='BASELOG END':
   if not begun:raise RuntimeError('Missing log start marker; retry download')
   break
  if line.startswith('BASELOG ERROR'):raise RuntimeError(line)
  if begun and line.startswith('BASELOG {'):
   try:records.append(json.loads(line[8:]))
   except ValueError:print('Skipped incomplete log record')
 else:raise RuntimeError('Log download timed out; stop motion and disconnect the bridge before retrying')
finally:
 uart.close();pathlib.Path(a.output).write_text(''.join(json.dumps(r)+'\n' for r in records))
print('Saved',len(records),'records to',a.output)
