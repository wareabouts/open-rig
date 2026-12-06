# First successful Hohem capture

2026-10-26. Source: `hohem-panorama-2026-10-26.pklg`, saved from PacketLogger after Alex reconnected Hohem Joy and ran a panorama. Capture stopped and saved at 11:45:41.568 as displayed by PacketLogger. No commands have been replayed.

## Confirmed observations

- Installing Apple's Bluetooth logging profile and restarting preceded the first successful capture. Earlier captures showed zero records.
- Saved file: 76,323 bytes, 1,376 records, including 160 ACL packets. A local binary walk consumed the complete file and matched PacketLogger's record count.
- PacketLogger identifies the connected peripheral as `SX3S-B4R2WR`. Device Information reports manufacturer `Hohem Tech`.
- This session uses connection handle `0x0042`. Handles are capture-specific, not identifiers to hard-code into a replacement app.
- GATT discovery includes service `FFE0`, range `0x004A` to `0x0054`.
- Characteristic `FFE1`, value handle `0x004C` in the trace, supports write without response and write with response. The advertised mask `0x0C` means those two write properties, not read. Live Bleak discovery later confirmed both. Initialization uses ATT Write Request; the panorama sequence uses ATT Write Command.
- Characteristic `FFE2`, value handle `0x004E`, supports notifications. Its subscription descriptor is at `0x004F`; the app writes `01 00`.
- Additional characteristics `FFE3` and `FFE4`, plus service `AE00` with `AE01`/`AE02`, are present. An exchange occurs on AE01/AE02 during initialization. Its role and whether it is required remain unknown.

## Panorama-associated sequence

Times below are copied from PacketLogger's UI on Alex's Mac. The first raw timestamp conversion differed from the UI by seven hours; resolve the file timestamp convention before using an automated timeline.

The command-like byte at offset 5 is called an opcode here as a working interpretation, not a recovered specification.

| UI time | Direction | ATT operation | Application payload |
|---|---|---|---|
| 11:44:34.512 | App to gimbal | Write Request, FFE1 | `aa55060000474dff` |
| 11:44:35.554 | App to gimbal | Write Command, FFE1 | `aa551200006ceaab0186a000000186a0010062ff` |
| 11:44:37.862 | App to gimbal | Write Command, FFE1 | `aa551200006c0aaa0186a000000186a0010081ff` |
| 11:44:39.581 | App to gimbal | Write Command, FFE1 | Same as preceding command |
| 11:44:41.267 | App to gimbal | Write Command, FFE1 | Same as preceding command |
| 11:44:42.983 | App to gimbal | Write Command, FFE1 | Same as preceding command |
| 11:44:44.685 | App to gimbal | Write Request, FFE1 | `aa55060000474dff` |

Each of the five `0x6C` writes is followed by an FFE2 notification with payload `aa550800006c010075ff`. This is a response associated with the command; whether it means accepted, finished, or something else is not established. The role of `0x47` is also unknown.

## Framing evidence

For all 57 complete AA55 frames found within individual FFE1 writes or FFE2 notifications:

- Bytes 0–1 are `AA 55`.
- The little-endian 16-bit field at bytes 2–3 equals total frame length minus 2.
- The penultimate byte equals the sum of bytes from offset 2 through the preceding byte, modulo 256.
- The last byte is `FF`.

Some notifications split a larger application frame across BLE messages. The 57-frame check excludes those fragments; a full parser needs application-frame reassembly. Offset 4 is not always zero in incoming frames, so do not assume it is reserved.

These command payloads are readable in host capture. This does not establish whether radio link encryption is enabled or what the AE00 exchange does.

## Next experiment

Capture a second panorama with one deliberately changed setting, documenting the exact panorama option, direction, starting orientation, and start/end times. Compare the FFE1 payload fields and FFE2 responses. First inspect the app's available options; do not assume it exposes a joystick or configurable angles.

Do not replay until initialization requirements, movement bounds, and stop/cancel behavior are understood. There is no evidence yet of independent roll control, absolute-angle control, or a continuous angle stream.

The original trace includes unrelated nearby Bluetooth traffic. Keep it local. Remove the diagnostic profile when capture work is finished.

## Decoder reference

The binary record walk follows the header and type layout documented in [Wireshark's PacketLogger reader](https://github.com/wireshark/wireshark/blob/master/wiretap/packetlogger.c). GATT identities and panorama writes were cross-checked against PacketLogger's decoded UI.

## Three-mode comparison

Alex confirmed the first capture used the default 120-degree panorama. The second capture, `hohem-three-modes-2026-10-26.pklg`, contains 785 records and 69 ACL packets. Alex ran 3x3 grid, 120 degrees, then Clone Me, with pauses between modes. Recording was stopped and saved at UI time 11:52:13.870.

`python3 research/compare_captures.py` validates record boundaries, ACL/L2CAP sizes, and checksums of complete application frames, and exports `three-modes-att.csv`. All 63 complete application frames in the second capture pass the checksum rule. All 17 movement writes have a subsequent `0x6C` notification.

The script's UTC clock formatting reproduces the saved file's UI clock labels. Applying the Los Angeles timezone to the stored values instead produces the earlier seven-hour discrepancy. Use the UI clock convention for these captures; do not interpret the labels as UTC wall time.

| Mode | Start/end 0x47 writes, UI clock | 0x6C writes | Pattern |
|---|---|---:|---|
| 3x3 grid | 11:50:42.189 / 11:51:03.070 | 9 | Initial combined move, two horizontal steps; combined row change plus two horizontal steps, repeated twice |
| 120 degrees | 11:51:19.373 / 11:51:29.561 | 5 | Initial negative move, four identical positive steps |
| Clone Me | 11:51:37.864 / 11:51:50.108 | 3 | Smaller initial negative move, two positive steps identical to the 120-degree steps |

The movement sequences are consistent with relative pan/tilt steps. These axis names and relative semantics are interpretations, not replay-tested facts. The repeated identical commands associated with successive photos support relative movement over absolute destinations. The five 120-degree payloads exactly match the five in the first capture.

### Candidate movement layout

All movement writes are 20 bytes. Grouping their bytes gives:

`AA55 | 1200 | 00 | 6C | A[2] | X[3] | B[2] | Y[3] | flags[2] | checksum | FF`

Interpreting A and B as big-endian signed 16-bit integers yields the following coherent pattern. X and Y are always `01 86 A0`, or 100000 as a big-endian integer; their meaning cannot be identified from constant values.

| Mode/step | A raw signed value | B raw signed value | Flags | Occurrences |
|---|---:|---:|---|---:|
| Grid initial | -4095 | 3185 | `01 01` | 1 |
| Grid horizontal | 4095 | 0 | `01 00` | 6 |
| Grid row change | -8191 | -2548 | `01 01` | 2 |
| 120 initial | -5461 | 0 | `01 00` | 1 |
| 120 horizontal | 2730 | 0 | `01 00` | 4 |
| Clone initial | -2730 | 0 | `01 00` | 1 |
| Clone horizontal | 2730 | 0 | `01 00` | 2 |

The second flag byte tracks whether B is nonzero in this dataset. Its definition is still unknown. Do not assume X/Y are speed fields, that a zero X/Y is safe, or that A/B have a confirmed degrees conversion. A scale of 32768 units per turn would make the 120-degree sequence approximately -60 degrees followed by four +30-degree steps, but the UI label could describe photo coverage; physical measurement or app code is needed to establish units.

### Replies and pacing

For all 17 movements, the gimbal replies with `AA55 0800 006C 01 f checksum FF`, where f equals the second flag byte in the corresponding write. Thus `01 01` occurs for combined grid moves and `01 00` for horizontal moves. This does not identify whether the reply means accepted or complete.

- Grid replies arrive 0.936–0.972 seconds after horizontal writes, 0.962 seconds after the initial combined write, and 1.833–1.862 seconds after row changes.
- 120-degree replies arrive 1.242 seconds after the initial move and 0.651–0.655 seconds after the repeated steps.
- Clone replies arrive 0.643–0.659 seconds after each move.
- The app sends the next movement or closing `0x47` about 1.05 seconds after each reply for grid and 120 degrees, and about 3.06 seconds afterward for Clone Me.

The size-dependent reply latency supports a movement-completion interpretation, but does not prove it. These are finite movement transactions with app-side pauses, not a continuous joystick velocity stream in these recordings.

The identical `0x47` packet brackets every mode. This may relate to recentering or mode setup/teardown; it is not established as a stop command. Incoming `0xD1`, `0x98`, and `0xEA` frames also occur and remain undecoded.

### Next useful capture

If the app offers Cancel during a panorama, capture one cancelled panorama to identify the actual stop/cancel transaction. Separately, measure a single visible movement to establish the A/B units. These should precede replay; no device commands were sent during this comparison.

## Cancel, wireless remote, and Mode capture

Source: `hohem-cancel-remote-2026-10-26.pklg`, 700 records, 30 ACL packets. Saved locally with recording stopped. SHA-256: `b15f0f27cfb8f2401a65839bacffade6d94dfaed20ae564c37da76486eb91dd4`.

Alex performed a cancelled 120-degree panorama, paused, used the wireless remote left/up/right/down, then pressed Mode roughly six times. No exact button timestamps or physical stop observation were supplied. Mode names were not recorded.

The existing extractor validated all 28 complete application frames and exported `cancel-remote-att.csv`. An independent inventory of all 30 ACL packets found only connection `0x0042`, ATT channel `0x0004`: two Write Requests, two Write Responses, three Write Commands, and 23 notifications. Thus the extraction did not omit any other characteristic traffic in this trace; the two omitted rows are empty ATT Write Responses.

### Cancel result

| UI clock | Direction | Meaning supported by capture |
|---|---|---|
| 11:57:37.377 | TX | Opening `aa55060000474dff` |
| 11:57:38.428 | TX | Initial 120-degree `0x6C` move |
| 11:57:39.686 | RX | `0x6C` response |
| 11:57:40.728 | TX | First positive step |
| 11:57:41.380 | RX | `0x6C` response |
| 11:57:42.413 | TX | Second positive step |
| 11:57:43.060 | TX | Cancel-associated `aa55060000474dff` |
| 11:57:43.077 | RX | Third movement's `0x6C` response |
| 11:57:43.092 | RX | Echo of `0x47` frame |
| 11:57:43.871 | RX | `0x98` status notification |

Only three of the usual five movement commands were issued. No further application writes occur after the cancel-associated `0x47`. There is no new cancel-specific opcode in this capture: `0x47` also brackets the normal sequences. Here it was sent 17 ms before the movement response, close to the usual response time. This cannot distinguish an immediate motor stop from completion of the current move followed by exit/reset. Do not call `0x47` a verified emergency stop.

### Remote directional actions

Four notification pairs arrive on FFE2, matching Alex's ordered four-action report:

| Reported action, inferred alignment | First notification | Second notification | Interval |
|---|---|---|---:|
| Left | 11:57:50.036 | 11:57:51.401 | 1.365 s |
| Up | 11:57:52.796 | 11:57:55.001 | 2.205 s |
| Right | 11:57:56.636 | 11:57:58.841 | 2.205 s |
| Down | 11:57:59.892 | 11:58:01.588 | 1.696 s |

Every first notification is `aa550700a1b00159ff`; every second is `aa550700a1b0025aff`. These look like activity-start/activity-end or press/release events. All four pairs are identical, so they do not encode direction in the visible payload and contain no angle measurements. No app-to-gimbal writes accompanied the remote actions. The Mac capture sees gimbal notifications, not the remote's direct radio exchange.

### Mode-state reports

Six unsolicited `0x57` notifications differ only at full-frame byte offset 20 and the checksum at offset 22:

| UI clock | Candidate mode value at offset 20 |
|---|---:|
| 11:58:04.677 | 3 |
| 11:58:09.237 | 2 |
| 11:58:19.122 | 0 |
| 11:58:24.284 | 1 |
| 11:58:28.858 | 3 |
| 11:58:33.644 | 2 |

Example frame for value 3: `aa55160000570005000300010100040302010000030185ff`.

This is strong evidence for a mode-state field with observed cycle `3 → 2 → 0 → 1 → 3 → 2`. It is six state reports, not an independent count of physical button presses. The first connection capture also shows an app `0x57` query and a same-shape response, so this frame family supports both solicited and unsolicited state reporting. Mapping values to mode names needs an observed mode label/indicator. A mode-setting command has not been identified.

Two `0xEA` notifications at 11:58:15.987 and 11:58:16.422 contain the already-seen `A0 30 00` / `A0 30 01` pattern. Their meaning and relationship to the physical actions are unknown; do not count them as mode-state changes.

### Remaining questions after this capture

- Does Cancel halt a movement immediately, finish it, or recenter? This capture's timing cannot decide.
- Which displayed modes correspond to values 0, 1, 2, and 3?
- What are the movement field units? Remote notifications did not supply angle telemetry.

No BLE writes or motion commands were sent by our analysis tools.

## First independent status query

On 2026-10-26 at 12:04:18 PDT, `gimbal_status.py` successfully connected with Hohem Joy closed, subscribed to FFE2, and sent only the captured FFE1 status query `aa55060000575dff` with response. It received the valid frame `aa55160000570005000300010100040302010000020184ff`, yielding candidate mode code 2, and disconnected cleanly. See `CONTROLLER.md` and `runs/20261026T190418.618937Z-status.jsonl`.

The successful attempt retrieved the peripheral directly from CoreBluetooth's system-connected list. Its initial state for our new client was disconnected; that did not mean the system connection was absent. Advertisement-based discovery had not found it. Hardware access required execution outside the Codex shell sandbox. No AE00 initialization or motor command was issued. Whether the status query works after a fresh gimbal power cycle without prior Hohem initialization remains untested.

### Status after power cycle

At 12:06:49 PDT, Alex reported power-cycling the gimbal and leaving Hohem Joy closed. The controller connected, sent the same `0x57` query, received the identical mode-2 status frame, and disconnected successfully. Evidence: `runs/20261026T190649.103233Z-status.jsonl`. The preceding untested-power-cycle question is now resolved for this device's current pairing/settings. No motor commands were sent.

### Investigation plan for speed and easing

The motion interface has not yet been limited to fixed-speed position commands. The `0x6C` grouping contains two constant three-byte fields `01 86 A0`; constant values cannot establish whether these mean speed, duration, acceleration, or something else. The signed interpretation and units of the two varying fields also remain hypotheses.

Investigate in this order:

1. Inspect official-app controls for motion speed, duration, joystick/tracking sensitivity, or another motion-producing feature. Capture one changed setting at a time, with the same movement, to look for changes in `0x6C` or separate configuration commands. Distinguish follow-response settings from commanded motor speed.
2. Inspect the Android app's command-construction code for FFE1/FFE2, AA55 framing, `0x6C`, and the two constant fields. Trace UI values to packet serialization to establish units/ranges before varying unknown parameters.
3. Measure one small, bounded movement and verify cancel behavior. Then compare equal travel at different supported speed/duration settings, including start/stop timing. Do not assume zero or an arbitrary smaller raw value means a safer/slower movement.
4. Determine whether in-flight commands replace a target, queue, or are rejected, and whether target updates preserve velocity or restart a motion profile. This decides whether software-generated eased paths are feasible without stop/start artifacts.
5. Identify angle feedback or a position query. Current status/remote notifications do not provide decoded angles. Use telemetry if available, otherwise an external measurement such as mounted-phone orientation or video while characterizing travel and timing.

Possible implementations depend on those findings: firmware speed/acceleration controls would be simplest; velocity control could support a time-varying speed profile; smooth target updates could support sampled eased trajectories. If the device finishes/stops at every waypoint and offers no blending, many short position moves may stutter. None of these alternatives is established yet.

## Direct Mac app inspection

On 2026-10-26, the agent opened Hohem Joy 2.0.6 through Finder, entered Camera, and inspected the settings for the connected X3 SE. The app runs through a temporary iPhone-app wrapper; computer use could control that running wrapper after resolving its actual path. No setting values were changed and no capture/motion button was pressed during this inspection.

Observed gimbal settings:

- Working Mode: All Lock Mode (L).
- Follow Speed: Medium. Options Slow, Medium, Fast, Super-fast; descriptions refer to following subject motion and whip pans.
- Motor Sensitivity: Medium. Low/Medium/High descriptions refer to phone sizes/weights, stabilization performance, and vibration. This is not evidence of a trajectory speed parameter.
- Tilt Tracking: enabled.
- Inception Speed: 30, with a slider and increment/decrement controls.
- Invert L/R Joystick: disabled.
- L/R Joystick Speed: Medium, with Low/Medium/High presets.
- Invert Up/Down Joystick: disabled.
- Up/Down Joystick Speed: Medium.
- Roll Adjustment, Alert Sound, Auto Calibration, and Restore Factory Settings are also visible. Calibration/reset were not activated.

Camera settings separately expose Zoom Speed, which should not be confused with motor speed. The app was left open on Gimbal Settings. Future independent Python tests should close Hohem Joy first.

The most useful targeted setting captures would compare two Inception Speed values and each joystick speed preset, one setting at a time, restoring original values afterward. The Android static analysis is recorded separately in `APK-RESEARCH.md` and should inform any motor tests.

### APK findings supersede earlier packet hypotheses

The official Android APK's panorama serializer and native SDK identify `0x6C` as angle control with separate pan/tilt speed fields and enable flags. Angle encoding is trunc(degrees / 360 * 32767), stored signed big-endian. All 17 movement frames from the three-mode capture match the angle/enable interpretation. The speed-field units remain unknown.

Native `HHLink::cmd_centering()` emits `0x47`. Earlier uncertainty about this opcode is narrowed: it is a recenter command, not a verified emergency stop. The shared SDK also contains velocity-control and all-zero velocity paths, but their X3 SE support and exact wire mapping are not yet fully verified. See `APK-RESEARCH.md` for local source references, version differences, and experiment priorities.

## Live velocity capture and first Python pulse, 2026-10-26

Saved `hohem-velocity-app-2026-10-26.pklg`, `hohem-rotation-2026-10-26.pklg`,
`hohem-pan-video-2026-10-26.pklg`, and `hohem-python-pulse-2026-10-26.pklg`.
These use connection handle **0x55**, unlike earlier 0x42 captures.
`compare_captures.extract(path, connection_handle=0x55)` selects it explicitly.

Fantastic Rotation attempts did not produce nonzero velocity. Smart Motion Time
Lapse used opcode 0x91 routines, not the Android 0x68 route. Hohem Joy repeatedly
reported video-save failure on Mac; recording could remain active after the error.
A second back/Confirm was needed to return to the template carousel.

Panoramic Video succeeded in producing visible pan movement in the laptop camera
preview and the following checksum-valid FFE1 commands:

| Pan raw value | Packet | Count |
| --- | --- | --- |
| +500 | `aa550c00006701f40000000068ff` | 117 |
| 0 | `aa550c00006700000000000073ff` | 50 |
| -290 | `aa550c000067fede000000004fff` | 70 |

Nonzero values match the Android/native signed big-endian pan field. Tilt/roll
fields are zero. App writes arrive about every 60 ms. The +500 phase starts at
PacketLogger 12:26:19.479, zero at 12:26:26.499, and -290 at 12:26:29.499.
Do not infer an emergency-stop latency from these template phases. On final exit,
the next trace includes opcode 0x64 with zero payload and recenter 0x47. The zero
0x67 phase independently confirms the velocity-zero format used by the template.

Python test: `gimbal_motion.py --speed 20 --duration 0.5` completed successfully.
Evidence: `runs/20261026T192756.105641Z-status.jsonl` and final pklg. Query 0x57
succeeded before and after. PacketLogger confirms initial zero, six +20 writes
from 12:27:56.418 through 12:27:56.870, then five zeros starting 12:27:56.919.
Actual update interval was about 90 ms because acknowledged writes add latency.
Physical movement/stop at this low value awaits user observation; BLE write
completion and status response are not motion telemetry.

Cmd-Q was sent to Hohem Joy and its camera preview went black, but periodic 0x84
queries persisted in the trace. Therefore the app was NOT conclusively terminated;
the Python test worked with the Mac sharing the connection while the app was out
of its motion template. No app nonzero velocity overlapped the Python pulse.

Pan-video trace SHA256: 17e80023297a3a185ec5dcfc53c82970600de04e347b8929666b693366826c3f
Python trace SHA256: 81100b1d0dffe4f0721f77d9e365fb75b50e4d4c80b0dc755de1586f12091056

Follow-up observer tests: user reported +20 movement was barely visible, with
uncertainty. At explicit user request, raised experimental magnitude cap to 50
(duration cap remains 0.5 seconds). Seven tests passed. Ran +50 for 0.5 seconds;
all five stop writes and post-pulse status succeeded. Evidence:
`runs/20261026T193147.828257Z-status.jsonl`. Awaiting physical observation.

## Live joystick controller

Added live pan updates with a 50 raw-value cap, 100 ms browser heartbeat schedule,
350 ms backend expiry, and 10-second maximum hold. Hold-specific IDs and increasing
sequence numbers prevent stopped sessions from resuming on delayed requests.
Release, pointer cancellation, capture loss, focus loss, page hiding, and Space
request stop. Backend expiry does not depend on receiving the browser's stop.
Limits include BLE write latency, not a guaranteed physical stop time.
Sixteen automated tests pass. Centered UI press/release was exercised against the
real backend without a nonzero command. User to test sustained movement behavior;
we have not yet established physical speed units or position-versus-velocity
behavior experimentally.

In-app camera tests completed 2026-10-26: +20, +50, -50, +50, each about four
seconds. See MOTION-TEST-RESULTS.md and output/reversal-tests.png. Reproduced
slowdown near 2.5-3s under constant command; no substantial within-hold reversal
confirmed. Small return after zero is visible in subpixel-refined saved frames.
No tracking-loss aborts; all five-stop sequences succeeded. Tracking and image
saving stopped at completion. Live tracker still uses original integer corners;
subpixel analysis is offline only. 24 automated tests pass after camera-alias
support. In-app browser camera permission is working after user approval.


## 2026-10-26: readback and mode investigation

See [INVESTIGATION-2026-10-26.md](docs/history/INVESTIGATION-2026-10-26.md) for new journal paths. Traced84 angles/status and34/35versions now verified live. Temporary7C changes from All Lock2 to Pan Follow0 removed the pan plateau under the tested conditions; full57settings restored afterward. Dedicated6Ejoystick still plateaued inAllLock.0x56response is raw-only and must not use57decoder. No native acceleration field or world-frame absolute positioning established.
