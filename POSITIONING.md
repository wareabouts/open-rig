# Encoder-feedback pan positioning

Implemented and tested on 2026-10-26. Run `.venv/bin/python controller_server.py` and use the “Move to a pan angle” card at http://127.0.0.1:8765/.

## Controls and behavior

Enable the camera, start tracking, and read the current encoder angle. Enter an absolute encoder target within 10° of that reading, a raw speed limit (5–50), and Linear or Smooth easing. The ±3° buttons prepare a target without moving. Move starts the feedback loop; Stop positioning or Space interrupts it. The angle wraps at ±180° and is not compass heading. Speed is a raw command limit, not degrees per second.

`pan_position.py` owns the positioning task. It reads opcode 84, unwraps pan, generates a linear or cubic smoothstep reference, and sends bounded opcode 67 velocities with feedforward, position correction, rate damping and slew limiting. The 0.05 degrees/second/raw-unit planning estimate is not a measured calibration. Near-target corrections can depart from the easing curve; firmware also filters commands.

Moves switch to Pan Follow and **leave Pan Follow active**. Early versions restored All Lock before or after the final approach; measured post-stop error then grew to 0.7–1.1°. Those trials are retained, not counted as successful validation. A failed/interrupted move attempts to restore the mode captured at its start. Other settings are verified against the complete 57 reply.

The runner requires fresh valid camera tracking, increasing browser heartbeat sequences, and encoder replies. Limits: ±50 raw, 10° requested displacement, 13° encoder travel guard, 10 seconds of driving, 350 ms heartbeat lease, 300 ms reply timeout, 600 ms server camera freshness. Preparation and post-stop verification extend wall-clock duration beyond the driving limit. Cleanup attempts five zero writes. Bluetooth loss or process termination still prevents guaranteed delivery.

Success requires post-stop mean encoder error ≤0.5° and final sample spread ≤0.3°. Sixteen readings are taken after zeros; the last four determine the endpoint. Reported hundredths are averages of 0.1° readings, not 0.01° sensor resolution. “Reached” means encoder tolerance, not independently certified optical accuracy.

## Live validation

All physical actions used the in-app browser and local camera tracking. Main journal: `runs/20261026T213955.623389Z-status.jsonl`. Saved camera images are referenced by its vision records. `research/analyze_positioning.py` produces `runs/positioning-analysis.json` using averaged rotations over 0.6-second endpoint windows.

The first four completed Pan Follow trials covered smooth ±3° at raw40, linear −5° at raw50 across the ±180° boundary, and smooth +2.1° at raw30 across the boundary. Encoder errors were +0.075°, −0.05°, +0.05°, and 0.00°. Alex then reported touching/rotating the laptop during these tests. Their camera measurements are **confounded and excluded from physical accuracy conclusions**.

After Alex left the laptop stationary, a smooth out-and-back test at raw40 produced:

| Trial | Requested encoder change | Final encoder error | Camera rotation magnitude |
|---|---:|---:|---:|
| Out, target −174.1° | +3.0° | +0.10° | 4.24° |
| Back, target −177.1° | −3.3° | −0.10° | 4.23° |
| Linear, raw50, target −174.1° | +2.9° | +0.10° | 4.03° |

The final linear trial consumed the 10-second driving budget before post-stop verification passed; total duration was 13.07 seconds. Passing the endpoint check does not imply the reference trajectory was followed precisely. See `output/encoder-positioning-tests.png`.

Camera return-to-start difference was 0.101° using averaged 3D marker rotations. This supports short-range repeatability in this setup; it does not establish absolute angular accuracy. The optical/encoder scale disagreement remains unresolved. Possible contributors include pose/calibration error and the relationship between the mechanical encoder frame and marker rotation. Do not fit or apply a scale correction from this single pair.

An additional run stopped on an actual encoder feedback timeout. Explicit Stop and stopping tracking were also exercised live: both produced stop requests, zero writes, verified mode restoration, and Ready state. These trials were interrupted near the end of their short trajectories, so they do not establish worst-case high-speed stopping distance. Camera tracking loss disables another move until tracking resumes.

45 automated tests pass, including wrapping, simulated lag in both directions, value/travel limits, stale camera and heartbeat rejection, feedback timeout cleanup, user stop guards, and late-completion heartbeat handling. Simulation is not a substitute for the physical evidence above.

## Remaining work

Calibrate physical pan scale with more stationary-camera samples and a larger/multi-marker target, characterize speed against encoder rate, and validate easing shape and stopping distance over a wider safe range. Positioning is currently pan-only. There is no assertion that native absolute-position or acceleration commands have been decoded.
