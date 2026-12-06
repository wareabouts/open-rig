"""Launch the local OpenRig bridge with its verified, bundled dependency."""
import hashlib
import os
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parent
WHEEL = ROOT / 'pyserial-3.5-py2.py3-none-any.whl'

if __name__ == '__main__':
    if sys.version_info < (3, 9) or sys.platform != 'darwin':
        sys.exit('OpenRig Mac Bridge needs macOS and Python 3.9 or later. See READ ME.txt.')
    if hashlib.sha256(WHEEL.read_bytes()).hexdigest() != 'c4451db6ba391ca6ca299fb3ec7bae67a5c55dde170964c7a14ceefec02f2cf0':
        sys.exit('The bundled serial library failed verification. Download the bridge ZIP again.')
    data = Path.home() / 'Library/Application Support/OpenRig Bridge'
    data.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.environ['OPENRIG_BRIDGE_DATA'] = str(data)
    sys.path[:0] = [str(WHEEL), str(ROOT)]
    try:
        runpy.run_path(str(ROOT / 'usb_bridge_server.py'), run_name='__main__')
    except OSError as exc:
        sys.exit(f'Could not start OpenRig Bridge: {exc}. If the port is already in use, check the running bridge at http://127.0.0.1:8766/.')
