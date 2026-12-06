# Hohem iSteady X3 SE protocol

Updated 2026-10-26. This is an interoperability map built from the official Android APK, local Bluetooth captures, and controlled tests on Alex's SX3S-B4R2WR. It distinguishes confirmed device behavior from shared-SDK candidates. It is not an exhaustive firmware specification.

## What works now

The most important discovery is mode dependence: **All Lock produces the approximately three-second pan plateau; Pan Follow allows continued pan motion.** The same raw +50, same packet, same cadence, and same mounted load produced different results after changing only the work mode. Repeating Pan Follow in the opposite direction also continued moving. Original settings were restored and compared byte for byte after each mode test.

Our app can read six orientation fields, battery voltage and bars, charging, operating flags, firmware versions, and several settings. We have validated bounded velocity commands and a smooth host-generated velocity envelope. Relative position packets produce movement, but tiny position requests have asymmetric settling and are not yet accurate enough to expose as calibrated positioning.

Evidence and numerical results: [investigation report](docs/history/INVESTIGATION-2026-10-26.md). Detailed static analysis: [motion](PROTOCOL-MOTION.md) and [readback](PROTOCOL-READBACK.md).

## Transport and framing

| Item | Value |
|---|---|
| BLE service | `0000ffe0-0000-1000-8000-00805f9b34fb` |
| Write characteristic | `0000ffe1-0000-1000-8000-00805f9b34fb` |
| Notify characteristic | `0000ffe2-0000-1000-8000-00805f9b34fb` |
| CoreBluetooth identifier on this Mac | `8D564A5C-11A1-9AC2-BEE7-8F286514CB92` |
| Device name | `SX3S-B4R2WR` |
| Native SDK identity | Product `0x1004`, series `1`; Java model ID `22` |
| Observed firmware | BLE `1.003.001`; gimbal `6.011.36` |

Discover characteristics by UUID. GATT declaration handles and ATT value handles differ, and handles need not stay constant. Notifications can split or combine application frames; use `Frames` in `gimbal_status.py` to reassemble and validate them.

```
AA 55 | length LE16 | metadata | opcode | payload | checksum | FF
```

`length = total_frame_bytes - 2`. Checksum is the low byte of the sum from the length bytes through the final payload byte. Metadata is usually zero in our commands; other captured values such as A1 remain uncharacterized. Do not treat it as a proven sequence counter.

Status and motion work without replaying the official application's entire connection handshake. Both acknowledged and unacknowledged writes work. The official captured panorama stream used ATT Write Command, opcode52, at a median60ms. Our original acknowledged stream ran at a median90.2ms because it waited60ms after each acknowledgment. A scheduled60ms implementation is available for comparison. Neither cadence nor acknowledgment mode explained the plateau.

## Motion and operating modes

| Feature | Encoding | Device evidence / limitation |
|---|---|---|
| Velocity-like control | `67`, signed BE16 pan, tilt, roll | Captured in Hohem; bounded pan tested repeatedly. Raw values are not calibrated degrees/second. |
| Dedicated joystick | `6E`, same six-byte axis layout | Both directions move on this X3 SE; same All Lock plateau. SDK repeats100ms and writes five zeros on release. |
| Alternate velocity | `68`, same axis layout | +50 for six seconds produced no clear motion above about0.2° variation. Unsupported versus scale/deadband unresolved. |
| Stop velocity request | Matching67/6E all-zero axes | Physical stops observed. Not established as a universal cancel for position or programmed sequences. |
| Relative position | `6C`, two angle/speed pairs and enable bytes | Official panorama captured. Our ±1° nominal probes moved but did not settle accurately. |
| Recenter | `47`, empty payload | Captured and traced. It moves to center; it is not a stationary stop. |
| Work mode | `7C`, payload `00 rockerSelection rawMode followSpeedIndex` | Pan Follow0 and restoration to All Lock2 tested with full settings comparison. |
| Timelapse points/playback | `91`, subcommands | Captured family and traced builders. Absolute coordinate frame, native angle scaling, and robust playback cancellation still unverified. |
| Tracking control | `60` packed format / `64` legacy two-axis format | Traced SDK; not interchangeable with67. Firmware capability gate selects60 versus64. |
| Easing | Host varies bounded velocity setpoint over time | Six-second sin² rise/fall envelope tested. No native acceleration/easing parameter established. |

### Velocity packet

Payload order is pan, tilt, roll. Each value is signed big-endian16-bit. `gimbal_motion.velocity` currently exposes pan and tilt; roll remains zero in the tested controller. Keep experimental limits separate from wire encoding limits.

```
+50 pan: AA550C000067003200000000A5FF
zero:    AA550C00006700000000000073FF
```

The SDK's joystick normalization scales each input of magnitude≤1 to magnitude≤500, with axis-specific signs. That is a host input convention, not a proven physical speed unit. Our tests use raw values directly and remain within±50.

### Mode changes

X3 SE modes are0 Pan Follow,1 Pan/Tilt Follow,2 All Lock,3 POV. The combined7C packet also writes rocker selection and follow-speed index. Obtain fresh57 settings and preserve those fields. Do not write a guessed four-byte mode packet without reading the other settings.

With the observed settings, mode0 is `aa550a00007c0000000187ff`, and mode2 is `aa550a00007c0000020189ff`. The controller constructs these from fresh settings, verifies that only mode changed, and restores the full original settings after the test.

This makes a practical pan-control path available. It does not establish the best mode for independent pan/tilt/roll control or explain the firmware's internal All Lock behavior.

### Position packet

6C payload: pan angle BE16, pan speed BE24, tilt angle BE16, tilt speed BE24, pan-enable byte, tilt-enable byte. Vendor angle conversion is `trunc(degrees / 360 * 32767)`. Captured presets use speed100000; its physical unit is unknown. Roll is not serialized in this layout.

The tested one-degree probes preserve the captured speed field. They are requests, not calibrated achieved angles. A stationary mid-position cancel is unverified; the vendor's panorama cancel path recenters with47. The lab therefore offers only nominal±1° probes, not unrestricted position motion.

## Device readback

All offsets below are relative to payload, which begins at frame byte6. Detailed native addresses, length gates, and caveats are in [PROTOCOL-READBACK.md](PROTOCOL-READBACK.md).

| Query | Reply fields / status |
|---|---|
| `84` empty | Six signed BE16 /10 angles: gyro tilt/roll/pan, encoder tilt/roll/pan. Extended reply supplies torque raw bytes, mode, voltage, bars, charging, sleep/overload, remote flag. Live verified. |
| `34` empty, or payload01 | BLE version variants. Both returned1.003.001. |
| `35` empty | First8 ASCII payload bytes are gimbal firmware6.011.36. Trailing text retained raw. |
| `49` empty | Charge/status raw response received. |
| `57` empty | Joystick direction/speed settings, motor/configuration fields, work mode, follow-speed mode. Live verified. |
| `56` empty | Response received but schema unknown. Preserve raw; it is not57's layout. |
| `9A` selector01 | Three accelerometer offsets, decoded zero. Axis order not established. |
| `9A` selector03 | Three encoder offsets, decoded zero. Axis order not established. |
| `9A` selector09 | Tone setting raw1. |
| `C1` selector03 | Inception speed raw50, time raw0. Read scale differs from the write helper's UI scaling. |
| `9A` selectors07,0D,0C | Follow/custom follow/motor-force reads traced, but no matching reply within1.5s on this unit. |
| `D2` selectors03,01 | AB timing reads traced, no matching reply within1.5s. |
| `C3` selector01 | Sensor-control attributes traced, no matching reply within1.5s. |

A timeout does not prove a feature is unsupported. Never guess a get request by omitting a payload from a multiplexed set/get opcode. `gimbal_telemetry.query` contains only traced read requests.

84 payload fields:

- 0..11: six signed angles in the order above, /10.
- 12/13/14: tilt/roll/pan motor-torque raw bytes. Physical units and signedness are unresolved; the SDK loads unsigned bytes.
- 16: raw work mode.
- 17..18: unsigned BE16 voltage /1000.
- 19 low nibble: total battery bars;20 low nibble: filled bars;20 high bit: charging.
- 21: sleep raw;22: overload raw;23 high bit: remote-connected flag.

The encoder pan wraps around±180°. Unwrap it before estimating speed. This is an internal mechanism angle, not a global compass heading. Gyro pan changed substantially while encoder pan and the camera were nearly stationary. The SDK itself uses encoder pan in its generic angle getter. Do not build absolute positioning on gyro pan alone.

Observed battery voltage was7.486V and later7.849V, with3/3 bars and charging. The shared SDK voltage-to-percentage fallback uses incompatible single-cell thresholds for this model. Expose voltage and bars rather than a fabricated percentage.

## Local application interface

Run `.venv/bin/python controller_server.py`; open `http://127.0.0.1:8765/`. No external service is involved. The UI remains in the in-app browser. `GET /api/state` supplies current state and the local session token. POST requests require the exact local Origin and X-Control-Token.

| Route | Request / behavior |
|---|---|
| `/api/connect`, `/api/disconnect` | Own the BLE connection; disconnect stops motion first. |
| `/api/diagnostics` | Sequential traced read requests, decoded/raw results in state and journal. |
| `/api/live/start` | Optional profile `legacy`, `deadline_ack`, `deadline_no_ack`; opcode `67`,`6e`,`68`; telemetry boolean; test_mode `current` or `pan_follow`. Returns live_id. |
| `/api/live/update` | Session id, increasing sequence, pan `value`, tilt; integer values±50. |
| `/api/stop` | Invalidates live session, interrupts writer, sends zero requests. |
| `/api/move` | Existing bounded pan pulse, duration≤0.5s, magnitude≤50. |
| `/api/position-probe` | Direction exactly±1, nominal one-degree request with brief telemetry recording. |
| `/api/vision/*` | Calibration, tracking, reference, camera alias and sample operations. |

The browser's tracked-test controls stop on missing, ambiguous, or older-than500ms pose data. The backend independently expires live control after350ms without a heartbeat and limits holds to10s. A Bluetooth write can add up to its0.5s timeout. Camera guards apply to tracked tests; manual joystick control does not require the camera.

The regular joystick retains its prior mode behavior. To reproduce sustained pan, use the tracked test's **Pan Follow, then restore** option. The default stored mode is left at All Lock. A future production controller should select and restore mode deliberately for each supported motion type.

## Remaining work

We have mapped the useful transport, commands, feedback, and a substantial portion of settings. Full firmware behavior is not exhausted. The remaining questions require additional controlled experiments, rather than pretending SDK names prove device support:

1. Validate pan/tilt/roll mode combinations and separate mode-switch settling from commanded motion.
2. Calibrate raw velocity versus measured speed across signs and loads; characterize deadband and stopping distance.
3. Establish accurate position commands or build encoder-feedback positioning with explicit wrap handling.
4. Validate91 points, angle units, start/stop semantics, and whether any reference persists across power cycles.
5. Compare another physical load and a session without the remote when that becomes possible. The user confirmed the remote cannot currently be turned off separately.
6. Characterize gyro-pan drift/reference behavior without resetting calibration blindly.
7. Identify remaining settings replies and metadata fields. Firmware update, reset, and calibration-write paths have not been exercised.

Native acceleration, jerk control, exact world-frame absolute positions, and firmware-wide completeness remain unproven. Host-generated easing and encoder feedback provide a practical route to those app-level features without claiming an undocumented firmware API exists.

## Additional live readback and roll validation

The newer axis-probe tests verified signed roll velocity in the third int16 field. Pan, tilt and roll remain logical command labels; the three SDK encoder channels are mechanical readings and show cross-coupling. See CAPABILITIES-2026-10-26.md for the measurements rather than swapping labels.

Product info53/date54 and remoteCB selectors1/2/3 now have live responses. CB0/11 remain unanswered. The complete read query allowlist, raw payloads and decoded values are exposed in diagnostics; coverage is summarized separately from errors. research/sdk-field-catalog.csv lists resolved offsets and explicit unknowns, and research/sdk-inventory.csv indexes the shared library without claiming universal device support. No torque/compliance experiments were performed in this follow-up.
