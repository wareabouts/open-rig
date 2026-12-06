# USB web control

Open http://127.0.0.1:8766 while the local bridge server is running.

Start it by double-clicking `Start USB Control.command`, or run `.venv/bin/python usb_bridge_server.py` from this folder. Keep that process running. The additional Python dependency is `pyserial==3.5`, recorded in requirements.txt and installed in .venv.

The path is browser → loopback Python HTTP server → USB serial → ESP32 → gimbal BLE. The laptop does not connect to the gimbal over Bluetooth. The page works in the in-app browser without Web Serial permissions. No cloud service or external page assets are required.

## Use

1. Connect the bare ESP32 by USB. Choose its port and click Connect ESP32.
2. Power on SX3S-B4R2WR, keeping it disconnected from the Mac and Hohem Joy. Click Connect gimbal. Discovery takes about 10 seconds.
3. Once status is verified, hold and drag the joystick for pan and tilt. The slider sets a maximum raw speed from 1 to 480, default 20; distance from center scales the speed, with diagonals normalized. Release to ease out using the selected deceleration time. Arrow keys also work while the joystick is focused. This is not a calibrated physical speed or displacement.
4. Stop or Space requests an early stop. BOOT is now a physical stop while moving; it no longer starts the old bench sequence.
5. Bluetooth stays connected between moves. Disconnect gimbal sends stops before disconnecting. Disconnect USB requests stop and Bluetooth disconnect before closing serial.

The interface shows each connection separately, highlights the failing connection, explains recovery, and retains the activity history. If USB disappears, reconnect the cable and click Connect ESP32. If discovery fails, keep competing clients disconnected, power-cycle the gimbal, and retry Connect gimbal. Motion controls remain disabled without fresh status.

## Implementation

- `firmware/gimbal_usb_bridge/gimbal_usb_bridge.ino`: firmware currently flashed to ESP32-D0WD-V3. Arduino ESP32 3.3.12, board esp32:esp32:esp32.
- `usb_bridge_server.py`: local USB ownership, session-token checks, state, and activity journal.
- `usb_web/`: standalone control interface. Existing `web/` and the Mac BLE motion lab remain intact.
- `tests/test_usb_bridge_server.py`: input and lifecycle regression tests.

The firmware keeps discovery in a separate task so it cannot block the motion deadline. It uses nonblocking BLE writes for motion and stops. It sends up to five stop requests at the end of a pulse, on explicit Stop, on stale status, or on heartbeat loss. A page heartbeat expires at the bridge after 1 second; ESP32 heartbeat expiry is 800 ms. Joystick updates arrive every 100 ms and expire independently on the ESP32 after 400 ms. General page heartbeats cannot keep a stale joystick hold alive. Gesture IDs and increasing sequence numbers reject released, expired, and out-of-order updates. The legacy pulse API retains its 500 ms deadline. No motion begins automatically on boot, connect, or reconnect. Movement requests during motion or stopping are rejected rather than queued.

BLE queue success is not confirmation of physical stopping. Bluetooth loss can prevent stop delivery; power off the gimbal if movement persists. The UI reports command state, not measured camera motion. Pan and tilt are exposed; roll remains zero.

## Verification on 2026-11-06

- Firmware compiled and flashed successfully.
- Python and JavaScript syntax checks passed.
- Seven bridge tests passed: stale status/page blocks motion, moving/stopping blocks extra pulses, duplicate pulse rejection, Stop despite stale state, stop before USB release, serial failure recovery, and heartbeat-expiry Stop.
- HTTP control without the session token was rejected.
- In-app browser: page rendered, Connect ESP32 completed the USB firmware handshake, Connect gimbal returned fresh validated status and enabled pan controls. Multiple status replies arrived while Bluetooth remained connected.
- Explicit gimbal disconnect returned to disconnected and disabled motion controls. Reconnect was exercised through the in-app page.
- The earlier BOOT bench firmware's physical motion and stop were confirmed by Alex. Web UI motion remains for Alex to observe; no movement was triggered during this validation.

Session evidence is recorded under `runs/*-usb-web.jsonl`; the active file is shown under Connection details in the UI.

Continuation after the user power-cycled the gimbal: the in-app page successfully connected USB and BLE. One explicit disconnect/reconnect reached Bluetooth but timed out waiting for status. Retrying Connect gimbal recovered without a further power cycle, and repeated status replies stayed fresh. This intermittent missed-reply issue is not root-caused. The UI blocked motion during the failure and displayed the recovery action.

The live activity feed subsequently recorded two user-requested pan-left pulses, each transitioning from started to ended with stop requests, while the Bluetooth connection remained active. Physical displacement/stopping still requires the user's observation. Connected UI preview: `usb-control-preview.png`.

## Joystick update

Protocol v2 firmware is flashed and the updated local server is running. Holding the pad moves both axes; release, pointer cancellation, loss of pointer capture, page hiding, window/joystick focus loss, Stop, Space, or BOOT requests a stop. Status polling continues during a hold so motion does not outlive its telemetry freshness. Firmware limits each axis and the combined vector to raw magnitude 480. Physical stopping still depends on Bluetooth delivery and motor dynamics.

13 regression tests passed, including end-before-start ordering, delayed updates after release, timeout invalidation, diagonal bounds, and stale sequences. Live zero-vector tests sustained a hold beyond 500 ms, verified release and missing-update stop, and rejected a late update. In-app browser slider and 1.2-second centered pointer hold/release passed. No nonzero movement was requested for this verification; physical pan/tilt directions and feel remain for Alex to check. Preview: usb-joystick-preview.png.

## Expanded speed range

The shared pan/tilt slider now spans raw 1–480, retaining default 20. Frontend, Python bridge, and ESP32 enforce the same 480 radial-vector ceiling. Pan was tested through 480; tilt through 510. The range stops at the shared tested ceiling and never approaches the known reversal at 560. Above 400 the UI notes the roughly 4–5° post-Stop pan travel seen at 480. Release handling, 400 ms update expiry, and stale-gesture rejection are unchanged. Fifteen bridge tests pass, including signed boundary acceptance and rejection above the limit. No new high-speed motion was required for this configuration change.

## Adjustable acceleration and deceleration

Protocol v3 adds ESP32-side vector speed ramps. Both sliders span 0–3 seconds in 0.1-second increments; defaults are acceleration 0.6 seconds and deceleration 0.8 seconds. Times describe rest to the selected speed limit and back; partial-stick moves take proportionally less time. Zero disables that ramp. Settings are captured for each hold. Opposite-direction commands brake to zero before accelerating in the new direction. Normal pointer/key release eases out; Stop, Space, BOOT, focus loss, pointer cancellation, stale status, and heartbeat/update timeouts bypass the ramp. Physical motor stopping can still lag commands.

Validation: 18 bridge tests passed, plus native C++ ramp checks covering timing, reversal, diagonal speed bounds, zero-duration settings, and reset. Run the latter with `c++ -std=c++17 tests/test_velocity_ramp.cpp -o /tmp/test_velocity_ramp && /tmp/test_velocity_ramp`. Firmware compiled successfully.

Protocol v3 was flashed successfully, the local bridge restarted, and USB plus fresh gimbal status verified in the in-app browser. Both ramp sliders were adjusted and restored to defaults. A 1.2-second centered hold/release returned to READY with Bluetooth still connected. No nonzero motion was commanded for this check; physical smoothness remains for Alex to assess. Preview: `usb-smoothing-preview.png`.
