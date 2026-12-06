"""Read-only analysis of the two saved captures. No Bluetooth access.

This deliberately handles only complete, unfragmented ATT packets for the
connection/characteristic handles observed in these captures, not arbitrary BLE.
PacketLogger header/type reference:
https://github.com/wireshark/wireshark/blob/master/wiretap/packetlogger.c
"""
import csv
import hashlib
import struct
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def extract(path, connection_handle=0x42):
    data = path.read_bytes()
    offset = count = acl_count = complete = 0
    events = []
    while offset < len(data):
        assert len(data) - offset >= 13, 'Truncated record header'
        length, seconds, micros = struct.unpack_from('<III', data, offset)
        end = offset + 4 + length
        assert length >= 9 and end <= len(data) and micros < 1_000_000
        kind = data[offset + 12]
        packet = data[offset + 13:end]
        offset = end
        count += 1
        if kind not in (2, 3):
            continue
        acl_count += 1
        assert len(packet) >= 8
        handle_flags, acl_length, l2_length, cid = struct.unpack_from('<HHHH', packet)
        assert acl_length == len(packet) - 4
        assert (handle_flags >> 12) & 3 != 1, 'ACL continuation needs reassembly'
        assert l2_length == len(packet) - 8, 'Fragmented L2CAP needs reassembly'
        if handle_flags & 0xFFF != connection_handle or cid != 4 or len(packet) < 11:
            continue
        att_opcode = packet[8]
        handle = int.from_bytes(packet[9:11], 'little')
        if att_opcode not in (0x12, 0x52, 0x1B) or handle not in (0x4C, 0x4E):
            continue
        value = packet[11:]
        # First trace includes application frames split across notifications.
        # Keep raw fragments in output, but exclude them from checksum checks.
        whole = (value.startswith(b'\xaa\x55') and len(value) >= 8
                 and len(value) == int.from_bytes(value[2:4], 'little') + 2)
        if whole:
            assert value[-1] == 255 and sum(value[2:-2]) & 255 == value[-2]
            complete += 1
        stamp = seconds + micros / 1_000_000
        # UTC formatting reproduces this file's PacketLogger clock labels.
        # This is a display convention, not a claim that the UI times are UTC.
        clock = datetime.fromtimestamp(stamp, timezone.utc).strftime('%H:%M:%S.%f')[:-3]
        events.append(dict(record=count, clock=clock, stamp=stamp,
                           direction='TX' if kind == 2 else 'RX',
                           att=f'{att_opcode:02x}', handle=f'{handle:04x}',
                           complete=whole, payload=value.hex()))
    print(path.name, 'records', count, 'ACL', acl_count,
          'complete/checksum-valid frames', complete,
          'sha256', hashlib.sha256(data).hexdigest())
    return events


def movements(events):
    return [e for e in events if e['direction'] == 'TX'
            and e['complete'] and bytes.fromhex(e['payload'])[5] == 0x6C]


if __name__ == '__main__':
    first = extract(ROOT / 'hohem-panorama-2026-10-26.pklg')
    second = extract(ROOT / 'hohem-three-modes-2026-10-26.pklg')
    blocks, active = [], None
    for event in second:
        if event['direction'] != 'TX':
            continue
        if event['payload'] == 'aa55060000474dff':
            if active is None:
                active = []
            else:
                blocks.append(active)
                active = None
        elif active is not None:
            active.append(event)
    assert active is None and len(blocks) == 3
    assert [len(movements(block)) for block in blocks] == [9, 5, 3]
    assert [e['payload'] for e in movements(first)] == [e['payload'] for e in movements(blocks[1])]
    for name, block in zip(('3x3 grid', '120 degrees', 'Clone Me'), blocks):
        print(name)
        for event in movements(block):
            value = bytes.fromhex(event['payload'])
            response = next(e for e in second if e['stamp'] > event['stamp']
                            and e['direction'] == 'RX' and e['complete']
                            and bytes.fromhex(e['payload'])[5] == 0x6C)
            print(event['clock'], value.hex(), 'reply delay',
                  round(response['stamp'] - event['stamp'], 3), 'seconds')
    with (ROOT / 'three-modes-att.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(second[0]))
        writer.writeheader()
        writer.writerows(second)
