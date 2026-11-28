# Guided USB-only harness diagnostic

For the November 28 protoboard diagram. Do not use the older motor bench pin map.
Battery disconnected, buck OUT+ disconnected from VIN, button LED− disconnected.
ESP32 powered by USB only. This sketch never generates STEP pulses or enables motors.

| Device | Pins |
| --- | --- |
| OLED and left AS5600 | SDA15, SCL4, 50 kHz |
| Right AS5600 | SDA13, SCL14, 50 kHz |
| Left driver | STEP16 LOW, DIR2 LOW, EN17 HIGH |
| Right driver | STEP27 LOW, DIR12 LOW, EN26 HIGH |
| Button | C32 LOW, NO33 INPUT_PULLUP |
| Button LED | GPIO25 input, lead disconnected |

GPIO labels refer to the classic ESP32. RX2 is GPIO16 and TX2 is GPIO17.
The OLED and left encoder share one bus with distinct addresses. Each AS5600
is on its own bus. The OLED is detected at 0x3c or 0x3d.
GPIO12/2/15 are boot strapping pins: firmware cannot fix external levels held
incorrectly during reset. This test does not certify the reset-time driver state.
Keep battery disconnected throughout. Hardware disable pull-ups remain a later
integration check.

Compile using Arduino ESP32 and Adafruit SSD1306, GFX and BusIO libraries:

```sh
arduino-cli compile --fqbn esp32:esp32:esp32 firmware/usb_guided_bench
arduino-cli upload --fqbn esp32:esp32:esp32 --port /dev/cu.usbserial-0001 firmware/usb_guided_bench
.venv/bin/python diagnostics/guided_usb_bench.py --port /dev/cu.usbserial-0001
```

The laptop recorder starts the guide only after recognizing the diagnostic boot
signature and syncing that record to disk. A heartbeat pauses progression when
the logger disappears. Restarting the recorder/resetting the board begins a new
guide; interrupted records remain saved. No autonomous motor movement occurs.

OLED steps: visual confirmation, three button press/release cycles, left forward,
left backward, right forward, right backward, ten seconds stationary, ten seconds
flexing each cable while holding its shaft still. Move shafts slowly; do not force
a mechanism that cannot be back-driven. Press and release to advance. Hold two
seconds to mark a step skipped, including an absent second leg. A skipped OLED
check is not a visual pass. If the button cannot work, serial S skips the current
step and records it; this is not a button pass. There is no battery-test step.

Raw serial JSONL and host UTC/monotonic timestamps are saved under
`runs/usb-guided-<timestamp>/serial.jsonl`, fsynced every second. `summary.json`
is updated every five seconds and at each transition. Preserve raw data, including
sensor errors and reset records. Rebuild a report with:

```sh
.venv/bin/python diagnostics/guided_usb_bench.py --replay runs/usb-guided-TIMESTAMP/serial.jsonl
```

Samples include AS5600 raw angle, magnet flags, AGC, magnitude, transaction duration,
button state and OLED write errors. Read-only register selection never changes
AS5600 configuration or burns OTP. Display writes are checked for I²C ACK failure;
ACK does not prove pixels are visible. Operator confirmation supplies that evidence.

Report thresholds are diagnostic prompts, not acceptance specifications: movement
under five degrees is not demonstrated, stationary excursion over two degrees is
flagged, and jumps over 90 degrees per sample are rejected from integrated motion.
Angle differences wrap at 4096 and continuity breaks on errors, resets or gaps over
500 ms. Slow manual movement is required to avoid aliasing. OLED bus traffic makes
sample cadence variable; actual timestamps are authoritative. Direction is an
operator label until wheel mounting/signs are calibrated. Encoder angle is not
assumed to equal wheel angle through unknown gearing.

Passing these observations cannot establish stepper operation, torque, coil current,
20 V suitability, buck regulation, voltage drop/current capacity under motor load,
electrical waveforms, stopping behavior or absolute angular accuracy. These require
the separate powered bench sequence and appropriate measurements.

## V2 button/display correction

The V1 full-frame transfer blocked button polling long enough to miss an 80 ms
press. V2 polls between OLED chunks, debounces for 15 ms, requests redraw on contact
changes and transfers only changed buffer sections. The OLED is rotated 180 degrees
for the installed mounting. The completed screen stays visible after logging ends.
Native timing tests exercise the actual transfer and debounce functions with 50 kHz
bus timing: 30/80 ms presses register, 5 ms bounce does not.

For just the display and three-press retest, run the recorder with `--button-only`.
This skips encoder exercise stages by design. Completion of that short run does
not mean encoder/cable tests were repeated. The original full run remains intact.
