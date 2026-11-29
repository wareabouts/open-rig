# Stop-button and manual-push follow-up — 2026-11-28

Firmware: stop-push-v1, source commit f7bcfa5. User confirmed both tests performed,
battery and buck OUT+ disconnected before USB download.

Evidence: runs/powered-download-20261128-193641/powered.jsonl and summary.json.
Export length validated: 59,678 bytes; no malformed lines.
SHA-256: 3cd9c2267c2ca068ce90333673b1d8dd86462fc0fcb8a79ae783e923ecaf8640.
Logs remain on the board. No firmware, motor or erase commands were sent.

## Results

Both stages completed on the first recorded attempt, on one boot, followed by a
complete marker. Subsequent boot_after_run entries follow completion.
294 paired sample frames / 588 encoder readings, zero read failures, zero magnet
health faults, zero buffer overflows; maximum sample interval 50 ms.

### Stop button

Result button_stop_observed after 173 commanded pulses per motor, below the
800-pulse allowance. Both encoders moved before stopping; sampled net changes
left +207 and right -220 counts over 35 frames spanning 1.700 seconds.
Firmware disables both drivers on observed contact closure before saving logs.
This verifies a stop input was handled during motion, not measured contact-to-stop
latency or physical braking distance. There is no post-stop settling trace.
Maximum pulse gap was 15.182 ms at a nominal 10 ms period; diagnostic timing only.

### Manual push

Result manual_saved_by_button, zero commanded pulses. Drivers are disabled by
this firmware throughout manual recording. 259 frames span 12.899 seconds.

| Encoder | Net unwrapped counts | Accumulated travel | Unwrapped span | Largest sample-to-sample change |
| --- | ---: | ---: | ---: | ---: |
| Left | -2896 | 11556 | 6768 | 147 |
| Right | +4931 | 19139 | 11818 | 211 |

Both encoders show positive and negative changes, including five raw-angle wrap
crossings each. Largest observed increments are well below the 2048-count
half-turn ambiguity boundary. This supports continuous slow manual recording;
sampling cannot exclude unseen faster full turns between observations.
Movement was substantial, not stationary jitter. Differing wheel travel during
manual turns is expected; no claim is made about the exact path pushed.

## Milestone and next step

The previously unverified stop-button and manual-encoder recording checks now
have successful hardware evidence. Offline persistence also survived power removal.
These are the inputs for teach-pose recording, not a demonstrated XY route or
repeatable playback. Do not convert encoder counts to ground distance using only
80 mm wheel diameter until encoder location and the drivetrain ratio are confirmed.

Next: measure mounted wheel direction signs, counts per wheel revolution,
effective wheel diameter and adjustable axle geometry; then integrate live
odometry and pose capture with the planning UI. Validate a short low-speed floor
move and a return-to-start test before relying on taught-path playback. This run
contains no battery voltage/current, torque or slip measurements.
