"""Deterministic recipient package. Only these approved source files are distributed."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
WHEEL = 'pyserial-3.5-py2.py3-none-any.whl'

def archive(web_files):
    dist = ROOT / 'distribution/mac-bridge'
    sources = {name: dist/name for name in ('READ ME.txt','Start OpenRig Bridge.command','start_bridge.py',WHEEL)}
    for stem in ('usb_bridge_server','hosted_rig','measurements','base_remote','feedback_store','rig_network','video_receiver','bridge_paths'):
        sources[stem+'.py'] = ROOT/(stem+'.py')
    for name in (*web_files,'app.js','live.html','receiver.html','receiver.mjs','wifi-client.html','wifi-client.mjs'):
        sources['usb_web/'+name] = ROOT/'usb_web'/name
    # The local app links to its user guide. Do not bundle development journals.
    sources['docs/APP.md'] = dist/'READ ME.txt'
    if sha256(sources[WHEEL].read_bytes()).hexdigest() != 'c4451db6ba391ca6ca299fb3ec7bae67a5c55dde170964c7a14ceefec02f2cf0':
        raise ValueError('Restore the audited pyserial 3.5 wheel before packaging.')
    out=BytesIO()
    with ZipFile(out,'w') as z:
        for name,path in sorted(sources.items()):
            entry=ZipInfo('OpenRig Mac Bridge/'+name)
            entry.create_system=3
            entry.external_attr=(0o100755 if name.endswith('.command') else 0o100644)<<16
            z.writestr(entry,path.read_bytes(),compress_type=ZIP_DEFLATED)
    return out.getvalue()
