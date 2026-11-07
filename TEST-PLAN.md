# Gimbal characterization test plan

Accepted 2026-10-28. Complete a verified control contract for this X3 SE and firmware: physical coordinates, usable ranges, payload-specific dynamics, reliable stopping and validated commands. Continue automatically between successful tests. Pause for physical intervention or a fault that prevents safe measurement; continue independent analysis meanwhile.

**Paused overnight at the user's request.** Motion stopped, BLE disconnected, native camera released. Resume only when the user returns. See `runs/batch-paused-2026-10-28.json` for the last state. Finish the reverse roll sweep before proceeding to later batches. Camera/tripod may change overnight: establish a new stationary reference and fresh telemetry first. Do not reuse an old camera coordinate frame without verification.

## Test batches

| ID | Batch and procedure | Completion criterion | Initial state |
| --- | --- | --- | --- |
| B0 | Consolidate previous sweeps, speed probes, positioning and transport evidence. Label configuration, work mode, payload, direction and uncertainty. | Evidence index distinguishes verified, provisional and missing; completed questions are not rerun. | Complete: runs/batch-evidence-index.json |
| B1 | Record 10 seconds stationary and one moderate out-and-back. Check pose noise, clock alignment, encoder freshness and HCI recording. | Establish measurement uncertainty and timing before fitting motion models. | Measurement readiness checked; paired return accuracy excluded due intervening tab restart/state shift |
| B2 | Vertical pan/tilt/roll sweeps both directions with overlapping bounded legs. Reuse horizontal data; fill only missing intervals. Record all joints and camera rotation matrices. | Ranges, wraps, directional differences, coupling and optical gaps documented for both configurations. | Started; stopped near pan +114 awaiting unobscured two-face camera view |
| B3 | Horizontal/vertical transitions at center and two previously verified clear poses. Identical moderate out-and-back in each work mode; preserve/restore settings. | Transition paths, state changes, follow behavior and plateaus characterized. | One horizontal-to-vertical transition already verified |
| B4 | Fit coordinate models from sweeps; validate five excluded target angles per axis/configuration, approached both ways. | Report held-out physical error; initial target <=1 degree settled error if camera uncertainty permits. Add samples only where errors warrant them. | Local pan maps already validated |
| B5 | Sparse speed ramp both directions. Each run measures acceleration, steady rate where travel permits, Stop and settling. | Speed, acceleration, stop delay, peak excursion and settled displacement reported separately. Short pulses are not steady-state maxima. | Previous pulse ramps retained |
| B6 | Install balanced representative phone with rigid marker; record mass and mounting geometry. Repeat low/mid/high useful speeds and representative targets. | Payload-specific motion limits; expand only where differences warrant it. | Requires physical payload change |
| B7 | Diagonal, curved, reversal/dwell and out-and-back multi-axis trajectories. Conservative then faster feasible timing. | Path/arrival/final errors measured; infeasible timing rejected before execution. | Requires physical-coordinate control implementation |
| B8 | Isolated reversible tests of native angle moves, waypoints, recenter, tone and relevant follow settings. | Each feature verified, unsupported, or explicitly unresolved. ACK alone is not behavioral success. | Partially traced/tested |

Bluetooth/HCI diagnosis runs throughout. Correlate command send, ACK, reply, camera motion and remote-state events on aligned clocks. Preserve faults before retry; retry affected case once after recovery. Repeated faults block dependent tests, not offline analysis. Finish with representative reliability and disconnect/reconnect tests. The user's deliberate Bluetooth-off observation is one successful physical-stop observation, not a guarantee for all disconnect cases.

## Speed selection and limits

| Axis | Starting raw magnitudes | Decision |
| --- | --- | --- |
| Pan | 50, 200, 400 | Revisit 480 only if sustained testing can distinguish gain from acceleration and stopping cost. |
| Tilt | 50, 200, 400, 510 | Measure sustained rate and braking if travel permits. |
| Roll | 50, 200, 280, 400 | 510 conditional on measured braking margin. |

Never exceed raw magnitude 510: 560 reversed movement in previous tests. Keep ordinary joystick cap unchanged. Do not equate protocol limit with mechanical maximum. Existing pan braking is validated only at raw 5–50; high-speed tests require independent travel margins.

## Execution and evidence rules

- Reuse valid old tests. One discovery run per direction; repeat anomalies and use three repetitions for final repeatability checks.
- Broad sweeps discover behavior; small probes resolve unknown commands or validate a specific discrepancy.
- Every motion records all available joints, attitude, raw torque, work mode, operating flags, command timing, camera pose/confidence and transport errors.
- Record mount/configuration and payload provenance. Compare rotations in 3D; do not treat Euler channels or encoder labels as independent physical axes without validation.
- Maintain existing heartbeat, feedback, overload and transport guards. Stop on unexpected direction or invalid measurement. Held/predicted camera poses remain display-only.
- Preflight each leg against known travel and stopping margins. Do not blindly replay a whole sweep or push a plateau.
- Match clocks and quantify timing uncertainty before interpreting motion lag. Average settled poses for endpoint comparisons; do not fit through optical gaps.
- Save raw evidence and exclusions. Never include held-out targets in training, never extrapolate a local map, and never infer full-range accuracy from return-to-start alone.
- Batch user intervention around camera placement, payload installation and unimplemented physical controls.
- Do not reset calibration, flash firmware, or test motor compliance as part of these batches.

## Existing evidence to reuse

| Evidence | Verified scope | Remaining gap |
| --- | --- | --- |
| research/HORIZONTAL-WIDE-RANGES-2026-10-28.md; runs/horizontal-wide-mapping.csv | Horizontal-start broad sweeps; 6916 paired samples with explicit pose gaps | Matched vertical data, precise broad coordinate model |
| runs/speed-map.csv; CAPABILITIES-2026-10-26.md | Bidirectional short pulse ramps, stopping displacement, wrap warning | Sustained rates, high-speed peak stopping excursion, phone payload |
| runs/corrected-pan-validation.json | Vertical local pan held-outs, max absolute relative camera error about 0.383 degrees | Full range and other axes |
| runs/horizontal-pan-validation.json | Horizontal local pan held-outs, max absolute relative camera error about 0.265 degrees | Full range and other axes |
| runs/horizontal-wide-hci-0.pklg and research/HORIZONTAL-WIDE-RANGES-2026-10-28.md | Missing reply and delayed ACK are distinct failure classes | Cause and reliable recovery/stop latency |
| PROTOCOL-MOTION.md; PROTOCOL-READBACK.md; research/sdk-field-catalog.csv | Protocol evidence and model-specific field inventory | Relevant setter/sequence validation; unknown fields remain unknown |

## Completion deliverables

Verified command reference; configuration-specific physical coordinate/range maps; payload-specific speed/braking envelope; camera-validated positioning/timeline controller; reproducible reliability results and explicit unsupported/unresolved features. Hand-guided compliance follows these deliverables.

## Execution log

- Initial camera status query omitted its required session ID and misleadingly reported a camera change. Corrected by inspecting native session and live journal. Capture was running throughout; no physical restart needed. Browser automation unavailable, but the existing in-app preview and native backend remain active.
- B0: generated runs/batch-evidence-index.json with research/batch_evidence.py. Reconfirmed 6916 horizontal samples; optical coverage pan 87.55%, tilt 97.26%, roll 92.97%. Longest pan gaps cluster around encoder +27 to +59 degrees. Median nearest-camera timestamp differences 4.47/5.04/4.61 ms are pairing offsets, not sensor synchronization accuracy. Excluded out-of-bound 560 tests and failed transport trials from normal speed coverage.
- B1 stationary record runs/batch-observe-1793249659.json: 529 measured frames after recording start, 95th-percentile rotation scatter 0.118 degrees, maximum 0.177 degrees; capture 59.82 fps, pose 53.36 fps. Median capture-to-processing-end age 57.44 ms. Systematic optical bias remains unmeasured. Fresh state pan178.8/tilt89.6/roll2.9, Pan Follow, vertical starting configuration. Live preview inspected. PacketLogger original file continues growing.
- B1 moderate legs: +50 for 3 seconds moved 178.9 to169.3; reverse leg after tab restart began171.3 and ended179.9. Both legs had 100% accepted camera frames, but intervening 2-degree encoder shift invalidates a clean return-accuracy comparison. No map fitted from that pair. New IAB tab24 is active, saved StreamCam calibration restored, tracking on.
- B2: first +50/20sec leg traversed about59encoder degrees to121.1, 981/1228 valid camera frames. Reverse overlap -50/5sec returned135.7 with337/386 valid frames. Next +50/20sec leg aborted after0.8sec without valid measured pose, stopped at113.9, tilt90.1/roll3.5. No stop-delivery error; backend connected/ready. Preview shows holder occluding one side; remaining face combination rejected as inconsistent. Physical tripod shift requested, gimbal/base/mount untouched. Preserve a separate reference for the new viewpoint; do not compare absolute camera poses across that change.
- Data: runs/batch-survey-*.json and runs/batch-results-summary.json. research/batch_live.py uses the existing motion APIs/heartbeat/Stop and adds a measured-pose loss check. Original HCI snapshot runs/batch-start-hci.pklg preserves source provenance in adjacent JSON. No timeout or ordinary control cap changed.
- B2 continuation: view2 carried pan to confirmed -33.5 plateau, matching the horizontal-start endpoint. Returned through overlapping legs to151.9 before a second pose-loss stop. User confirmed view3 after moving camera lower/sideways; stationary record batch-observe-1793250303.json had about0.622-degree p95 scatter, worse than initial view. Continued through the180 wrap to-149.8, overlapped back to-165.1, then stopped at-129.1 because the holder fully occluded the only visible code. Saved image runs/batch-occlusion-pan-minus129.jpg. No stop-delivery errors. Requested higher camera view with top plus side face; leave gimbal/base/mount fixed. Opposite plateau and tilt/roll batches remain incomplete.
- Mapping exports: research/export_batch_mapping.py preserves viewpoint boundaries from runs/batch-viewpoints.json, outputs runs/vertical-batch-mapping.csv. research/compare_batch_pan.py produces per-leg scale diagnostics, not a control correction. Wide-leg residuals demonstrate curvature; no extrapolated map enabled. Do not call the ~0.12-degree initial scatter the precision of later views.
- B2 pan endpoints completed after user confirmed higher view4. Baseline batch-observe-1793250471.json. Opposite plateau -94.2 reached in batch-survey-1793250490.json; long-arc span from -33.5 is299.3encoder degrees, consistent with horizontal299.2. Camera coordinates changed across views, so no aggregate optical endpoint angle is claimed. Returned to177.5/tilt89.8/roll2.2 through two bounded legs; tilt survey started next.
- Transport snapshot runs/batch-transport-summary.json:5750/5750 completed writes,0write failures, max completed ACK latency0.098826seconds since baseline. This does not establish missing-reply absence or long-term reliability. No protocol timeout changes.
- B2 vertical tilt completed in view4: attitude+25.9/-50.0, camera endpoint rotation76.0998degrees using SO3 means of last0.5seconds accepted frames. Source upper batch-survey-1793250629.json and lower batch-survey-1793250777.json; runs/vertical-tilt-endpoints.json. Consistent with horizontal75.99degree camera span; systematic optical accuracy remains unquantified. Returning tilt neutral for roll.
- Independent single-face versus accepted joint-pose checks saved in runs/batch-face-consistency.json. Median disagreements vary with face/view; view4face4 about1.84degrees. This does not isolate geometry versus calibration/detection/planar ambiguity. Absolute positioning claims must account for face-dependent bias, not only short-term jitter. No calibration/layout edits made.
- Roll first leg completed60-degree budget toSDKtilt150.3. Next reverse overlap stopped on host heartbeat expiration almost immediately; no BLE failure. Driver had fetched600cached camera frames between early heartbeats. Changed its during-motion cursor to the preflight latest sequence, added heartbeat-gap recording and readable HTTP errors. Single retry batch-survey-1793251080.json completed to135.2: firstfetch7frames, maxheartbeatgap147ms under unchanged350mswatchdog. This supports the cache-delay diagnosis without claiming all scheduling failures eliminated. Roll forward survey resumed.
- B2 roll positive plateau confirmed at SDK tilt281.1 in batch-survey-1793251200.json, matching horizontal. Reverse run batch-survey-1793251343.json hit an actual500ms ACK timeout with4/5initialstop acknowledgments. Follow-up Stop succeeded; finalphase disconnected, motionfalse, SDKtilt147.1/pan177.2. HCI copied to runs/batch-roll-stall-hci.pklg; bounded ATT decode runs/batch-roll-stall-att.txt. Status request05:22:25.243UTC received ACK26.410, delay1.167sec. EA/a03000remote-off at26.409; statusremote flag0; EA/a03001at27.459. Firstzero reached HCI26.410. Camera measured~3.32degrees additional rotation between request and firstzero; closest frames within6ms. This independently repeats the earlier remote-state/ACK association, not proof of causality or a fix.
- Recovery batch-recover-1793251495.json disconnected/reconnected, sent Stop and read fresh telemetry successfully. Stationary verification then single retry; no timeout changes. The earlier5750-write clean summary is only the pre-fault interval.
- Prepared but not yet loaded in the running backend: orientation probe accepts near-level vertical as well as horizontal; extended speed probes use explicit per-axis windows and45-degree joint/50-degree optical budgets with longer settling, leaving default probes and joystick unchanged. Eight related tests pass. Hardware validation still pending; do not describe these extensions as tested on-device until restarted and exercised.
- User paused for bed before the recovered roll retry. Explicit Stop succeeded, disconnect succeeded, native camera stop succeeded. Do not automatically resume motion. On return: reconnect and restore tracking; check fixed viewpoint and clear travel; read actual pose, then retry the interrupted reverse roll leg once. Preserve the original failed case and HCI evidence. Pan and tilt endpoint batches are complete; roll has only the positive plateau confirmed in this pass. B3–B8 remain outstanding.
