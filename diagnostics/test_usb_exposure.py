import subprocess,json
from pathlib import Path
uvc='/tmp/gimbal-uvc-util'
base=[uvc,'-V','0x0bda:0x5187']
controls=['auto-exposure-mode','auto-exposure-priority','exposure-time-abs']
original={c:subprocess.check_output(base+['-o',c],text=True).strip() for c in controls}
Path('diagnostics/usb-exposure-original.json').write_text(json.dumps(original,indent=2))
try:
 for value in [83,40,10]:
  r=subprocess.run(['/tmp/gimbal-camera-fps','60',f'uvc{value}'],capture_output=True,text=True,timeout=25)
  Path(f'diagnostics/native-60-usb-exposure-{value}.txt').write_text(r.stdout+r.stderr)
  print(r.stdout,r.stderr,flush=True)
  if r.returncode:raise RuntimeError('Capture probe failed')
finally:
 subprocess.run(base+['-s','auto-exposure-mode=1','-s','exposure-time-abs='+original['exposure-time-abs'],'-s','auto-exposure-priority='+original['auto-exposure-priority'],'-s','auto-exposure-mode='+original['auto-exposure-mode']],check=True)
 restored={c:subprocess.check_output(base+['-o',c],text=True).strip() for c in controls}
 print('Restored:',restored,flush=True)
 assert restored==original,(original,restored)
