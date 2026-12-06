# Python status controller

`gimbal_status.py` connects to the observed X3 SE, subscribes to FFE2, sends the captured `0x57` status query to FFE1 with a write response, validates the returned application frame, and disconnects. It exposes no motor, mode-setting, calibration, or firmware commands.

From this project folder:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python gimbal_status.py
```

The environment is already installed on Alex's Mac. Close Hohem Joy before running. If macOS asks for Bluetooth access, allow it for the launching application. When running through Codex, Bluetooth hardware access required execution outside the shell sandbox. Running inside that sandbox reported Bluetooth as unsupported even though the adapter worked outside it.

The default device UUID was observed on this Mac. The controller retrieves that cached peripheral directly using CoreBluetooth, so it does not depend on an advertisement. A system-connected peripheral can also be retrieved. This adapter uses Bleak 3.0.2 backend details, which is why the version is pinned. On another Mac, use `--scan` with the gimbal advertising or supply its local UUID with `--device`.

Each attempt preserves a timestamped JSONL file under `runs/`, including errors, the discovered characteristic properties, the exact status write, raw notifications, validated frames, and the parsed result. Errors include recovery instructions in the terminal. Raw status bytes are retained because only the candidate mode byte is currently interpreted.

## Verified live result

On 2026-10-26 at 12:04:18 PDT, with Hohem Joy closed:

- Retrieved `SX3S-B4R2WR` from macOS's system-connected peripheral list. Its state was 0 for our newly created client before we connected. The existing system connection did not prevent our client from connecting.
- Connected, discovered FFE0, and subscribed to FFE2.
- Sent `aa55060000575dff` to FFE1 with response.
- Received `aa55160000570005000300010100040302010000020184ff`.
- Validated framing/checksum and read candidate mode code `2` at offset 20.
- Disconnected cleanly, process exit code 0.

Evidence: `runs/20261026T190418.618937Z-status.jsonl`.

No extra AE00 exchange or other Hohem initialization command was needed in this session. Mode code 2 has not yet been mapped to a human-readable mode name. The status response does not establish that movement or stop commands are ready for use.

At 12:06:49 PDT, Alex reported power-cycling the gimbal and keeping Hohem Joy closed. Repeating the same controller succeeded again, returning the identical valid status frame and mode code 2, then disconnecting cleanly. Evidence: `runs/20261026T190649.103233Z-status.jsonl`. This verifies status access following a user-reported power cycle without reopening Hohem Joy. It does not establish factory-reset/unpaired behavior or whether device settings survive power-off.

## Verification

```sh
.venv/bin/python -m unittest -v test_gimbal_status
```

The three tests cover every split point of a captured status frame, corrupt/noisy and concatenated frames, and a captured fragmented telemetry frame that must not be mistaken for status. Live success is recorded separately above.

Transport references: [Bleak macOS backend](https://bleak.readthedocs.io/en/latest/backends/macos.html), [Bleak client](https://bleak.readthedocs.io/en/latest/api/client.html).

## Bounded pan velocity experiment

`gimbal_motion.py` uses the live-captured 0x67 command. Run:

```sh
.venv/bin/python gimbal_motion.py --speed 20 --duration 0.5
```

The experimental CLI caps magnitude at 50 raw units and duration at 0.5 seconds.
It requires a valid status response before moving, sends an initial zero, sends
pan pulses, then attempts five zero commands in a finally block, including on
ordinary cancellation/write failure. It queries status afterward and disconnects.
Each write has a 0.5-second timeout. Units, deadband, and disconnect watchdog are
not calibrated. Stop delivery cannot be guaranteed after a lost BLE connection,
process termination, or repeated cancellation. Power off the gimbal if motion
persists. A status reply does not prove the motor stopped.

Seven unit tests pass, including captured positive/negative/zero packet vectors,
stop attempts after write failure and cancellation, and input limits. The first
+20 half-second live test completed, with the transmitted pulse and stops verified
in PacketLogger. Physical response still needs observer confirmation.

Speed/easing is now a plausible host-side feature: stream a changing signed
velocity, ramp up/down, and finish at zero. Before expanding the limits, calibrate
raw speed to measured motion and test small reversals, deadband, update cadence,
and connection-loss behavior. Only pan has live nonzero capture evidence so far.

## Local motion lab UI

Start `.venv/bin/python controller_server.py`, then open
http://127.0.0.1:8765. Keep the server process running while testing.
Click Connect gimbal. Close Hohem Joy first to avoid competing commands.

- Left/right buttons use the selected maximum speed and duration.
- Drag and hold the joystick to stream signed control values. Horizontal
  distance sets magnitude, capped at 50. Center sends zero; release stops.
  Each hold lasts at most 10 seconds. Browser heartbeats arrive every 100 ms;
  Python stops after 350 ms without a valid update, plus BLE write latency.
  A session ID and increasing sequence numbers reject late/stale updates.
  A timed-out hold cannot resume without a fresh gesture.
- Arrow keys aim the focused joystick; Enter sends a pulse. Space or Stop
  requests an early stop. Focus loss and page closure also request a stop;
  the Python deadline remains in force if those browser requests fail.
- Backend caps pan magnitude at 50 and button-pulse duration at 0.5 seconds. Pulses cannot
  overlap. Five zero writes finish each pulse. Write latency can extend time
  until stop delivery; Bluetooth loss prevents guaranteed stop delivery.
- Activity shows shared events and actionable errors. Full write/notification
  evidence is saved in the JSONL path shown below Activity. Download log exports
  the latest visible events, not the full packet journal.
- Tilt, roll, and easing are visibly unavailable. The command API takes an axis,
  speed, and duration; backend capabilities describe what is currently enabled.

Files: `controller_backend.py` owns the BLE session and motion lifecycle;
`controller_server.py` serves loopback HTTP and forwards commands onto the main
asyncio loop; `web/` is the independent browser UI. No extra dependencies.
The local server validates Host, Origin, and a per-run command token, and does not
permit CORS. It is intended for one local operator, not remote or multi-user use.

Validation: 11 unit tests pass, covering protocol vectors, input boundaries,
non-overlapping motion, explicit and automatic stopping, cancellation, and failure
cleanup. UI connection/status and Stop tested against the real gimbal. User should
verify direction, relative speed/duration, joystick feel, and physical stopping.

Live-drag update: control values remain uncalibrated. Labels no longer claim
measured speed. Release, pointer cancellation/capture loss, window blur, page
hiding, and Space request a stop. No movement begins until the first live update.
Hold start alone only sends zero. Hardware watchdog behavior remains unknown.

## Two-axis joystick and camera preview

Live updates now accept pan `value` and optional `tilt`, each signed and capped
at 50. The joystick normalizes diagonals to the selected radial magnitude. Up
sends positive tilt; physical orientation is experimental until checked. Wire
format is pan BE16, tilt BE16, roll zero, corroborated by Android native code.
The first physical tilt test should use a small vertical drag and immediate
release. Both axes share the heartbeat, 10-second cap, and all-zero stop.
Seventeen automated tests pass, including diagonal encoding and stop cleanup.

Enable camera requests video only, no microphone. Preview stays in the browser;
no recording, uploads, calibration, or automatic angle estimates are implemented.
The in-app browser camera request did not produce a preview during verification.
Use Chrome or Safari if the permission request stays pending.

The reported physical reversal after roughly three seconds is unresolved. The
last logged hold at 19:48:28Z ramps to +50 and retains +50 until release at
19:48:35Z, with no reverse command in that interval. This does not establish the
cause or exclude commands from other software. No synchronized video exists yet.
A fixed calibrated camera and known-size ArUco target would permit measured pose
comparisons, subject to visibility, calibration error, and marker ambiguity.


## Expanded motion lab, 2026-10-26

Read [PROTOCOL.md](PROTOCOL.md) and the [investigation](docs/history/INVESTIGATION-2026-10-26.md) for current behavior. The All Lock pan plateau is mode-dependent in controlled tests. Use the tracked test's **Pan Follow, then restore** setting to compare sustained pan; the ordinary joystick still uses the current mode.

Tracked tests now select cadence, motion opcode, duration0.5/4/6seconds, work mode, and constant/alternating/smooth-envelope input. Keep the marker valid and camera fixed. Tests stop on missing/ambiguous/stale tracking; Python independently limits live input to±50, expires heartbeat after350ms and caps holds at10seconds. The camera panel uses subpixel marker corners to reduce stationary measurement noise.

**Read device diagnostics** displays encoder pan/tilt/roll, battery and remote state, plus expandable raw/decoded replies. Entries carry receipt timestamps; readbacks are snapshots unless a tracked test is polling. Optional queries with no reply are reported individually, and pressing the same button retries them. No settings are changed by diagnostics.

The two position-probe buttons send nominal±1degree6C requests only. Final position accuracy and stationary mid-position cancellation remain unverified. They are not an absolute-position UI.

## Encoder-feedback positioning update

The UI now supports pan encoder targets, raw speed limits, and Linear/Smooth easing. See [POSITIONING.md](POSITIONING.md) for usage, mode behavior, safeguards, and measured results. This is host-side feedback using 84 reads and 67 writes, not a newly verified native absolute-position command. Successful moves leave Pan Follow active.

### Graph editor update

Drag selected keyframe handles inside the timeline. Set Timeline length (1–60 s); the final pose holds through the selected end. The planned path is limited to 10° span and speed50 pending wider characterization. Disabled playback explains its blocker beside the controls. Fit span scales the path; Start path here shifts its starting angle to a fresh encoder reading without moving the gimbal. Joystick and timeline no longer require camera tracking. Encoder, overload, heartbeat, release and travel checks remain active. Measured axis probes retain the camera requirement. See CAPABILITIES-2026-10-26.md for verified results and remaining unknowns.
