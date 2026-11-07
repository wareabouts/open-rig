# Horizontal-start wide range survey

The gimbal started in horizontal shooting configuration, Pan Follow, with the base and StreamCam tripod fixed. Runs used raw velocity ±50, maximum 20-second forward legs, five-second reverse overlaps, a 60° maximum joint-travel budget per leg, all-joint feedback, a 350 ms heartbeat, and fresh camera frames. A plateau ended the sequence. No forced mechanical contact was used. Roll sweeps necessarily rotate the holder through multiple orientations; “horizontal” describes the starting configuration, not an invariant roll posture.

## Observed command limits

| Command | Endpoint feedback | Traversed span | Camera endpoint check |
| --- | --- | --- | --- |
| Pan | pan encoder −33.5° and −94.3°, long arc through ±180° | 299.2 encoder degrees | 64.42° shortest endpoint rotation, implying about 295.6° along the observed long arc |
| Tilt | attitude +26° to −50.5° | about 76.5 attitude degrees | 75.99° full 3D endpoint rotation |
| Roll | SDK tilt encoder 281.1° and 316.0°, long arc through 0° | 325.1 encoder degrees | 35.13° shortest endpoint rotation, implying about 324.9° along the observed long arc |

These are observed command plateaus, not independently certified mechanical limits or universal limits for every multi-axis posture. Earlier vertical-start measurements found nearly identical joint endpoints. A full repeated vertical-start comparison remains outstanding.

Tilt moves all three joint channels. At its upper endpoint the encoder vector was tilt347.6/roll34.9/pan155.7; at the lower endpoint tilt6.1/roll305.0/pan−154.7. Roll primarily changes the channel named tilt, while pan primarily changes the pan channel. A global swap of encoder labels would be wrong.

The broad pan curve retains repeatable curvature across overlapping forward and reverse legs; a single degrees-per-encoder-degree scale is insufficient. No broad extrapolation was added to the existing local correction maps.

## Optical evidence and limits

6,916 encoder samples are paired with the nearest camera capture within100ms in `runs/horizontal-wide-mapping.csv`. Only measured poses are included; held/predicted poses are not measurements. Valid camera coverage at these feedback sample times: pan87.6%, tilt97.3%, roll93.0%. Missing poses remain explicit. The arm occludes the cube during part of pan, and shallow face views cause rejection at some tilt/roll postures.

Endpoint poses use SO(3) averages of accepted settled frames. Pan endpoints:226/194frames,95th-percentile rotation scatter0.12°/0.11°. Tilt:188/19frames,scatter0.34°/0.51°. Roll:233/53frames,scatter0.14°/0.91°. The sparse lower-tilt and one roll endpoint merit another camera view before precision calibration. Small scatter does not quantify systematic camera or cube-layout bias. The long-arc estimates assume the observed approximately fixed-axis path; the camera does not measure turns hidden by occlusion.

`output/horizontal-wide-mapping.png` plots measured camera rotation projected on each command's fitted camera-space rotation axis against feedback. It is exploratory characterization, not a control calibration. Host encoder-receive timestamps and camera capture timestamps are not hardware synchronized.

## Orientation command verified

The SDK property string p48 atELF0xab36e dispatches at1bf418 to `getBuffer_setTurnRoll90` at1d00f8, then `cmd_set_gimbal_over_turn_roll` at157700. It builds opcode0x48 with no payload: `aa55060000484eff`. See `tools/orientation-toggle-disassembly.txt`.

One guarded live write moved from encoder{pan174.9,tilt359.6,roll1.3} to{pan175.1,tilt88.8,roll0.7}. Camera measured90.307° relative rotation using87before/120after frames,95th-percentile scatter0.110°/0.127°. This matches horizontal→vertical shooting orientation. Reverse direction, repeated toggles, and behavior at arbitrary postures remain untested.

`orientation_switch.py` and `/api/orientation/probe` provide a narrowly guarded experiment using the shared heartbeat and UI Stop machinery. It requires a near-level horizontal starting posture and a valid initial camera measurement. It does not expose arbitrary raw packets. Two regression tests cover wrong-posture rejection and stopping after heartbeat loss without repeating the toggle.

The gimbal is left stopped in vertical orientation. Current journal: `runs/20261029T034945.322198Z-status.jsonl`. The main wide survey journal is `runs/20261029T031507.961189Z-status.jsonl`.

## Bluetooth failures separated

1. Missing status reply at03:21:14UTC, and again03:34:44UTC. The second is independently captured in HCI: request03:34:44.275, ATT acknowledgement44.305, no status notification, zero commands begin44.607 and receive normal acknowledgements. This occurrence is not caused by our parser or a Python callback lost after HCI receipt. It does not yet distinguish a peripheral firmware omission from a controller-side delivery problem. Evidence `runs/missing-status-hci-evidence.txt`.
2. Host Bluetooth deliberately disabled by the user at03:32:59UTC while disconnecting headphones. HCI shows host-issued disconnect. User observed the gimbal stop itself. All five software stop attempts were undeliverable because the link was gone. This is a useful observed fail-safe case, not a spontaneous stall or a guarantee for every failure mode.
3. One heartbeat expiry during roll settling. Classify as host/test-heartbeat failure, not Bluetooth. Guards were not relaxed.
4. Delayed ATT acknowledgement at03:48:11.754→12.804, about1.05seconds. At12.787 the gimbal emitted EA/a03000; returned running state had remote flag0, followed at13.222 byEA/a03001. The first stop attempt timed out queued behind the pending ATT transaction; subsequent four succeeded. This correlates the stall with remote disconnection/reconnection, but causality is not established. Evidence `runs/delayed-ack-hci-evidence.txt`.

Raw HCI captures are preserved in `runs/horizontal-wide-hci-0.pklg` and `-1.pklg`; PacketLogger's captured clock is aligned by+7hours to the UTC application journal, verified against matching ATT writes. `research/inspect_hci_timeout.py` decodes bounded ATT windows. PacketLogger text export is also saved. The original PacketLogger window continued capture even when its UI became unresponsive; snapshots were copied from its open capture file, preserving the unsaved source.

No timeout was lengthened and no failure was marked fixed. Next discriminating tests are controlled polling-cadence comparisons and repeated remote-state/ACK correlation, retaining current stop limits.
