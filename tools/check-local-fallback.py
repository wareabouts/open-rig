"""USB-only bench check that filtering datagrams leaves authenticated TCP usable."""
from pathlib import Path
from statistics import median
from urllib.request import urlopen
import json
import runpy
import sys
import time
import serial

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rig_network import RigSocket


def verify(sock):
    sock.write(b'HELLO\n')
    start = time.monotonic()
    while time.monotonic()-start < 10:
        data = sock.read(1024)
        if data and json.loads(data).get('lan_udp_v1'):
            break
    else:
        raise RuntimeError('No signed report advertising datagram telemetry.')
    sock.write(b'LAN_VALUES 1\n')
    port = sock.udp_port()
    if not port:
        raise RuntimeError('Unable to bind the test UDP receiver.')
    sock.write(f'LAN_UDP {port}\n'.encode())
    start = time.monotonic()
    while time.monotonic()-start < 10 and sock.udp_samples < 20:
        sock.read(1024)
        if sock.ack_due(time.monotonic()):
            sock.write(b'LAN_UDP_ACK\n')
    if sock.udp_samples < 10:
        raise RuntimeError('Insufficient signed datagrams to exercise fallback.')
    # Change just the test receiver. Leave the control socket and rig intact.
    sock.udp.close()
    sock.udp = None
    start = time.monotonic()
    times = []
    while time.monotonic()-start < 8:
        data = sock.read(1024)
        if data:
            sample = json.loads(data)
            if any(sample[k] for k in ('moving','armed','gimbal_moving','battery_valid')):
                raise RuntimeError('Bench isolation or idle state changed.')
            if time.monotonic()-start > 3:
                times.append(time.monotonic())
    if len(times) < 16:
        raise RuntimeError('TCP did not return to regular reporting.')
    return dict(udp_samples_before_block=sock.udp_samples, fallback_tcp_samples=len(times),
                median_tcp_gap_ms=round(1000*median(b-a for a,b in zip(times,times[1:]))),
                same_authenticated_socket=True)


def main():
    with urlopen('http://127.0.0.1:8766/api/state',timeout=2) as response:
        if json.load(response)['usb'] not in ('disconnected','error'):
            raise SystemExit('The bridge has an active session.')
    usb = runpy.run_path(str(Path(__file__).with_name('check-cloud-rig.py')))
    port = serial.Serial(None,baudrate=115200,timeout=.5,exclusive=True)
    port.dtr = port.rts = False
    port.port = sys.argv[1] if len(sys.argv)>1 else '/dev/cu.usbserial-0001'
    with port:
        board = usb['report'](port,lambda b:b.get('wifi_ip') and b.get('lan_udp_v1'),25)
        if not usb['isolated'](board) or board.get('cloud_owner'):
            raise SystemExit('Requires battery absent, motors idle, and no cloud owner.')
        sock = RigSocket(board['wifi_ip'],board['rig_id'])
        try:
            print(json.dumps(verify(sock)))
        finally:
            sock.close()


if __name__=='__main__':
    main()
