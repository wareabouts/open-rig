"""Query the observed Hohem status command. No movement commands are exposed."""
import argparse
import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SERVICE = '0000ffe0-0000-1000-8000-00805f9b34fb'
WRITE = '0000ffe1-0000-1000-8000-00805f9b34fb'
NOTIFY = '0000ffe2-0000-1000-8000-00805f9b34fb'
# CoreBluetooth identifier observed in PacketLogger on this Mac, not a MAC address.
DEVICE = '8D564A5C-11A1-9AC2-BEE7-8F286514CB92'
STATUS_QUERY = bytes.fromhex('aa55060000575dff')


class Frames:
    """Reassemble AA55 messages across notifications; reject invalid checksums."""
    def __init__(self):
        self.buffer = bytearray()

    def feed(self, data):
        self.buffer.extend(data)
        frames = []
        while self.buffer:
            start = self.buffer.find(b'\xaa\x55')
            if start < 0:
                self.buffer[:] = self.buffer[-1:] if self.buffer[-1:] == b'\xaa' else b''
                break
            del self.buffer[:start]
            if len(self.buffer) < 4:
                break
            length = int.from_bytes(self.buffer[2:4], 'little') + 2
            if not 8 <= length <= 1024:
                del self.buffer[0]
                continue
            if len(self.buffer) < length:
                break
            frame = bytes(self.buffer[:length])
            if frame[-1] != 255 or sum(frame[2:-2]) & 255 != frame[-2]:
                del self.buffer[0]
                continue
            del self.buffer[:length]
            frames.append(frame)
        return frames


def status(frame):
    # Only this exact status layout has been observed. Mode labels are unknown.
    if len(frame) == 24 and frame[:6] == bytes.fromhex('aa5516000057'):
        return {'candidate_mode_code': frame[20], 'raw_frame': frame.hex()}
    return None


class Journal:
    def __init__(self):
        directory = Path(__file__).resolve().parent / 'runs'
        directory.mkdir(exist_ok=True)
        self.path = directory / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ') + '-status.jsonl')

    def add(self, event, **fields):
        row = {'time': datetime.now(timezone.utc).isoformat(), 'event': event, **fields}
        with self.path.open('a') as file:
            file.write(json.dumps(row) + '\n')


async def mac_device(identifier, journal):
    """Retrieve a known peripheral without requiring it to advertise.

    The delegate/details adapter follows Bleak 3.0.2's macOS backend. Keep
    that dependency pinned; this is the one backend-specific seam.
    """
    from CoreBluetooth import CBUUID
    from Foundation import NSUUID
    from bleak.backends.corebluetooth.CentralManagerDelegate import CentralManagerDelegate
    from bleak.backends.device import BLEDevice

    manager = CentralManagerDelegate()
    await asyncio.wait_for(manager.wait_until_ready(), timeout=20)
    central = manager.central_manager
    connected = central.retrieveConnectedPeripheralsWithServices_([CBUUID.UUIDWithString_(SERVICE)])
    known_id = NSUUID.alloc().initWithUUIDString_(identifier)
    if known_id is None:
        raise ValueError('--device must be a CoreBluetooth UUID on macOS')
    known = central.retrievePeripheralsWithIdentifiers_([known_id])
    journal.add('mac_discovery', matching_connected=[str(p.identifier().UUIDString()) for p in connected],
                known_device_found=bool(known))
    for peripheral in list(connected) + list(known):
        address = str(peripheral.identifier().UUIDString())
        if address.lower() == identifier.lower():
            print(f'Retrieved {peripheral.name()}; CoreBluetooth state={peripheral.state()}', flush=True)
            return BLEDevice(address, peripheral.name(), (peripheral, manager))
    raise RuntimeError('macOS has no cached peripheral with that UUID. Retry with --scan after '
                       'power-cycling the gimbal, with Hohem Joy closed.')


async def query(args, journal):
    from bleak import BleakClient, BleakScanner
    target = args.device
    if args.scan:
        print('Scanning for SX3S-B4R2WR for 10 seconds...', flush=True)
        target = await BleakScanner.find_device_by_filter(
            lambda device, adv: device.name == 'SX3S-B4R2WR' or adv.local_name == 'SX3S-B4R2WR',
            timeout=10)
        if target is None:
            raise RuntimeError('Gimbal not advertising. Keep Hohem Joy closed, power-cycle the gimbal, then retry. '
                               'For an already-connected gimbal on this Mac, retry without --scan.')
    elif sys.platform == 'darwin':
        target = await mac_device(args.device, journal)
    print(f'Connecting to {target}...', flush=True)
    client = BleakClient(target, timeout=20)
    try:
        await asyncio.wait_for(client.connect(), timeout=30)
        print('Connected. Discovering FFE0 / FFE1 / FFE2.', flush=True)
        journal.add('connected', device=client.address)
        service = client.services.get_service(SERVICE)
        if service is None:
            raise RuntimeError('Connected device has no FFE0 service. No query was sent. Verify this is the X3 SE.')
        write = next((c for c in service.characteristics if c.uuid == WRITE), None)
        notify = next((c for c in service.characteristics if c.uuid == NOTIFY), None)
        if write is None or notify is None or 'write' not in write.properties or 'notify' not in notify.properties:
            raise RuntimeError('Expected writable FFE1 and notifying FFE2 were not found. No query was sent. '
                               'Reconnect Hohem Joy and capture discovery again to compare this device.')
        journal.add('characteristics', write_handle=write.handle, write_properties=write.properties,
                    notify_handle=notify.handle, notify_properties=notify.properties)
        queue = asyncio.Queue()
        decoder = Frames()

        def received(characteristic, data):
            journal.add('notification', uuid=characteristic.uuid, hex=bytes(data).hex())
            for frame in decoder.feed(data):
                journal.add('frame', hex=frame.hex())
                parsed = status(frame)
                if parsed is not None:
                    queue.put_nowait(parsed)

        await asyncio.wait_for(client.start_notify(notify, received), timeout=10)
        # Discard any status already delivered before the query.
        while not queue.empty():
            queue.get_nowait()
        print(f'Sending captured status query: {STATUS_QUERY.hex()}', flush=True)
        journal.add('status_query', hex=STATUS_QUERY.hex())
        await asyncio.wait_for(client.write_gatt_char(write, STATUS_QUERY, response=True), timeout=10)
        try:
            result = await asyncio.wait_for(queue.get(), timeout=10)
        except asyncio.TimeoutError:
            raise RuntimeError('The status write completed, but no valid 0x57 status arrived within 10 seconds. '
                               'No movement was requested. Next compare initialization with the Hohem capture; '
                               'the extra AE00 exchange may be required.') from None
        journal.add('status', **result)
        print('STATUS RECEIVED: ' + json.dumps(result), flush=True)
        print('Mode code is observed; its human-readable mode name is not mapped yet.', flush=True)
    finally:
        if client.is_connected:
            await asyncio.wait_for(client.disconnect(), timeout=10)
            journal.add('disconnected')
            print('Controller disconnected.', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--device', default=DEVICE, help='CoreBluetooth UUID on macOS')
    parser.add_argument('--scan', action='store_true', help='Find the named gimbal by advertisement instead of cached UUID')
    args = parser.parse_args()
    journal = Journal()
    print(f'Session evidence: {journal.path}', flush=True)
    try:
        asyncio.run(query(args, journal))
    except KeyboardInterrupt:
        journal.add('cancelled')
        print('Cancelled. Retry the same command when ready.', flush=True)
        return 130
    except Exception as error:
        journal.add('error', type=type(error).__name__, message=str(error))
        print(f'Status query failed: {type(error).__name__}: {error}', flush=True)
        print('If Bluetooth access is denied, enable it for the launching app in System Settings > '
              'Privacy & Security > Bluetooth. If connection timed out, keep Hohem Joy closed, '
              'power-cycle the gimbal, and retry with --scan. Session evidence was preserved.', flush=True)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
