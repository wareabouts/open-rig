"""One SDK p48/0x48 switch, isolated from Motion lab's BLE session.
Run only after stopping and disconnecting Motion lab. Native camera stays active.
"""
import asyncio,json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from gimbal_status import DEVICE,SERVICE,WRITE,NOTIFY,Frames,Journal,mac_device
from gimbal_telemetry import query,decode
from gimbal_motion import velocity
from bleak import BleakClient
async def main():
 j=Journal();target=await mac_device(DEVICE,j);q=asyncio.Queue();frames=Frames();record={'log':str(j.path),'before':[],'after':[]}
 async with BleakClient(target,timeout=20) as client:
  tx=client.services.get_characteristic(WRITE)
  def notify(_,data):
   j.add('notification',hex=bytes(data).hex())
   for f in frames.feed(data):
    d=decode(f);j.add('decoded_frame',**d)
    if f[5]==0x84:q.put_nowait(d)
  await client.start_notify(NOTIFY,notify)
  async def write(data):
   j.add('write_attempt',hex=data.hex());await asyncio.wait_for(client.write_gatt_char(tx,data,response=True),.5);j.add('write_completed',hex=data.hex())
  async def read():
   while not q.empty():q.get_nowait()
   await write(query('running_state'));d=await asyncio.wait_for(q.get(),.4)
   if d.get('overload_raw'):raise RuntimeError('Motor overload; stopping')
   return dict(time=time.time(),state=d)
  try:
   await write(velocity(0))
   for _ in range(5):record['before'].append(await read());await asyncio.sleep(.1)
   record['command_epoch']=time.time()
   await write(bytes.fromhex('aa55060000484eff'))
   for _ in range(60):record['after'].append(await read());await asyncio.sleep(.1)
  except Exception as e:record['error']=str(e) or type(e).__name__
  finally:
   failures=[]
   for _ in range(5):
    try:await write(velocity(0))
    except Exception as e:failures.append(str(e) or type(e).__name__)
    await asyncio.sleep(.06)
   record['stop_failures']=failures
   Path('runs/orientation-switch-probe.json').write_text(json.dumps(record,indent=2))
   print(json.dumps({'before':record['before'][-1] if record['before'] else None,'after':record['after'][-1] if record['after'] else None,'error':record.get('error'),'stop_failures':failures,'log':str(j.path)}))
asyncio.run(main())
