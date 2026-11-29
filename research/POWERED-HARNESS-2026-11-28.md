# Powered harness test — 2026-11-28

Downloaded from ESP32 after operator disconnected battery and buck OUT+.
Firmware source: cc6a0ba, powered-guided-v1 with final manual_push stage.
Local raw evidence: runs/powered-download-20261128-192829/powered.jsonl.
Export length validated: 85,403 bytes; no malformed JSON lines.
SHA-256: 8d1d4dfadb60ef6566b729ebd3ed8fc46d20d9df20234f41a26ceb2d81808a1b.
Board log remains intact; no erase, re-arm or firmware upload performed.

## Results

414 paired frames / 828 encoder readings: zero read failures, zero magnet-health
flags, maximum sample gap 50 ms. All recorded test stages share one boot ID;
subsequent boot_after_run events occurred after the last result. No recorded
buffer overflow. Idle readings were unchanged across approximately ten seconds.

| Stage | Commanded pulses per active side | Left sampled net counts | Right sampled net counts | Result |
| --- | ---: | ---: | ---: | --- |
| Left A | 100 | +124 | 0 | pulse_limit, normal completion |
| Left B | 100 | -124 | 0 | pulse_limit, normal completion |
| Right A | 100 | 0 | -117 | pulse_limit, normal completion |
| Right B | 100 | 0 | +116 | pulse_limit, normal completion |
| Both A | 200 | +247 | -233 | pulse_limit, normal completion |
| Both B | 200 | -247 | +233 | pulse_limit, normal completion |
| Stop button | 800 | +1031 | -1004 | stop_button_not_tested, locked |

The stop test exhausted its pulse allowance without observing a button closure
during movement. This does not establish a defective switch: button presses
successfully advanced earlier stages. A press during movement must still be tested.
The run has no complete marker and never entered manual_push.
Operator explicitly reported not pushing the rig and being confused by prompts.
Do not count manual recording, taught poses or playback as tested.

## Interpretation and next steps

Both encoder channels responded to their intended motors and reversed signs when
commanded direction reversed. The inactive channel stayed still in individual-leg
stages. Opposite left/right raw signs are not a forward-direction calibration.
The short-step left/right sampled travel differs by approximately 6%; the longer
stop-stage difference is smaller. Samples do not bracket every commanded pulse,
and enabling/settling motion may precede the first sample. Do not infer a gear
ratio mismatch or missed steps from these deltas alone.

Pulse timing is diagnostic-grade: recorded largest gaps were 15.134 ms for one
100-pulse/s stage and approximately 9.55 ms for nominal 200-pulse/s stages. These
logs validate basic response, not cinematic timing or a measured speed limit.
There is no battery voltage, current, temperature, load/torque or floor-distance
measurement in this run.

Next diagnostic should clearly distinguish a start press from a second press
WHILE MOVING, allow retry of a missed stop demonstration after motors disable,
and give the independent manual recording test an explicit floor-placement and
PUSH NOW prompt. Preserve the archived run. Repeat only unverified stop/manual
checks before floor-driving or taught-path playback tests. Manual recording must
not be called successful solely because its timer expired; report observed travel.
