"""Build only the reviewed planner snapshot. Never copy the repository root."""
from pathlib import Path
import hashlib
import json
import re
import sys

ROOT = Path(__file__).resolve().parent
# Explicit allowlist. No local captures, credentials or older layout experiments.
WEB_FILES = ('assets/Gabarito-OFL.txt', 'assets/gabarito.ttf', 'base-live.js', 'camera-monitor.js', 'camera-track-editor.js', 'camera-track.mjs', 'cameraman.js', 'connections.js', 'curves.mjs', 'device-ui.js', 'feedback.js', 'field-notes.mjs', 'gimbal-preview.mjs', 'graph-editor.js', 'held-pan-check.mjs', 'icons.js', 'index.html', 'live-gimbal.js', 'motion.mjs', 'powera-usb.mjs', 'preferences.mjs', 'rc-input.mjs', 'rig-controls.js', 'route-view.js', 'sequence.mjs', 'studio.css', 'studio.js', 'style.css', 'teaching.js', 'telemetry.mjs', 'tokens.css', 'tracking.mjs', 'ui-tools.js', 'workspace-store.mjs')


def verified_release(image, release, sketch):
    builds = re.findall(r'j\.text\(\s*"build"\s*,\s*"(combined-rc-v[0-9]+)"\s*\)', sketch)
    if builds != [release['build']]:
        raise ValueError('Installer release differs from the firmware source. Promote the tested application before deploying.')
    sha = hashlib.sha256(image).hexdigest()
    if sha != release['sha256']:
        raise ValueError('Application digest differs from the tested release. Restore the exact verified binary.')
    if set(re.findall(rb'combined-rc-v[0-9]+\x00', image)) != {release['build'].encode() + b'\x00'}:
        raise ValueError('Build reported by the binary differs from the release.')
    if not (24 <= len(image) <= 0x280000 and image[0] == 0xe9 and image[12:14] == b'\0\0'):
        raise ValueError('Expected a classic ESP32 application that fits the OpenRig app partition.')
    return dict(build=release['build'], size=len(image), sha256=sha, md5=hashlib.md5(image).hexdigest())


def prepare(image):
    release = verified_release(image, json.loads((ROOT / 'firmware/release.json').read_text()),
                               (ROOT.parent / 'firmware/base_remote/base_remote.ino').read_text())
    files = {name: (ROOT.parent / 'usb_web' / name).read_bytes() for name in WEB_FILES}
    for name in ['help.mjs','help-targets.mjs','settings.mjs','help.css','preview.mjs','serial.mjs','flash.mjs','commands.mjs','usb-panel.mjs','usb.css','receiver-link.mjs','wifi-link.mjs','bridge-panel.mjs','cloud-link.mjs','cloud-history.mjs','cloud-panel.mjs','cloud-auth.mjs','auth-return.html','auth-return.mjs']:
        files[name] = (ROOT / name).read_bytes()
    if __package__:
        from .bridge_archive import archive
    else:
        from bridge_archive import archive
    files['openrig-mac-bridge.zip'] = archive(WEB_FILES)
    files['firmware.bin'] = image
    files['release.mjs'] = ('export default '+json.dumps(release)+';\n').encode()

    def edit(name, old, new):
        source = files[name].decode()
        if source.count(old) != 1:
            raise ValueError('Check preview integration in ' + name)
        files[name] = source.replace(old, new).encode()

    source = files['studio.js'].decode()
    api = next(line for line in source.splitlines() if line.startswith('async function api('))
    edit('studio.js', api, "import {api} from './preview.mjs';")
    edit('studio.js', "import {mountConnections} from './connections.js'", "import {mountConnections} from './usb-panel.mjs'")
    edit('base-live.js', 'Laptop journal is recording; reconnect USB after stopping to repair logging.', 'Stop and reconnect USB to retry.')
    edit('base-live.js', 'enabled=source.value', "enabled=!document.querySelector('dialog[open]')&&source.value")
    edit('base-live.js', 'if(active)api(\'/api/base\',{kind:\'stop\'})',
         "if(active&&connected&&!board.teach_active)api('/api/base',{kind:'stop'})")
    source = files['camera-monitor.js'].decode()
    edit('camera-monitor.js', source[source.index(' async function request('):source.index(' function message(')],
         " const request=receiverLink(()=>{addresses();status()});\n")
    files['camera-monitor.js'] = b"import {receiverLink} from './receiver-link.mjs';\n" + files['camera-monitor.js']
    files['studio.js'] += b"\nimport {setupPreview} from './preview.mjs';\nsetupPreview(showWorkspace);\n"
    edit('live-gimbal.js', 'SX3S-B4R2WR', 'gimbal')
    edit('index.html', '<title>Rig control</title>', '<title>OpenRig</title><link rel="stylesheet" href="/usb.css">')
    edit('index.html', 'Posed Path · simulated base and gimbal. Select a pose, then edit its curves.',
         'Planning simulates motion. Shots stay in this browser. Field notes go to Firebase.')
    edit('index.html', '<a href="/docs/APP.md" target="_blank">Features & development plan</a>', '')
    return files


if __name__ == '__main__':
    image = Path(sys.argv[1]) if len(sys.argv) == 2 else ROOT / 'firmware/application.bin'
    if len(sys.argv) > 2:
        raise SystemExit('Usage: prepare.py [verified-application.bin]')
    files = prepare(image.read_bytes())
    dest = ROOT / 'public'
    if dest.is_symlink() or any(p.is_symlink() or (p.is_file() and p.relative_to(dest).as_posix() not in files)
                                for p in dest.rglob('*')):
        raise SystemExit('Unexpected content in hosting/public. Move it outside the deployment directory.')
    for name, content in files.items():
        output = dest / name
        output.parent.mkdir(exist_ok=True, parents=True)
        output.write_bytes(content)
    print(f'Prepared {len(files)} planner files in {dest}')
