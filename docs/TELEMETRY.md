# Tier 2 telemetry and bench gate

Status: contract preparation, not implemented wheel firmware. Settings includes a clearly marked telemetry demo that exercises fresh, stale, reboot and encoder-fault states. The demo's wheel counts are synthetic examples, not odometry or encoder observations.

## Proposed integrated frame

Schema 1 supplies `source` as `hardware` or `simulation`, a per-boot `bootId`, monotonic `uptimeMs`, wheel counters, raw gimbal readings, physical-reference validity and faults. The desktop bridge stamps `receivedAt` from its monotonic clock on reception. Device and browser clocks must not be subtracted from each other. The browser adapter translates arrival age into its own monotonic clock. Current USB protocol 3 status is not this measured-pose frame.

- Wheel data: signed, unwrapped integer left/right counts; counts per revolution; sample time; encoder health. Counters do not reset when the planner changes its scene origin.
- Gimbal data: raw values with units and per-channel sample ages. Preserve mechanical joint readings separately from any calibrated camera orientation. `null` means unavailable, never zero.
- Physical reference: validity, reference ID and invalidation reason. A new boot, stale measurements, slip/lift declaration or encoder fault disables teaching until a new reference is established.
- Estimated pose: source readings, calibration ID and estimation time. Keep this separate from planned and commanded poses. Do not put the browser's simulated pose into a hardware frame.
- Frames older than 1.5 seconds are stale in the diagnostic prototype. Final motion deadlines need measured stopping evidence, not this UI threshold.

The existing firmware reports status, raw joystick outputs, uptime and Wi-Fi state. It does not yet report wheel feedback or calibrated joint orientation. The browser diagnostic demo does not enable teaching or motion when it says ready.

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
