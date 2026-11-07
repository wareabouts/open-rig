# Angle scale, axis tests, and timeline

## Angle disagreement

The original fixed-camera test is reproducible offline: encoder travel 3.100°, marker pose rotation 4.242°. The Python parser matches the vendor's X3 SE branch: signed big-endian pan at payload10, divided by10. Native parser0x1996f0–0x199710 and named getter0x15bd04 agree. No alternative scaling was found.

`research/check_angle_scale.py` re-solves the same captured corner coordinates. Saved calibration, reduced distortion models, and calibration on separate halves of the21 views give4.21–4.25°. Deliberately scaling focal length by0.8–1.2 gives4.16–4.29°. ITERATIVE PnP gives4.36° versus IPPE4.24°. Lens-calibration parameter choice does not explain the full1.14° disagreement.

`research/check_corner_methods.py` re-detects the same saved images with different ArUco corner methods. No refinement gives3.403°, SUBPIX4.242°, CONTOUR4.191°, APRILTAG4.190°. This establishes roughly0.84° sensitivity to corner localization in this capture. It does not prove the unrefined answer is correct. The live estimator remains unchanged; selecting a method merely because it matches the encoder would bias validation.

New stationary-laptop tests include an8.225° encoder movement measured9.426° optically, and faster pulses with much closer agreement. The ratio is not constant. Alex measured both marker dimensions and confirmed flat mounting. Print aspect ratio and visible bowing are therefore not the leading explanation.

Current conclusion: no evidence of a simple decoder-scale bug; substantial single-marker optical uncertainty is demonstrated. Pose/view dependence is the leading explanation, but absolute physical angle accuracy is not established. A larger rigid multi-marker board or an independent angular reference is needed to separate remaining marker-pose bias from mechanical encoder nonlinearity. No scale correction has been applied.

Evidence: `runs/20261026T213955.623389Z-status.jsonl`, including the new8° trials; `runs/angle-calibration-differential.json`; scripts under `research/`.

## Axis and speed characterization

New camera-guarded finite probes are recorded in `runs/20261026T215630.406259Z-status.jsonl`. `research/analyze_axis_probes.py` reports averaged optical endpoint rotations. Values include settling and are not steady-state speed calibrations.

| Command | Duration | Encoder change | Camera rotation magnitude |
|---|---:|---|---:|
| Roll +20 | 0.5s | SDK tilt +0.7°, roll −0.1° | 0.63° |
| Roll −50 | 0.5s | SDK tilt −1.5°, roll +0.1° | 1.54° |
| Tilt +50 | 0.5s | SDK roll +0.6°, tilt −0.2° | 0.71° |
| Tilt −50 | 0.5s | SDK roll −0.7°, tilt +0.2° | 0.86° |
| Tilt +100 | 0.5s | SDK roll +1.1°, tilt −0.4° | 1.14° |
| Pan +50 | 0.5s | pan −1.2° | 1.7° approximately |
| Pan +75 | 0.5s | pan −2.2° | 2.29° |
| Pan −100 | 0.5s | pan +3.3° | 3.28° |
| Pan +100 | 1.0s | pan −6.3° | 6.57° |

Roll produced optical rotation mainly around camera Z; tilt mainly around camera X. The SDK-labeled encoder tilt/roll channels respond crosswise in this posture. Preserve those original labels in raw telemetry, rather than silently swap them globally. They may describe mechanical motor frames; full axis mapping across postures is not verified. This is why timeline playback currently uses only pan.

Continuous joystick holds remain capped at50 raw and now require camera/encoder guards. Select Pan + tilt or Pan + roll. Holds stop on10° pan or4° other encoder travel from their starting pose, loss of tracking/feedback, overload, expired heartbeat, release, or10 seconds. Faster measured pulses allow pan/tilt up to100 raw for at most1.5 seconds; roll remains50 raw and0.5 seconds. These are test limits, not the gimbal's rated maximum speed. No mechanical limits were intentionally reached.

## Timeline and teaching

The existing top controls now contain the joystick, pan-target settings, and measured pulses. A timeline beneath them supports2–8 pan keyframes over0–7 seconds, a10° span, editable time/angle fields, draggable points, and draggable monotone cubic Bezier handles. Keyframe drafts persist in browser local storage. Invalid keyframes are highlighted with specific correction instructions. Playback validates independently in Python and follows one continuous reference with encoder feedback; preparation and final settling add time. It does not promise frame-accurate arrival when the motor cannot follow the requested timing.

Capture current pose reads all three SDK encoder fields. Pan is the playback axis; saved tilt/roll fields remain reference metadata. This supports joystick-based teaching now. Native0x91 also has a traced capture-current-point path, but its playback semantics are not validated here.

No verified motor-release, compliant-control, or zero-torque command was found for this X3 SE. The native SDK exposes motor-force configuration and shutdown, and telemetry exposes sleep status. None proves that motors can be released while preserving usable live encoders and a controlled re-enable. Motor-force zero is not assumed to mean motors off. No force, sleep, shutdown, calibration, or firmware command was sent.

Hohem's [X3-series guide](https://hohemtech.zendesk.com/hc/en-001/articles/36382711392669-All-about-iSteady-X3-series) describes follow modes and motor-strength choices, but does not establish a teach-by-hand release mode. Follow modes track handle movement; they are not motor-off modes. Do not force the mounted cradle against powered motors as a substitute for an unverified command.

## Graph editor and SDK expansion, afternoon follow-up

The graph now displays the selected keyframe's incoming and outgoing Bézier handles directly on the time/angle plot. The separate normalized curve canvas is removed. Axis scaling remains fixed while dragging. Playback animation uses requestAnimationFrame and a monotonic interpolated clock; encoder measurements remain discrete. `node research/test_timeline_clock.cjs` demonstrates the former backward jump (0.15 → 0.11 seconds) and verifies the replacement. This is a display regression test, not a claim that physical motor trajectories have no ripple.

Timeline length is editable from 1 to 60 seconds and is sent to the backend. After the last keyframe the reference holds the last position until the selected end time. The backend permits up to 60 seconds of trajectory plus 3 seconds of correction, followed by stop/settle verification. Existing 10° span and ±50 output guards remain. Playback reports why it is disabled beside the controls, highlights invalid keys, and provides Fit span to 10° and Start path here. The latter shifts the path to the current measured angle without commanding movement. Drafts and length persist locally.

Joystick and timeline operation no longer require camera tracking. The joystick still requires encoder replies, checks overload and per-hold travel, and retains release/focus/heartbeat/time stopping. Measured axis probes and the separate single-target positioning experiment still require tracking. A live camera-free joystick +41 hold was tested for 0.6 seconds in `runs/20261026T223653.236619Z-status.jsonl`; release requested stopping and five zero writes were acknowledged. Stop-delivery failure now prevents the position runner returning Ready and requires reconnection; blank timeout exceptions are named.

The nontrivial timeline test in `runs/20261026T223144.520602Z-status.jsonl`, id `ZtGaiRtYUuQMr9y2C4PHLnCH2luxwiAY`, used 0/4/8-second keys at −175.9/−173.9/−175.9°. Measured encoder span was 2.2°, median feedback interval 105 ms, final mean error −0.025°, final spread 0.2°. Total preparation/motion/settling duration was 12.82 s. Camera tracking began after that run started, so it is not a valid full-path optical accuracy comparison. An earlier stationary timeline did not establish path playback; this run did.

Larger tilt pulses in `runs/20261026T223653.236619Z-status.jsonl`: +100 for 1.5 s gave camera rotation 3.671° and encoder changes (SDK tilt −1.4°, roll +4.1°, pan −2.1°). −100 for 1.5 s gave camera 3.718° and changes (+1.4°, −4.2°, +2.0°). Gyro tilt ranged 4.2–7.9° while gyro roll remained 0. This supports a tilt measurement but also confirms multi-joint encoder changes during one logical axis command. No global channel swap is justified.

### Range evidence

Hohem's [official X3/X3 SE specifications](https://www.hohem.com/product/isteady-x3) list **controllable**, not independently measured mechanical, ranges: pan −120° to +210°; roll −195° to +135°; tilt −35° to +45°. Do not apply these endpoints directly to raw encoder readings: the reference zero and joint-to-camera mapping are not established. `cmd_set_gimbal_limit_angle` (0x157898) and its wrappers set user-defined limits/move to stored limits; they are not a read-only factory-range query. Full-range sweeps remain pending confirmation that the close cardboard panel and surrounding setup clear the holder/arm throughout the sweep. No endpoint was established by deliberately stalling against a stop.

### SDK coverage and new fields

`research/sdk-inventory.csv` indexes 313 exported native symbols: 111 command builders, 29 reply parsers, 72 context getters, 68 property exports, 33 capability predicates. This is an inventory of the shared multi-model library, not 313 validated X3 SE features. `research/sdk-field-catalog.csv` records byte coverage and explicit unknowns for the replies relevant to this controller. Full disassembly is cached in `research/native-disassembly.txt`; bounded new traces are in `research/identity-queries.txt`, `extended-replies.txt`, `export-fields.txt`, and `motor-capabilities.txt`.

New read-only queries were traced then tested: product info 0x53, product date 0x54, and 0xCB selectors 0/1/2/3/11 for remote parameters/version/name/serial/state. Their builder sends the selector and eleven zeros. The unit replied to product info/date and remote version/name/serial; remote parameters/state did not reply within 1.5 s. Overall, 16 of 24 diagnostic requests replied. The two remote versions decode to 1.000.001 and 1.001.005; their distinct firmware roles remain unnamed. Product-date payload starts with ASCII 20260427, decoded 2026-04-27, followed by a serial code. Identifiers remain in local diagnostics, not published externally.

Newly resolved meanings: 0x84 payload15 tens digit is AI state (`exportGimbalAIState`, 0x209a58). Its units digit times90 is stored separately but its meaning remains unverified. Payload24..27 remain unknown and explicitly retained. 0x57 payload7 drives `exportAutoRollTurnValue` (0x20af64), true for values ≥2. Motor-force predicates exclude X3 SE from custom per-axis (product0x5000 only) and triaxial (0x5001/0x5002 only) modes. X3 SE therefore takes the scalar force branch: payload5 values0..2 retained, values≥3 default to1. These are SDK interpretations, not new torque or compliance experiments. Bytes4/6/12 of 0x57 remain preserved but unnamed. The 0x56 parser merely caches its payload; its internal fields remain unresolved.

Other unresolved areas include full axis geometry, calibrated speed/acceleration and native position completion semantics, continuous readback subscription, timed-point playback on this firmware, endpoint reference frames, vendor-specific AI/update/activation events, and undocumented commands absent from the shipped SDK. Exhaustive knowledge of the firmware has not been achieved.

Final validation: `runs/20261026T224529.815656Z-status.jsonl`, id `-wZrFJLV7B9B_W9ywpWNAhubMmV3tSs9`, used an edited in-graph Bézier handle, keys at0/4/8s and a12s timeline end. Encoder excursion2.2°, last active sample13.228s including settling-in-position, median feedback interval105.24ms, final error−0.075°, final spread0.1°, camera net rotation0.142°. Total preparation/motion/verification16.60s. The reference held its final value from8s through12s. `runs/graph-editor-validation.json` contains the averaged optical endpoint analysis. This confirms the longer-duration backend path as well as the editor, not exact arrival timing at each keyframe. 59 Python tests passed; JS syntax checks and the deterministic playhead regression passed. Original user keyframe times/angles were restored after testing. Fit span was verified to enable playback for that otherwise15.7° path; it was then undone by restoring those values. Current full-range clearance question remains unanswered at this update.

## Full-range survey after clearance confirmation

Alex confirmed full physical sweep clearance. Tests used the in-app browser and live Mac camera, raw ±50, Pan Follow mode, one axis at a time. New `range_survey.py` stops after 30 seconds, 60° accumulated travel in any encoder channel, a one-second plateau, invalid/jumping feedback, overload, stale camera frames, or the existing 350 ms heartbeat timeout. Marker pose may disappear when edge-on; live frame delivery must continue. Five zero writes follow every run. A plateau is an observed command limit, not proof of a mechanical hard stop.

| Command axis | Observed result | Interpretation |
| --- | --- | --- |
| Pan | Positive-command plateau at pan encoder −33.4°; reverse plateau at −94.4°, reached by traversing the long arc through ±180°. Endpoint difference along that arc is **299.0°**. | Observed range in current posture/mode. Smaller than published 330°; factory reference/mode dependence remains unresolved. |
| Roll | Positive plateau at SDK tilt encoder 281.2°; reverse plateau at 316.0°, reached through zero. Unwrapped endpoint span **325.2°**. | Broad physical roll confirmed by camera, including inversion. Close to published 330°, without asserting equality or hard-stop contact. |
| Tilt | Positive plateau at gyro tilt +25.7°, encoder vector tilt75.7/roll34.9/pan166.4. Negative sweep reached gyro tilt −24.5° before transport failure, with further movement during stop latency. | Lower endpoint NOT established. Do not use −24.5° as a travel limit. Upper plateau is setup-specific. |

Median sampled steady encoder rates for long pan/roll sections were approximately 2.86°/s at raw50. These are quantized feedback estimates under this load/settings, not maximum rated speeds or a full speed calibration. Pan Follow sustained long pan sweeps without the earlier three-second slowdown.

Two important interpretation corrections:

- SDK tilt and roll encoder channels can report values above180° and wrap at0/360°. Pan has shown±180°. A strict all-axis±180° check aborted a tilt test at roll359.8°; the bounded survey validator now accepts these observed ranges, with modular increments and a5° per-sample jump guard. Raw decoder labels/values remain unchanged.
- Roll command primarily changes SDK tilt encoder in this portrait mounting. Tilt changes multiple encoder channels. Gyro roll remained near0 even through physical roll inversion. Do not use gyro roll as a verified holder-roll measurement or globally swap the encoder labels.

Reliability limitation: two downward tilt runs encountered a movement-write timeout, followed by one timeout among five zero writes. The four subsequent stop writes succeeded. Separate Stop requests each then acknowledged5/5, camera showed a stationary target, and clean reconnects succeeded. Two positive tilt return runs,5s and18s, and all subsequent roll sweeps completed normally. No nonzero overload reading preceded these failures. Their cause remains unresolved; do not relax transport timeouts or call them endpoints. `0xEA` payloads `a03000...` and `a03001...` arrived around recovery; association is not causation and their semantics are not yet established. Later source changes preserve the initiating error alongside stop-delivery errors and mark aborted runs as aborted rather than time-budget completion.

Evidence: `runs/20261026T235855.170122Z-status.jsonl` and `runs/20261027T000822.452341Z-status.jsonl`; compact summaries `runs/range-pan-summary.json`, `runs/range-tilt-roll-summary.json`; regeneration script `research/summarize_range_surveys.py`. Camera was active throughout. Original user timeline preserved. Torque/compliance writes remain untested and deferred. The313-symbol inventory/61-field catalog remain an inventory with explicit unknowns, not a claim of exhaustive device support.

## Tilt completion and Bluetooth stall follow-up

Follow-up session: `runs/20261027T002035.706038Z-status.jsonl`. In-app browser and camera used throughout. Original raw±50 command cadence and all timeout/stop protections were retained.

Tilt reached a lower plateau at gyro tilt−50.3° and a repeated upper plateau at+26.0°. Upper repeat differs0.3° from the previous+25.7°. Endpoint span is76.3°. Averaging13 valid camera rotation matrices over two seconds after each settled endpoint, projecting each average onto a rotation matrix by SVD, gives76.964° relative rotation. Thus camera and gyro agree within about0.7° over the broad tilt sweep. These are observed controllable endpoints in the current mounted posture/Pan Follow mode, not factory mechanical limits or a universal absolute reference. The SDK encoder vectors were lower{tilt96.3,roll305.0,pan−144.2}, upper{tilt76.6,roll34.8,pan165.9}. Their coupling makes any single encoder-axis subtraction misleading for tilt.

The same downward path passed both earlier failure locations without a stall. Through endpoint completion,2081 writes completed with no missing acknowledgment and a maximum observed completion latency0.107s. This supports an intermittent transport issue, not a deterministic tilt endpoint or an unavoidable command-rate overload. It does NOT establish that the intermittent bug is fixed.

Offline checker: `python3 research/check_ble_stalls.py runs/20261027T000822.452341Z-status.jsonl` reports4 unacknowledged writes, two movement writes plus the first stop write after each, against5122 completed writes. During those old stalls, camera-processing frame gaps remained≤0.162s and processing≤24ms, arguing against a frozen Python event loop. The unsolicited0xEA a03000/a03001 pair appeared at both recoveries, but also during successful roll and tilt runs. Its presence is not sufficient to explain the stalls, and its semantics remain unknown. No firmware/remote reset or torque writes were attempted.

Controller.write now records elapsed time for completions and explicit write_failed records with exception type, BLE connected state and phase. A timeout names the500ms Bluetooth acknowledgment failure and recovery action in the UI. Timeout duration and five-stop policy are unchanged. Tests remain65 passing. Further root-cause work needs a recurrence with simultaneous HCI capture to distinguish radio/peripheral delay from CoreBluetooth acknowledgment handling; do not claim a speculative fix.

Speed limits: our±50 continuous cap is a local experimental guard. Pan/roll raw50 steady motion≈2.86°/s; prior pan raw100 one-second pulse traveled≈6.3° including transients. The Android X3 SE Fantastic Rotation branch uses roll±280 at100ms cadence, traced in APK-RESEARCH.md. This is evidence of official use, not a tested firmware maximum or physical rate. Signed16-bit encoding bounds are also not motor-speed limits. No maximum angular speed or acceleration is established. Pan/roll raw50 matching0.05rad/s is a scaling hypothesis, not a confirmed general conversion; tilt has different observed response.


## Faster speed characterization, October 26 evening

Completed gradual positive/negative pairs through the in-app browser with live camera tracking, 0x84 feedback and unchanged heartbeat/transport safeguards. Pan levels50/75/100/150/200/280/400/480; tilt and roll also510. Short pulses last min(2.5,350/raw) seconds, followed by five zero writes and settling samples. Tests use30° encoder and35° optical travel guards. Ordinary joystick remains±50. New controls are inside the existing measured-axis disclosure, not another panel.

| Raw magnitude | Pan telemetry magnitude °/s | Tilt gyro magnitude °/s | Roll encoder magnitude °/s |
| --- | --- | --- | --- |
| 50 | 2.98–3.00 | 1.12–1.22 | 2.89–3.03 |
| 100 | 5.30–5.85 | 2.44–2.47 | 5.75–5.85 |
| 200 | 11.11–13.44 | 4.89–4.90 | 11.60–11.65 |
| 280 | 15.79–19.12 | 6.83–6.85 | 16.17–16.18 |
| 400 | 23.74–28.04 | 9.82 | 22.73–22.83 |
| 480 | 24.47–24.62 | 11.83–11.98 | 26.23–26.40 |
| 510 | not tested | 12.22–12.69 | 27.32–28.29 |

Critical finding: tilt+560 moved at−11.35°/s, tilt−560 at+11.14°/s. This fits signed10-bit wrap (560 becomes−464), despite the SDK writing16-bit fields. A partial pan+560 trial also moved opposite the expected direction before a missing telemetry reply aborted it. Exact firmware bit width and boundary511 are not proven; roll wrap was not tested. Separate SDK track-speed code clamps±510. The shared velocity packet builder now rejects magnitudes above510 for all channels, and speed probes abort cumulative motion opposite the expected direction by more than0.8°. Do not test larger values to seek higher speeds. All70 tests pass, including the new boundary and abort/stop tests.

Tilt is approximately0.0245°/s per raw unit. Roll is approximately0.058°/s per raw unit at low/mid values, tapering slightly in the shortest high-speed pulses. Camera fits closely confirm tilt through400 and roll through280 plus the positive400 leg. At480/510 there are too few usable camera frames in the fitting interval for an independent rate fit, although live tracking and optical travel guards remained active. Pan differs by direction and from optical rates (at400, camera23.58/22.55 versus encoder28.04/23.74°/s); do not treat pan encoder rate as calibrated world rotation. Shorter high-speed pulses confound acceleration with steady-state speed, so these are measured pulse rates, not rated hardware maxima or proof of saturation.

Settled travel after Stop: pan400 about0.9–1.4°, pan480 about4.1–5.0°; tilt510 about0.9–1.0°; roll280 about3.0°,400 about4.3–4.4°,510 about5.5–5.9°. This is net settled displacement from the last moving sample, not peak overshoot or measured stop latency; it includes transport, deceleration and possible springback. Pan escalation ended at480 because the bounded pulse gained little speed and much stopping travel. Provisional planning ceiling400 for pan; roll280 is a useful initial fast-motion level, with higher values requiring larger braking margins. No everyday control limit was raised automatically. Accurate positioning needs planned deceleration and feedback, not an abrupt zero at the target.

Two pan trials lost an0x84 reply (one200 attempt, the560 attempt); all five stop writes acknowledged in each recovery. A clean reconnect and repeated200 pair succeeded. These were missing feedback replies, not the prior movement-write acknowledgment stalls. Bluetooth reliability is still unresolved and requires HCI correlation on recurrence. All completed tilt and roll pairs ran without such faults.

Evidence: runs/20261027T004909.982387Z-status.jsonl and runs/20261027T010014.148349Z-status.jsonl. research/analyze_speed_probes.py generates runs/speed-map.csv/json, retaining signed rates, partial completed legs and errors. research/plot_speed_map.py creates output/speed-characterization.png/pdf, excluding failed pairs and the560 reversal from the normal map. The CSV retains that reversal. Fit intervals are included so short fits cannot be mistaken for long steady measurements. Original timeline unchanged; torque/compliance remains deferred.


## Predictive pan braking and tone investigation

Implemented `braking.py` and integrated it into `PanServo` for single targets and timelines. This model is deliberately scoped to the existing raw5–50 pan positioning cap. It reserves d=0.12|v|+v²/(2·15) degrees, plus0.10° target margin, using the filtered encoder rate. At3°/s this predicts0.66° of coast versus measured0.40–0.48°. The120ms delay and15°/s² deceleration are conservative planning parameters, not independently identified motor constants. An inverse stopping-distance envelope limits approach speed; entering the measured-rate braking region sends zero early, bypasses acceleration slew, and clears integral accumulation. Feedback then corrects residual error. Timeline braking targets the next direction reversal, dwell or final key, permitting same-direction intermediate keys to flow through. It does not change authored key times or guarantee exact arrival on infeasible paths. All original travel, heartbeat, feedback and stop protections remain.

Fixed a UI error when starting positioning after a speed probe: the shared result object lacked a target, causing toFixed to throw before the command was sent and leaving controls pending. Position controls now interpret only target-bearing results. `research/test_position_controls.cjs` exercises that transition.76 Python tests pass, including simulated lag/wrap, stop delivery failures, braking in both directions, slew override, and timeline reversal versus same-direction key selection. JS syntax and the UI regression pass.

Live evidence: `runs/20261027T011949.661648Z-status.jsonl`, in-app browser with continuous valid camera tracking. Two linear-reference single-target tests at raw cap50 requested+3° and−3°. Final encoder errors+0.025°/+0.125°, settled spreads0.1° each. Positive test transiently crossed by0.2°, so anticipatory braking is not a zero-overshoot guarantee. Camera averaged endpoint rotations2.290°/2.217° versus encoder displacements+3.025°/−2.875°. Pan encoder-to-camera scale discrepancy remains; these are encoder positioning accuracies, not verified absolute camera pointing errors.

Two10-second out-and-back timelines used keys0/4/8s, angles−162.6/−159.6/−162.6°, then held until10s. Smooth curve: midpoint sample4.063s was0.20° short, final error+0.100°, settled spread0.2°. Linear curve: midpoint4.049s was0.10° short,8s sample7.949s was0.30° short, settled final error+0.125°, spread0.1°. Averaged camera return differences0.026°/0.010° are consistent with returning to the same view, but lie near marker-pose noise and do not establish hundredth-degree optical accuracy. Both runs finished without feedback loss. Preparation and verification extend wall time to about14.7s. These are successful new-controller trials, not a controlled old-versus-new performance comparison. `research/analyze_braking.py` generates `runs/braking-analysis.json` and `output/braking-validation.png`. Original timeline times/angles, smooth curves and7s length restored after tests.

Beep findings: Java LinkPid.GIMBAL_BEEP is p151. Native dispatcher at0x1c0220 maps p151 to getBuffer_tone0x1cbe28, which gets or sets a Boolean using cmd_get_gimbal_tone and cmd_set_gimbal_tone_mode0x155428. Setter builds opcode0x9A, twelve-byte payload09 01 enabled followed by nine zeros. It is an enable/mute setting, not a discovered trigger, pitch, or duration command. exportToneValue0x20b030 converts the stored tone byte to Boolean. Current read-only diagnostic returned aa551200009a090100000000000000000000b6ff at01:23:40Z, tone_raw1, enabled. No tone-setting write was sent, so setter acceptance on this unit is not yet experimentally verified.

There is also app-generated audio: fn/I.java:251–284 uses Android MediaPlayer for beep/camera_shutter_record_start.wav, camera_shutter_record_end.wav and camera_photograph.wav. CameraActivityKt.F3 permits shutter sound in panorama photo mode, and its takePicture path calls that player. Thus a panorama sound may come from the phone/Mac rather than the gimbal. This is Android implementation evidence, not proof of the source of the sound Alex heard on macOS. No standalone physical "beep now" command was found in the investigated SDK path. Enabling tone is distinct from triggering a sound; do not send unrelated movement/centering commands to make a beep.


## Pan angle ladder and gyro cross-check

October26 evening continuation. Eight successful nominal3° moves covered four intervals from−169° to−157° in both directions, using raw50 linear positioning, the in-app browser and valid camera tracking. Endpoint estimates average one second of valid poses; actual settled encoder displacements, not requested3°, form the denominators. Other encoder channels stayed near SDK tilt86.9°/roll9.7°. Endpoint reprojection residuals were below0.10px for every ladder leg. The previous assumption that camera pose error was the leading explanation is now incomplete.

| Approximate encoder interval | Camera/encoder, increasing | Camera/encoder, decreasing | Gyro/encoder, increasing | Gyro/encoder, decreasing |
| --- | --- | --- | --- | --- |
| −169 to−166 | 0.916 | 0.843 | 0.961 | 0.948 |
| −166 to−163 | 0.736 | 0.848 | 0.745 | 0.746 |
| −163 to−160 | 0.756 | 0.684 | 0.738 | 0.746 |
| −160 to−157 | 0.832 | 0.781 | 0.825 | 0.798 |

Gyro ratios come from fitting gyroPan=a·encoderPan+b·time+c over each complete move/settle interval, with unwrapped angles. Current fitted drift0.016–0.049°/s and residual RMS0.05–0.08°. These are separate telemetry channels, not proven independent sensors or an absolute calibrated reference. Drift is material; raw gyro endpoint subtraction is not valid. A supplementary fit of the last1.5 stationary seconds is noisy at0.1° quantization and is retained as a sensitivity check, not substituted as ground truth.

Replaying the earlier213955 journal also gives corroborating gyro motion. The original3.1° encoder move at−177.1 to−174.0 has camera4.272° using one-second averaging, gyro/encoder1.309, fitted gyro drift−0.685°/s. Nearby repeats give gyro ratios1.292–1.305. Earlier broad moves give gyro1.148/1.182 versus camera1.143/1.138 per encoder degree. Thus camera calibration alone does not explain the discrepancy, and there is no universal encoder-to-physical-angle multiplier. The most supported working explanation is a nonlinear relationship between the firmware's reported pan encoder coordinate and actual holder yaw, with additional optical corner bias. Sensor calibration, firmware coordinate mapping and mechanical kinematics are not yet separated. Native byte decoding still matches the SDK; no decoder or scale change was made.

Two PnP solvers on identical corners agree within about0.03° in the current ladder. Re-detection from saved frames with NONE/SUBPIX/CONTOUR/APRILTAG changes some endpoint rotations by several tenths of a degree; this explains residual optical uncertainty, not the reproducible gyro/encoder slope pattern. Choosing the corner method that matches the encoder would not establish correctness. No estimator change was made.

An attempted extension toward−172° stopped at about−170.5° when marker tracking became intermittent. Screenshot showed the holder clamp overlapping the marker's right edge at that view; reprojection error rose to about1.29px amid lost detections. That aborted run is excluded from the endpoint analysis. A bounded half-second left pulse returned toward the last clear view, then a camera-guarded position move returned to−163.175°. Gimbal stopped/Ready, tracking valid. No safety guard was relaxed. Saved camera-frame recording was then turned off.

Next discriminating test requires a different camera viewpoint with the gimbal/base left untouched. Alex has been asked to slide the whole laptop10–15cm sideways without changing the lid angle, keep all marker edges visible, and reply when stationary. Do not send dependent motion until that reply arrives. Repeat the same−163/−160 interval in both directions after the view change. The clamp/marker arrangement also limits broader autonomous optical mapping; a fully exposed larger rigid target is needed for further viewing angles. This is a physical setup dependency, not a request to authorize routine testing.

Evidence remains runs/20261027T011949.661648Z-status.jsonl. Replayers: research/compare_pan_views.py, compare_pan_gyro.py, compare_pan_corners.py. JSONs runs/pan-view-comparison.json, pan-gyro-comparison.json, pan-corner-comparison.json, pan-angle-ladder-summary.json, and historical view/gyro copies. Chart output/pan-view-comparison.png. `compare_pan_views.py JOURNAL --assert-agreement` intentionally fails for differences above0.5°; the discrepancy is not declared fixed. Original timeline remains unchanged.


View-change follow-up: Alex reported moving the laptop, but a pre/post check before further gimbal motion measured only0.096px corner RMS shift and0.082° orientation change; translation difference was negligible relative to pose noise. Restarting the camera and reloading did not reveal a different view. Source is now displayed as FaceTime HD Camera (D288:CE50),1280x720. Two additional same-view repeats produced encoder+2.925°/camera2.100°,gyro slope0.712 and encoder−2.700°/camera1.777°,gyro slope0.732. They corroborate the mismatch but cannot establish viewpoint invariance. Camera-path confirmation via covering/uncovering the webcam is pending. Evidence runs/pan-view-change-check.json and pan-view-repeat.json. No correction applied.


## Verified second camera view: angle-dependent pan coordinate confirmed

The webcam cover test confirmed the FaceTime source. Alex then left the marker visibly off-center. At03:02:56Z, the marker center had shifted239px, estimated translation changed87.9mm and orientation changed10.35° relative to the stationary baseline. This is the verified second viewpoint; earlier replies without a measured geometry change must not be counted as one. Saved setup: runs/pan-second-view-setup.json. Camera source name/resolution now appears in the existing UI status.

Repeated both directions around−163/−160, then extended in3° nominal steps to−178 and back. Thirteen successful moves from the second view, with one aborted return excluded. Representative second-view ratios of optical motion to actual reported encoder displacement:

| Encoder interval | Decreasing encoder | Increasing encoder |
| --- | --- | --- |
| −163 to−160 | 0.764 | 0.729–0.753 |
| −169 to−166 | 0.904 | 0.977 |
| −172 to−169 | 1.132 | 1.281 |
| −175 to−172 | 1.343 | 1.322 |
| −178 to−175 | 1.258 | 1.126 |

The key move−172.0→−175.125 was−3.125 reported encoder degrees versus4.197° optical rotation, with drift-adjusted gyro/encoder slope1.338. Near−163→−160, both camera and gyro instead give roughly0.73–0.76. The earlier3°/4.2° discrepancy is now reproduced in a current, visibly different camera view. Camera viewpoint/calibration alone is not the main explanation. The reported pan coordinate has an angle-dependent relationship to holder rotation; a global scale multiplier is wrong. SDK parsing still matches the native decoder. The exact origin, sensor calibration versus firmware coordinate mapping versus mechanics, remains unresolved. Do not call this proof of a particular hardware defect.

A principal-axis fit to the second-view settled relative rotation vectors has about0.09° perpendicular RMS over the approximately18° encoder interval. This supports essentially single-axis physical rotation rather than a large coupled tilt/roll excursion explaining the scale discrepancy. Camera and gyro agreement is a cross-check, not an absolute angular calibration. Gyro drift is fitted separately on each run; raw gyro yaw remains unsuitable as an absolute heading. Optical and directional differences of several tenths of a degree remain, so the observed pose table is experimental evidence, not an automatically applied correction.

One return experienced the intermittent Bluetooth stall at03:04:01Z: a0x84 status-query write missed the500ms acknowledgment deadline after the servo had already sent zero and was near its target. The first automatic zero write also timed out;4/5 succeeded. Separate Stop then acknowledged5/5, camera showed stationary holder, and Connect gimbal performed a clean reconnect. Subsequent matched pair and expanded ladder completed. This does not explain the systematic angle discrepancy; those failed data are excluded. No transport guard was relaxed, and Bluetooth root cause remains unresolved.

Analysis: research/analyze_pan_view_change.py joins the optical and gyro replays, separates verified camera views, fits the physical rotation axis and writes runs/pan-verified-view-change.json/csv plus output/pan-verified-view-change.png. Existing journal011949 contains all evidence and local saved endpoint images. Camera image saving is turned off at completion; original timeline preserved. No motor calibration, encoder-offset, torque, or firmware writes were sent. Previous pan positioning errors are errors in reported encoder coordinates; pan speed/range figures derived only from that field must not be presented as calibrated physical degrees. The practical next step for true-angle control is a validated conversion map, not changing the decoder divisor or using drifting gyro yaw directly.

## Definition of done and remaining validation, October 28

The deliverable is a documented, validated control contract for this X3 SE and
firmware, with confidence and support status attached to each capability. A shared
SDK symbol inventory alone does not establish device support.

1. Coordinates and modes: characterize all three physical axes in horizontal and
   vertical shooting setups, mode transitions, reference zero, wrap, and coupled
   movement. Save configuration-specific maps and reject incompatible configurations.
2. Motion: verify usable limits without motor stalls, speed versus command value,
   acceleration/deceleration, reversals, and load sensitivity. Validate physical
   positioning and timed multi-axis paths at held-out angles and both directions.
   Initial positioning acceptance is ±0.5° camera-measured relative endpoint error;
   report repeated-trial distributions, not only a successful example. This target
   is not a claim of absolute metrology accuracy.
3. Protocol: classify relevant commands/fields as device-tested, SDK-only,
   unsupported, or unresolved. Include identity/firmware, status, orientation,
   mode/limits, panorama/tone, and errors; preserve unnamed bytes in read-modify-write.
4. Reliability: exercise disconnect/reconnect, missing notifications, write stalls,
   stale camera/heartbeat, user Stop, and mode changes mid-run. Verify stop delivery
   or explicitly report its failure. Bluetooth stalls remain unresolved.
5. Public controller: physical-angle goals, speed/easing, multi-axis timelines,
   pose recording, recoverable UI errors, protocol traces and regression tests.
   Corrected single-pan endpoints currently exist only in a local vertical map;
   timeline values and its internal servo remain encoder coordinates.
6. Separate research phase: compliance/backdriving and motor-force fields, after
   the above work. No completion claim depends on pretending deferred risky writes
   or shared-library-only features were validated.

Completion requires reproducible evidence for the supported behavior, explicit
bounds and remaining unknowns, and validation independent of map-fitting data.
It does not require discovering every inaccessible firmware implementation detail.

### Horizontal/vertical local pan comparison, October 28

The double-press shooting-mode change moved the SDK tilt encoder from89.3° to0.5°;
roll stayed near2.6–2.8° and pan near174.5°. The packed orientation byte remained0,
so it is not a verified shooting-mode flag. Configuration guards use measured
joint posture and work mode; user-selected profile names record the confirmed setup.

Horizontal training used11 moves over encoder164–179°. Its map differs from the
vertical map by at most0.121° at fitted knots; both retain the same strong change
in local pan scale. This argues against the vertical arrangement alone causing
the nonlinearity, without identifying its firmware/sensor/mechanical cause.

Seven fully recorded horizontal held-out moves at five intermediate targets had
mean absolute camera-relative endpoint error0.122°, maximum0.265°, all within±0.5°.
A transport-interrupted attempt was excluded; one stop sequence acknowledged4/5
writes. Stationary camera evidence, reconnect, and fresh feedback preceded retry.
This remains a reliability defect, not evidence of an axis endpoint.

Separate vertical/horizontal correction profiles are available in Go to a pan
angle. No extrapolation beyond164–179° encoder; speed and internal trajectories
remain raw-servo units. The timeline has not been converted to physical angles.
Evidence: runs/horizontal-pan-training.json, horizontal-pan-comparison.json,
horizontal-pan-holdout.json, horizontal-pan-validation.json; profile files under
runs/vision/pan-map-vertical.json and pan-map-horizontal.json.49 regression tests pass.

## Horizontal-start wide sweeps and orientation action, 2026-10-28

Completed overlapping ±50 pan/tilt/roll surveys. Pan command endpoints imply299.2encoder° travel, camera endpoint longarc~295.6°; tilt attitude span~76.5°,camera75.99°; roll-driven SDKtilt joint span325.1°,camera longarc~324.9°. Coverage gaps and coupled joint vectors are retained, not filled with predictions. See research/HORIZONTAL-WIDE-RANGES-2026-10-28.md and runs/horizontal-wide-mapping.csv. Current local correction maps were not extrapolated.

SDKp48/opcode48 (`aa55060000484eff`) verified once horizontal→vertical: SDKtilt359.6→88.8; camera90.307° rotation. Reverse and arbitrary-posture switching not yet validated. Experimental route shares Stop/heartbeat and restricts the initial posture. Gimbal left stopped in vertical configuration.

HCI captures distinguish a missing0x84notification despite normal ATT acknowledgement from a1.05s delayed ATTack associated with remote off/on telemetry. Host Bluetooth-off incident was user-triggered; user observed gimbal stop itself. Firmware/remote causality remains unresolved; no safety timeout relaxed. Detailed evidence and known limits are in the linked research report.
