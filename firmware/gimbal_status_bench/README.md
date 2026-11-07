# ESP32 gimbal bench test

Built for Arduino ESP32 3.3.12, board esp32:esp32:esp32. USB-connected board: ESP32-D0WD-V3.

## Controls

- Serial at 115200 baud, `r`: scan, connect, validate status, disconnect. No motion.
- Press and release BOOT: scan for about 10 seconds, connect, validate status, send pan +20 raw for up to 500 ms, send five zero-velocity stop requests, disconnect.
- Press BOOT during the pulse to end the pulse early. A held button at the motion gate prevents the pulse. Button activity during a test is not queued for another test.
- Startup does not request motion. No mode or configuration changes are sent.

Motion uses nonblocking ESP-IDF writes without response, with a local deadline. Queue success does not prove delivery or physical stopping. If motion persists, power off the gimbal. Physical response to the ESP32 pulse remains unverified until observed by Alex.

## Identity and protocol

Matches address `E3:25:26:04:4A:0D` observed on the Mac, or exact name `SX3S-B4R2WR` as fallback if the address changes. Discovers FFE0, subscribes to FFE2, sends the captured status query to FFE1 with response. Validates fragmented AA55 frames, lengths, terminator and checksum. Reports candidate mode code without assigning a mode label. Unrelated nearby devices do not pass the identity filter.

The ESP32 is currently bare. The sketch nevertheless holds the previous bench driver's enable pins 27 and 23 high and STEP 25 low. Existing motor bench firmware remains in its own directory.

## Live evidence, 2026-11-06

Initial scans did not find the gimbal while it was connected to the Mac. Alex forgot the Mac's pairing because it kept automatically reconnecting. The ESP32 then found the expected name and address, address type 0, connected, discovered the control service and received:

`aa55160000570005000300010100040302010000000182ff`

This is a checksum-valid 24-byte 0x57 status response, candidate mode code 0. The ESP32 disconnected after the test. No special gimbal pairing-mode operation was required in this successful test.

Evidence: `runs/20261106T203631Z-esp32-status.txt`. This capture starts with corrupt serial bytes, followed by readable scan, connection and validated status results. Earlier 20261106T202819Z capture also has serial corruption and is unsuitable as protocol evidence. The clean 20261106T202909Z capture documents a prior unsuccessful scan.

Both motion packet vectors were compared against `gimbal_motion.velocity`: stop `aa550c00006700000000000073ff`, pan +20 `aa550c00006700140000000087ff`. BOOT motion requires separate physical validation.

Final BOOT-button firmware compiled, flashed and passed a fresh status-only connection test with the same valid reply. Clean evidence: `runs/20261106T203854Z-esp32-status.txt`. No motion was triggered during verification. Board is idle and disconnected, ready for Alex's BOOT press/release.
