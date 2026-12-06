# Motion investigation, 2026-10-26

## Result

The approximately three-second slowdown is strongly associated with **All Lock mode2** on this X3 SE. Changing to **Pan Follow mode0** allowed the same0x67 pan input to keep moving through six seconds. Returning to All Lock reproduced the plateau. Pan Follow also sustained the opposite direction. Every temporary mode change restored the original sixteen settings bytes exactly.

This establishes a useful operating condition; it does not expose the internal firmware mechanism. The attached remote could not be turned off separately, so remote interference has not been independently excluded.

![Measured comparison](../../output/motion-investigation.png)

## Cadence comparison

Official capture `hohem-pan-video-2026-10-26.pklg` contains 237 0x67 writes, all ATT0x52 without response. Median interval60ms, min42ms, p9561ms, max78ms. These are HCI capture intervals. Our controller numbers below are application write-attempt times, not on-air measurements.

Three +50 four-second holds in All Lock, same mounted marker:

| Profile | Median interval | Maximum interval | Early camera slope,0.5–2.5s | Late camera slope,2.5–4s |
|---|---:|---:|---:|---:|
| Original acknowledged +60ms delay |90.2ms|104.7ms|−2.053°/s|−0.283°/s|
| Scheduled60ms, acknowledged |60.0ms|88.8ms|−2.047°/s|−0.103°/s|
| Scheduled60ms, no acknowledgment |60.0ms|61.2ms|−2.062°/s|−0.098°/s|

All reached roughly five degrees before plateauing. No negative control was sent. A small return after zero was visible. The result rejects cadence/acknowledgment choice as the main explanation under these conditions.

Evidence: `runs/20261026T204623.822001Z-status.jsonl`, `runs/cadence-analysis.json`, `runs/cadence-analysis.csv`. Earlier camera frames were reprocessed with subpixel corner refinement; stationary noise was about0.05–0.09°. Live tracking now uses the same refinement.

## Command comparison and feedback

Traced and then queried0x84,34,35,49. All responded. Running state supplied encoder and gyro angles, voltage, battery bars, charging, mode, torque raw values, and remote/sleep/overload flags. Versions decoded as BLE1.003.001 and gimbal6.011.36.

Dedicated joystick0x6E responded to short and four-second holds, followed by its own five zero packets and the existing67 zeros. In All Lock:

- −50: encoder moved across the180° wrap by roughly8.3°, then plateaued near3s.
- +50: encoder changed about−6.1°, then plateaued near3s.
- Camera independently showed the same shape.
- 0x68 +50 for six seconds produced no clear motion above about0.2° variation. Scale, deadband, and support remain unresolved.

Gyro pan drifted while encoder pan remained nearly constant during idle periods. This was present in raw84 replies; it was not created by the Python decoder. Encoder readings must be unwrapped before differencing. The SDK's generic angle getter also chooses encoder pan rather than gyro pan.

Evidence: `runs/20261026T204810.553148Z-status.jsonl`, `runs/20261026T204932.052903Z-status.jsonl`, `runs/opcode-analysis.csv`. The original `research/analyze_reversal.py` command-values summary is specific to67 and should not be used to infer missing writes for6E/68; journals retain all writes. `research/analyze_motion_lab.py` supports all three.

## Settings and position probes

The read-only settings inventory was exercised once.57 confirmed mode2, pan joystick speed5, tilt speed3, both direction flags0, and follow-speed mode index1.56 answered but is kept raw because its parser/schema differs from57.9A offset selectors1/3 returned three zeros; tone selector9 returned1. C1 returned speed raw50 and time0. Follow-speed/custom-follow/motor-force, AB timing, and sensor-attribute getters had no matching reply within1.5s. That is not a definitive unsupported classification.

Nominal+1°6C produced about+1.8° settled camera change; nominal−1° produced a brief negative encoder change, then returned close to its starting orientation. Therefore those probes establish responsiveness and direction, not accurate position control. This corrects any impression from the progress update that both directions had already been validated as precise moves. Recorded initial/final67 zeros and the All Lock operating mode may influence settling; further isolated position tests are needed. The vendor's panorama cancel recenters, so no stationary position-cancel guarantee is offered.

Evidence: `runs/20261026T205426.779765Z-status.jsonl`.

## Work-mode and input-pattern comparisons

Fresh57 settings were read,7C changed only mode to0, and57 verified it. After each hold and zeros,7C restored mode2 and57 matched the entire original settings payload.

Six-second0x67 tests, original acknowledged cadence, telemetry sampled roughly every0.3s:

| Test | Mode | Early encoder slope,0.5–2.5s | Final two-second encoder slope |
|---|---|---:|---:|
| +50 constant | Pan Follow |−5.886°/s|−2.935°/s|
| +50 constant | All Lock |−2.420°/s|−0.024°/s|
| −50 constant | Pan Follow |+4.059°/s|+2.584°/s|
| Alternating +49/+50 | All Lock |−2.041°/s|−0.031°/s|

Pan Follow has a substantial initial transient, so these measurements are not a simple raw-value-to-speed calibration. Both camera and encoder confirm continued late motion. Alternating values did not prevent the All Lock plateau, weakening the hypothesis that only identical packets were being ignored after a timeout.

A final six-second Pan Follow envelope used `round(-50 * sin(pi*t/6)^2)`, starting and ending at zero. It produced measured motion and stopped, demonstrating host-generated easing input. It does not establish precise trajectory tracking, acceleration bounds, or a native easing field.

Evidence: `runs/20261026T205748.341642Z-status.jsonl`, `runs/motion-lab-analysis.json`. Reproduce summaries with `research/analyze_motion_lab.py` and figures with `research/plot_motion_lab.py`. All these scripts are offline and send no BLE commands.

## Validation and final state

34 unit tests passed, covering packet framing, known velocity vectors, readback fixtures, query allowlisting, heartbeat/hold deadlines, stale updates, stop behavior, cadence scheduling, mode restore including failure paths, calibration/tracking, and bounded position probes. Live tests ran through the in-app browser with the Mac camera, not Chrome. Test recording ended and the gimbal was left stopped in its original All Lock mode. Saved calibration and raw evidence are retained.

The controller remains a motion lab. The next useful engineering step is a deliberate mode policy plus encoder-feedback motion control, with separately tested pan/tilt/roll behavior and calibrated stopping distance.
