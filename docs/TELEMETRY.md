# Tier 2 measurements and Tier 3 teaching preparation

Implemented in software; not yet validated on the assembled rig. Open Poses → Teach / measurements, or Settings → Measurements. Simulation bench and Connected rig have separate sessions, references and calibration. Neither session enables recall or base motor output.

## Try the teaching workflow

Start the simulation bench, hold still for about one second, establish a reference, then teach a named pose. Roll or turn, hold still and capture another pose. Freeze feedback, reboot or inject an encoder fault to exercise recovery. Fresh feedback does not silently restore a lost reference. End the demo when finished.

Hardware teaching requires fresh wheel and gimbal readings, a measured calibration tied to the connected rig, a valid reference and a stationary sample window. The saved pose contains raw measurements, calibration and reference IDs, and estimated base position. Camera orientation remains unavailable until joint-to-camera calibration is established. Scene Set Home is separate from this physical reference.

The library lives in private `.measurements/library.json`, with atomic replacement and a previous-save backup. It survives restart; references do not. Export and recovery controls preserve the original file when storage is damaged. Simulated captures remain explicitly labeled simulation.

## Integrated frame and host authority

Firmware emits JSON with `telemetry: 1`, `rigId`, per-boot `bootId`, monotonic `sequence` and `uptimeMs`, `wheels.left/right`, and `gimbal`. Each wheel contains signed unwrapped `count`, continuity `epoch`, `valid`, `ageMs`, and optional 12-bit `raw`. Gimbal contains `valid`, `ageMs`, and signed raw `encoderTenths` / `gyroTenths` arrays in tilt, roll, pan order. These are mechanical feedback, not calibrated world camera angles.

The bridge assigns source and reception time; the device cannot claim a browser simulation is hardware. `measurements.py` validates frames, integrates differential-drive odometry around the axle and applies the measured camera offset. Clock domains are never subtracted. Receipt gaps over 500 ms, sensor age plus receipt age over 250 ms, reboots, continuity changes, reordered samples, implausible counts and sensor faults invalidate the reference. Lift/slip has an explicit invalidation control. These teaching thresholds are not proven motor stopping deadlines.

Calibration includes independent signed metres/count, track width, axle-to-camera offset and a maximum wheel speed used to reject implausible counts. Nominal 80 mm wheel dimensions are estimates until measured under load. The travel calculator derives scales from a measured forward run and both signed count deltas. Geometry remains editable for different tripod leg extensions.

## Firmware preparation

`Measurements.h` polls existing raw gimbal feedback and reports unavailable wheels by default. Build with `-DRIG_WHEEL_TELEMETRY=1` only after checking the actual harness: AS5600 left uses SDA21/SCL22, right SDA32/SCL33, separate I²C buses at 50 kHz. Magnet health and continuity are checked. `EncoderCounter.h` unwraps 12-bit readings; a gap over 200 ms resets continuity. Speed/calibration must prevent half a revolution between samples, or unwrapping becomes ambiguous.

An optional `RIG_CAPTURE_PIN` enables a debounced external button after the pin assignment is reviewed. BOOT remains Stop. `captureEvent` is deduplicated by the bridge, which saves only through the same stationary gate and acknowledges `TEACH_RESULT <event> SAVED|REJECTED`. Reconnecting does not replay an old button press. The result is included in telemetry for future status display. OLED output is not implemented.

Both default and encoder-enabled builds use the existing 3 MB application partition. Compilation and host tests are preparation, not evidence of working sensor wiring. No firmware was flashed in this batch. Base drivers and physical recall remain disabled.

## Bench sequence

Record each test with firmware commit, wiring revision, wheel diameter, axle spacing, axle-to-camera offset, load, surface and raw journal. Tripod geometry is adjustable and must be measured for the current setup.

1. Verify disabled drivers at boot and independent Stop. Confirm the recorded pin map in APP.md against the actual harness before enabling a motor.
2. Turn each wheel by hand in both directions. Record counts per revolution, signs, wrap behavior and I²C health for both encoders. Confirm one encoder cannot masquerade as the other.
3. Measure effective travel with the installed 80 mm wheels under load. Repeat straight and pivot moves, then quantify slip and repeatability on the intended floor.
4. Read timestamped raw gimbal joints while using the on-gimbal stick. Determine axis signs, wrap, cross-coupling and calibration before exposing measured camera orientation.
5. Disconnect each encoder; freeze/reorder feedback; reboot; declare lift/slip. Verify physical reference becomes invalid and teaching/recall is blocked with a specific recovery action.
6. Test Stop, browser loss, bridge loss and USB/Wi-Fi loss independently of video. Measure command-to-stop and actual stopping distance. Check stale status and motor/encoder disagreement.
7. Repeat Wi-Fi tests while BLE control and Pixel video are active. Try a second controller; it must not acquire simultaneous motion ownership.

Exit requires recorded physical evidence. Passing simulation or socket tests does not close Tier 2. Only then begin stationary pose capture and bounded recall in Tier 3.
