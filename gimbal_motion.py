"""Conservative pan pulse using the captured 0x67 velocity command."""
import argparse
import asyncio
import math
import struct
from gimbal_status import DEVICE, SERVICE, WRITE, NOTIFY, STATUS_QUERY, Frames, Journal, mac_device, status


def velocity(pan, tilt=0, opcode=0x67, roll=0):
    if opcode not in (0x67, 0x68, 0x6e):
        raise ValueError("Unsupported motion opcode")
    if not isinstance(pan, int) or not -32768 <= pan <= 32767:
        raise ValueError('Pan must be a signed 16-bit integer')
    if type(tilt) is not int or not -32768 <= tilt <= 32767:
        raise ValueError('Tilt must be a signed 16-bit integer')
    if type(roll) is not int or not -32768 <= roll <= 32767:
        raise ValueError('Roll must be a signed 16-bit integer')
    if any(abs(v) > 510 for v in (pan, tilt, roll)):
        raise ValueError('Velocity is limited to ±510 raw. Larger values can wrap and reverse direction on this gimbal.')
    body = bytes((12,0,0,opcode)) + struct.pack('>hhh', pan, tilt, roll)
    return b'\xaa\x55' + body + bytes((sum(body) & 255, 255))


async def pulse(write, speed, duration):
    if not isinstance(speed, int) or not 0 < abs(speed) <= 50:
        raise ValueError('Initial tests require a nonzero raw speed between -50 and 50')
    if not math.isfinite(duration) or not 0 < duration <= 0.5:
        raise ValueError('Initial tests require a duration greater than zero and at most 0.5 seconds')
    try:
        await write(velocity(0))
        deadline = asyncio.get_running_loop().time() + duration
        while asyncio.get_running_loop().time() < deadline:
            await write(velocity(speed))
            await asyncio.sleep(min(0.06, max(0, deadline - asyncio.get_running_loop().time())))
    finally:
        failures = []
        for _ in range(5):
            try:
                await write(velocity(0))
            except Exception as error:
                failures.append(error)
            await asyncio.sleep(0.06)
        if len(failures) == 5:
            raise RuntimeError('All stop writes failed. Power off the gimbal now; reconnect before retrying.') from failures[-1]


async def run(args, journal):
    from bleak import BleakClient
    target = await mac_device(DEVICE, journal)
    client = BleakClient(target, timeout=20)
    try:
        await asyncio.wait_for(client.connect(), 30)
        service = client.services.get_service(SERVICE)
        if service is None:
            raise RuntimeError('FFE0 service missing; no movement sent')
        tx = next(c for c in service.characteristics if c.uuid == WRITE)
        rx = next(c for c in service.characteristics if c.uuid == NOTIFY)
        if 'write' not in tx.properties or 'notify' not in rx.properties:
            raise RuntimeError('Expected BLE properties missing; no movement sent')
        frames, queue = Frames(), asyncio.Queue()
        def received(_, data):
            journal.add('notification', hex=bytes(data).hex())
            for frame in frames.feed(data):
                parsed = status(frame)
                if parsed is not None:
                    queue.put_nowait(parsed)
        await asyncio.wait_for(client.start_notify(rx, received), 5)
        async def write(data):
            journal.add('write_attempt', hex=data.hex())
            await asyncio.wait_for(client.write_gatt_char(tx, data, response=True), 0.5)
            journal.add('write_completed', hex=data.hex())
        await write(STATUS_QUERY)
        before = await asyncio.wait_for(queue.get(), 5)
        journal.add('status_before', **before)
        print(f'Status received. Sending pan {args.speed} for {args.duration}s.', flush=True)
        await pulse(write, args.speed, args.duration)
        while not queue.empty():
            queue.get_nowait()
        await write(STATUS_QUERY)
        after = await asyncio.wait_for(queue.get(), 5)
        journal.add('status_after', **after)
        print('Pulse and five stop writes completed; status reply received afterward.', flush=True)
    finally:
        if client.is_connected:
            await asyncio.wait_for(client.disconnect(), 10)
            journal.add('disconnected')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--speed', type=int, choices=[i for i in range(-50,51) if i], default=20)
    parser.add_argument('--duration', type=float, default=0.5)
    args = parser.parse_args()
    if not math.isfinite(args.duration) or not 0 < args.duration <= 0.5:
        parser.error('--duration must be greater than zero and at most 0.5 seconds')
    journal = Journal()
    print(f'Evidence: {journal.path}', flush=True)
    try:
        asyncio.run(run(args, journal))
    except (Exception, KeyboardInterrupt) as error:
        journal.add('error', message=str(error))
        print(f'Pulse failed: {error}. If motion continues, power off the gimbal. Close Hohem Joy, power-cycle, and retry after checking the connection.', flush=True)
        return 1
    return 0



def position_probe(direction):
    """Single ±1 degree panorama step with the captured speed parameter."""
    if type(direction) is not int or direction not in (-1,1):
        raise ValueError('Position probes are limited to exactly -1 or +1 degree.')
    payload=struct.pack('>h',91*direction)+(100000).to_bytes(3,'big')+bytes(2)+(100000).to_bytes(3,'big')+bytes((1,0))
    body=bytes((18,0,0,0x6c))+payload
    return b'\xaa\x55'+body+bytes((sum(body)&255,255))


if __name__ == '__main__':
    raise SystemExit(main())
