# 🎛 Rig control app

The hosted controller opens in **Remote Control** with **Simulated** selected. **Posed Path** and **Shitty Cameraman** are experimental. For current behavior and hardware validation, see the [project overview](../PROJECT-OVERVIEW.md). For operator walkthroughs, open **Help**. The [current setup guide](../hosting/README.md) and [local connection results](NETWORK.md) cover the shipped rig. The dated development notes below describe earlier builds.

**November 28 base bench update:** Remote Control now has a Simulated / Live base switch on
the existing controls, with wheel-direction checks in Settings and base-only firmware. See
[BASE-LIVE.md](BASE-LIVE.md) for the current pin map, physical-arm gate and test
limits. The route preview and path playback remain simulated. Older statements
below about no base executor predate this opt-in bench mode.

This app prepares camera moves before the wheeled tripod is assembled. **Remote Control**, **Posed Path**, and **Shitty Cameraman** share an orbitable 3D preview. Base controls and all path playback are simulated. Live USB gimbal controls are an explicit panel within Remote Control; only that panel sends joystick commands.

## Workspaces

- **Remote Control:** Set Home makes the current rig position and forward direction the shared origin. Each saved draft is repositioned so its first compiled pose starts at local (0, 0, 0°). Hold WASD/direction buttons to drive, or use the aim pad. Return Home animates back to that saved pose. Home persists as simulation view state; it is not a physical reference or persisted wheel odometry. Return Home previews an axle turn, straight drive, and final axle turn.
- **Posed Path:** capture base and gimbal keys, with up to 32 keys per track. Select a key in the viewport or its graph. The Poses drawer lists base keys. Base X/Y/rotation and gimbal pan/tilt/roll use local coordinates. X is sideways, Y is forward in the initial scene frame; base rotation turns clockwise from +Y. Gimbal angles are illustrative local angles, not measured physical joint positions. The upper timeline edits gimbal channels and the lower timeline edits base channels.
- **Saved route, legacy draft:** open through Poses → Open saved route. Add Forward distances and Turn right angles relative to the previous pose. Negative values reverse direction. An empty route gets an origin pose automatically. These steps resolve into poses when added; editing an earlier pose does not recalculate subsequent commands. A fully symbolic instruction model is future work.

Posed Path and Sequenced Route have independent browser drafts. Remote Control retains the current simulation pose and shows only the rig and Home. Both planning drafts support import/export, local autosave, and Undo. Workspace switches commit valid property edits and stop simulation. Home and manual pose now survive reload as simulation view state. The old planner draft remains the Posed Path draft under `open-gimbal-shot-v1`; routes use `open-gimbal-route-v1`.

## Graph editing

Select a channel and a pose. Drag a diamond vertically to change its value, or horizontally to change its arrival time. Channels within one track key share a timestamp. Base and gimbal keys have independent timestamps, counts and selections. Retiming a gimbal key does not retime a base key. Subsequent poses keep their arrival times. Keys cannot cross, and transitions must remain at least 0.1 seconds. The first key of each track stays at time zero. Both graphs share a time scale and playhead; the shorter track holds its final value.

Drag the round handles to shape a cubic Bézier curve. Handles can be free, aligned or linked; their time coordinates cannot cross. The active channel is displayed in feet/metres or degrees. Flatten handles gives adjacent curves zero endpoint slopes; Linear makes them straight. The Time and Value fields provide exact keyframe editing. Click empty graph space to scrub the shared 3D preview. Add hold keyframe inserts a same-pose key one second later; move that key in time to change the hold length. Old numeric waits render as horizontal holds and remain supported on import.

Rehearse, Pause, Stop preview and Go to start use the same sampler as the graph and route geometry. Repeat resets to the first pose; it does not create a return segment. Edits made during playback are refused. Shift-click channel buttons to overlay multiple color-coded channels. Shift-click diamonds to toggle keys in that track’s selection. Drag selected poses together horizontally to offset their times, or Alt-drag a later selected key to scale their arrival times about zero. Select all keys and Timing % scale the current track: 50% requests half the duration. Each track’s first key stays fixed; existing waits remain unchanged, keys cannot cross, and automatic rig timing may increase unsafe durations. Group timing preserves values and curve shapes; single-pose dragging still edits the active channel value. Mixed distance/angle overlays label both units. Linked/aligned graph handles and Delete/Backspace plus Cmd/Ctrl-Z are supported; full Blender shortcut parity is not. Handle dragging and channel editing are the first graph-editor implementation.

Select a key in either graph or the 3D preview to reveal a nearby trash button. It deletes only that base or gimbal key, even when several keys are selected. Deleting an interior key preserves later arrival times in its track; deleting the first key makes the next one time zero. The other track is unchanged. The saved receipt offers Undo. The Poses drawer retains its base-key Delete control. Deletion is disabled during playback.

Each timeline has **+ Key**, which captures that part of the current simulated pose at the playhead. Scrub empty graph space first, or puppet the rig, then capture. Existing keys within 0.1 seconds are not overwritten; the receipt asks the user to select that key or move the playhead. An empty track gets a start key at zero before a later capture. The driving panel’s **Capture** appends both parts at a common time three seconds after the longer track. Relative steps append base keys only. Automatic limit fitting uniformly scales both tracks, preserving their phase relationship; it can therefore extend the other track after an edit that exceeds motion limits.

## Spatial preview

Left-drag empty space to orbit, right-drag or Shift-drag to pan, scroll to zoom. Right-click a base vertex or aim ball without dragging to choose easing. 3D orbit and Top snap the view; Frame all resets zoom/pan. Click a route marker to select its pose. The shared ft/m controls affect grid spacing, numeric properties and graph distance channels. The renderer uses orthographic 3D projection onto Canvas, with a tripod, camera body, aim direction, wheel circles and floor grid. Wheel diameter is 80 mm, nominal circumference about 251 mm; all other rig dimensions are placeholders. This is not a clearance model. No 3D asset or CDN dependency is required.

The default base rotation follows the camera path using the differential-drive model described below. Optional keyed rotation can describe sideways motion; sampled wheel-slip checks flag those transitions. Wheel calibration and collision detection remain future work. Bézier handles may overshoot pose values. Nothing in the graph establishes certified hardware travel/speed limits.

## Shot schema

The app imports version 1 and version 2 shots. New edits save version 2. Version 1 shots migrate in memory by cloning their full-pose keys into independent lists with distinct IDs, preserving sampled values and curve handles. The browser storage keys stay the same, and the two workspace drafts stay separate. Version 2 stores base keys in `points` and gimbal keys in `gimbalPoints`. Both lists use the following segment representation. Inactive values retained from migration are ignored by the other track. Each list permits 32 keys; this is an editor cap, not proven firmware capacity. Points store X/Y in metres, heading/pan/tilt in degrees, and optional `roll` in degrees, defaulting to zero. The first point's incoming duration is ignored. Each subsequent point's `duration` is its incoming travel time; `wait` holds after arrival. The timeline derives cumulative arrivals from those fields.

Optional `point.curves[channel] = [outTime, outValueDelta, inTime, inValueDelta]` controls the incoming segment. Time coordinates are fractions from 0 to 1, monotonically ordered; value deltas are in channel units relative to the start/end poses. `curves.mjs` inverts the cubic time axis using bisection before evaluating value. Without custom handles, smoothstep or linear interpolation preserves older files. Validation rejects nonfinite values, reversed time handles, unknown channels and invalid roll. The graph, `sample`, capture replay and route preview share this model.

## 🔌 Hardware and transport

Live gimbal embeds the existing USB interface, which retains hold/release ramps, independent joystick timeout, heartbeat safeguards, fresh-status gating and Stop. Closing that panel or changing tabs requests Stop and unloads the live frame. No sequence points are sent to hardware. The global Stop requests hardware Stop only if the bridge reports USB connected; delivery remains a request, not proof of physical stopping.

USB is supported by the loopback Python bridge. Wi-Fi station-mode firmware and authenticated bridge transport are implemented but not yet flashed or physically verified. Use the ESP32 chip for discovery and USB/Wi-Fi connection, with provisioning in Settings. See NETWORK.md. The server stays bound to loopback.

Measured-session tracking, raw gimbal capture and optional wheel/button firmware are prepared; see TELEMETRY.md for the exact gates and bench work still required. There is no integrated base motor execution, physical recall, calibrated camera orientation or OLED output.

## 🧩 Code map

| Module | Responsibility |
|---|---|
| usb_web/index.html | Planning shell, manual controls, sequence forms, settings |
| usb_web/studio.js | Planner state, browser persistence/undo, simulated manual controls, animation, diagnostics, workspace lifecycle |
| usb_web/curves.mjs | Bézier evaluation, handle validation, pose arrival times and bounded retiming |
| usb_web/graph-editor.js | Channel selection, SVG curves, key/handle dragging and numeric edits |
| usb_web/camera-monitor.js | Local phone-video setup, XML download, frame display and stale-video state |
| video_receiver.py | Opt-in encrypted SRT listener and bounded in-memory JPEG preview |
| usb_web/route-view.js | Orthographic 3D rendering, grid, local rig geometry and view navigation |
| usb_web/sequence.mjs | Pure schema validation, relative geometry, timing, interpolation; no DOM or hardware |
| usb_web/studio.css / tokens.css | Dense dark desktop/mobile layout and semantic tokens |
| usb_web/live.html / app.js / style.css | Existing live gimbal UI; only this UI sends joystick commands |
| usb_web/feedback.js | Element/region feedback capture, composer, device metadata |
| feedback_store.py / bugs.py | Atomic local note storage and numbered reader |
| usb_bridge_server.py | Loopback assets/API, session authorization, USB ownership and deadlines |
| firmware/gimbal_usb_bridge/ | Current live BLE gimbal firmware |
| tests/sequence.test.mjs | Relative turns/distances, timing/waits, import bounds, simulation |
| tests/test_feedback_store.py | Idempotent feedback writes and invalid-note rejection |
| research/replay_rehearsal.mjs | Replays exported simulated frames through today's interpolation |

Feedback component names map as follows: Studio, ManualControls, RoutePreview, SequenceEditor, PointRow, Settings → index.html/studio.js/studio.css. PointRow includes data-point-id. Live feedback is currently taken at the embedded panel level; inspect live.html/app.js for controls inside it.

The frontend uses ES modules without a build step. The Python server has an explicit asset allowlist; add new assets there. Fonts and Font Awesome icons are bundled locally, with no runtime CDN calls. Font Awesome Free solid icons are CC BY 4.0: https://fontawesome.com/license/free . Gabarito is bundled from the existing project font asset.

## 🐞 Feedback and diagnostics

Use Note → find the relevant control → ✓ → pick it → type → Save. Whole screen is available. Desktop shortcuts: Alt/right-click or Alt/drag outside the graph; Alt-drag in the graph scales selected timing. Use Note picking for graph feedback; Shift-click adds a target while composing. Escape cancels. The composer is draggable; dictation is shown only where browser speech recognition exists. Dictation may use the browser's speech service.

Notes are saved in .bugs/notes.json. Run:
- python3 bugs.py — open notes
- python3 bugs.py --all — all statuses
- python3 bugs.py --sent — mark printed open notes sent
- python3 bugs.py --done ID — mark a note done
- python3 bugs.py --json — structured output

Settings lets you refresh notes and mark done/reopen. Failed note saves keep the text in browser storage for retry/copy. Device type uses pointer capability plus viewport; responsive desktop emulation remains tagged desktop.

Copy logs includes environment, the same hardware snapshot shown by the UI, simulation state, counters and events. Download logs works if clipboard permissions fail. Save rehearsal capture exports the last simulated trajectory and its shot. Active captures are checkpointed to browser storage roughly once per second and restored after reload. A crash can lose the last checkpoint interval; captures are capped at 18,000 frames. Hardware raw serial evidence remains the bridge's JSONL journal in runs/, not the simulated capture.

Replay with:
node research/replay_rehearsal.mjs /path/to/gimbal-rehearsal-capture.json

Full OPFS session folders and a unified hardware replay/export workflow remain future work. This implementation provides browser JSON capture downloads and existing server-side raw journals.

## ✅ Checks

- node --test tests/*.test.mjs
- .venv/bin/python -m unittest -q tests.test_usb_bridge_server tests/test_feedback_store.py
- node --check usb_web/studio.js
- node --check usb_web/feedback.js

Use the in-app browser for interactive checks. Verify desktop and narrow layouts; create/reorder/edit points, play/pause, reload, undo/import, save a feedback note and read it with bugs.py. Hardware movement is not required to verify planning. Do not claim physical-device or mobile-touch validation from desktop viewport emulation.

## Development priorities

[ROADMAP.md](ROADMAP.md) is the current tiered backlog and dependency map. It separates work that can proceed in simulation from hardware measurement, teaching, coordinated execution, remote operation and subject-aware motion. The sections below retain implementation details and dated validation evidence.

## 📐 Hardware planning references

Recorded assignments: left STEP25 DIR26 ENABLE27; right STEP18 DIR19 ENABLE23; left encoder SDA21/SCL22; right encoder SDA32/SCL33. Current gimbal firmware runs on the bare board, not the full motor harness.

Read PROTOCOL.md for supported BLE commands, PROTOCOL-READBACK.md for telemetry, CAPABILITIES-2026-10-26.md for coordinate limitations, USB-CONTROL.md for bridge firmware behavior, and HOHEM-SPEED-RESEARCH.md before changing speed commands. Older lab documents contain experimental limits that differ from the current USB interface; use the latest code and dated evidence together.


## 🧪 Validation of this build — 11/06/26

- Four Node model tests and twenty Python bridge/feedback tests passed; JavaScript syntax checks passed.
- In-app desktop checks: example load, complete rehearsal, relative forward step after a turn, point aim edit, Undo, and restoration of unapplied edits after reload.
- Exported rehearsal capture replayed 84 frames with zero coordinate difference using today's sequence model.
- Desktop and 390×844 viewport layouts inspected. Two feedback notes (element-anchored desktop and whole-screen narrow viewport) reached the CLI reader and were marked done as validation records.
- Live workspace loaded with correct disconnected controls. ESP32 was not attached during these checks; no physical motion was requested.
- Narrow viewport emulation is not a physical phone/touch test. Dictation, long-wire OLED behavior, hardware button input and Wi-Fi/BLE coexistence remain untested.

## Graph workspace validation · 11/07/26

- Eight Node tests passed, including Bézier time inversion, fixed subsequent arrival times, holds, roll and malformed curve rejection. Twenty bridge/feedback Python tests also passed.
- In-app browser checks covered a real handle drag, numeric keyframe retiming and Undo, persisted curves after reload, complete nine-second rehearsal, a new independent relative route, and simulated driving followed by Return Home to the original position.
- Desktop and 390×844 layouts were inspected. The viewport override was reset. Screenshots are in `output/studio-graph-desktop.png` and `output/studio-graph-mobile.png`.
- No base hardware commands, firmware changes or physical movement tests were performed. Narrow-screen verification was desktop emulation, not a touch-device test.

## Preview performance · 11/07/26

The initial animation loop tied preview drawing to the 100 ms capture interval. A deterministic 60 Hz playback test produced only 8 preview updates per second while rebuilding the entire SVG graph 60 times. The loop now draws moving poses at display cadence, updates only the graph playhead during playback, and keeps text/capture updates at approximately 10 Hz.

`route-view.js` caches sampled route geometry by document identity. `studio.js` calls `invalidate()` when rendering an edited document, including in-place edits and Undo. Camera and rig movement reuse the path. A render key skips identical idle frames. Draft graph edits use new document objects and therefore invalidate the path automatically. Remote Control uses a stable empty-route document.

Regression checks: `node --test tests/preview-cadence.test.mjs tests/route-render.test.mjs`. The first executes the actual animation caller with a deterministic clock; the second runs the actual renderer with a stub Canvas context. They verify cadence and redundant work, not physical display FPS or GPU raster cost. After the fix, the clock test produces 60 preview updates, zero graph rebuilds and 60 playhead updates. The renderer performs zero repeated curve evaluations across 60 moving-rig redraws.

## Spatial pose and path editing · 11/07/26

The graph channel toolbar groups Base X/Y/rotation separately from Gimbal pan/tilt/roll. Select a pose in the list or viewport to show its incoming/outgoing spatial handles. Drag the pose marker to change X/Y; drag a handle to bend the path. These gestures operate on the floor plane in both orbit and top views. Empty-space dragging still orbits; Shift-drag pans. The projection scale is frozen during a spatial edit so the point stays under the pointer. Release commits one Undo step; Escape, pointer cancellation or capture loss discards the draft. Numeric pose fields remain available for exact coordinates.

Spatial handles edit the same incoming-segment `curves.x` and `curves.y` used by the graph and sampler. A spatial handle edit copies that segment's X timing-handle fractions to Y, giving both axes one parameterized spatial Bézier curve. It preserves pose positions, arrival times and gimbal channels. Independent timing edits in the graph can separate the axes again. Zero-length handles are drawn as offset grab targets connected to the anchor; moving them applies a delta from the actual control point, without changing the curve merely by selecting it.

Tripod leg geometry now puts +Y forward between the pair of front legs, with the third leg behind. The camera guide is a rectangular frustum with four rays and an up marker, transformed by base heading and gimbal pan/tilt/roll. Its 16:9 aspect ratio and 50° horizontal field of view are illustrative, labeled in the viewport, and not calibrated to a real camera/lens.

`tests/route-edit.test.mjs` exercises actual renderer pointer handlers for point movement, spatial curve edits, single commit on release and cancellation. Browser checks verified point and handle dragging and Undo on the current draft.


## Motion planning and compact controls, November 7

Space toggles simulated preview in the planning tabs, except while editing a field or using a modal. Escape stops. Right-click a graph keyframe or open Keyframe type for smooth/linear/ease presets and a hold pose. Frame all is inside the graph. The preview divider supports dragging and arrow keys; Home restores its default proportion. Buttons provide hover/focus help. A successful feedback API write shows a seven-second dismissible toast.

`motion.mjs` compiles the authored camera-center path into sampled base poses. `rig-controls.js` owns the editable geometry and planning-limit controls. `ui-tools.js` owns tooltips, toasts and the preview divider. `sequence.mjs` caches compiled plans by document identity; `invalidateMotion` must run after in-place document edits. The route renderer colors affected segments and the pose list marks affected points. Motion settings lists each violation with a correction and a button selecting the affected pose.

Geometry belongs to each exported shot's `rig` object. Change front wheel spacing and camera distance behind the axle whenever leg extension changes. Defaults are estimates: 0.60 m spacing, 0.22 m offset, and the user's 0.08 m wheels. Speed and acceleration defaults are planning assumptions. Gimbal range defaults come from the published controllable ranges recorded in CAPABILITIES-2026-10-26.md; they are not calibrated encoder bounds. Existing documents without a rig configuration acquire defaults in the UI.

The planar model uses camera center C, forward vector f, lateral vector l and axle A = C + offset*f. Enforcing no sideways motion at the front axle gives Cdot·l + offset*headingDot = 0. The implementation integrates heading with RK4, backwards for forward travel and forwards for reverse travel. Wheel velocities are forward velocity plus/minus half the wheel spacing times angular velocity. See [WPILib differential-drive kinematics](https://docs.wpilib.org/en/stable/docs/software/kinematics-and-odometry/differential-drive-kinematics.html) for the track-width/wheel-velocity relationship. Camera heading conventions here are clockwise from local +Y.

Explicit axle turns move the camera center around the powered axle. Follow mode derives heading; keyed mode preserves authored headings and checks for sideways wheel motion. Forward is the default. Explicit Auto direction compares geometric/travel-range violations, not timing violations, between whole-route forward and reverse candidates. It does not insert mixed-direction maneuvers, optimize obstacle clearance, or guarantee a feasible hardware trajectory. A follow segment joined to a keyed axle turn may require adjustment; discontinuities remain visible as violations. Sampling targets 20 ms, capped at 12,000 intervals for long shots, so checks are approximate.

Aim can remain base-relative or counter-rotate pan to maintain a fixed world direction. The latter disables the authored pan graph and uses World aim in Motion settings. Equivalent pan angles within the configured range are preferred where possible. Checks cover wheel speed/acceleration, base turn rate, lateral slip, gimbal travel and gimbal rate. Auto direction can reduce pan-limit violations; unresolved issues remain highlighted. No physical calibration, coupled gimbal inverse kinematics, collision checking or base execution is implied. Preview remains available to inspect problematic shots.

Set Home reanchors both planning drafts at their first compiled pose and resets the current rig to zero position and heading. Undo restores both drafts, previous home, rig pose and timeline time. The grid’s +Y axis is the newly declared forward direction. Home remains session-only; saved drafts retain translated coordinates. Base motion remains entirely simulated.

Validation: 18 Node tests cover curve editing, renderer reuse/cadence, sampled differential-drive constraints, axle pivots, world-lock direction choice, and invalid planning settings. In-app browser checks covered Space playback/pause, origin reset and Undo, geometry edits, graph menu, divider keyboard resizing, and a real feedback save/toast. Twenty Python bridge/feedback tests also pass. These checks do not measure hardware accuracy or real display FPS.


## Automatic timing, moving view and aim targets · 11/07/26

Both planning tabs now expose the same graph/timeline. Sequenced Route keeps its step-entry panel and uses keyed base rotation by default so signed forward distances and explicit axle turns retain their authored headings. Posed Path defaults to forward path-following. Older drafts receive the forward preference when first upgraded to automatic timing. Explicit Reverse and Auto remain in Motion settings. Auto no longer reverses merely to avoid a speed/acceleration warning.

Automatic timing runs after committed edits, on loading a shot, and from Fit timing. `fitTiming` in sequence.mjs uses peak sampled wheel velocity, wheel acceleration, base yaw rate and gimbal rate to find a time-dilation factor, with a 3% margin and up to six verification passes. All travel times and waits scale together; normalized curves, positions and relative channel phase remain intact. The UI reports an adjustment with a toast. The exported `originalTiming` stores pre-adjustment times by pose ID; Original timing restores matching poses and disables automatic fitting. Undo restores the complete previous document. This is conservative global slowing, not a fastest possible per-segment velocity optimizer. It does not speed up an already slow shot. Hard travel limits, coincident targets and sideways wheel motion stay flagged; slowing cannot fix them. Six passes and the 600-second field bounds cap fitting, with remaining failures visible. The sampler's finite resolution is not continuous-time certification or a jerk limit. Calibrate the rig limits before using them for hardware execution.

Follow rig translates the viewport with the camera position at fixed view scale. It leaves yaw/pitch orientation unchanged, so the floor grid moves and the rig remains centered. Turning it off restores the scene-centered view. This is independent of gimbal aim and sends no hardware commands.

The Gimbal aim selector lives beside graph controls, or beside the manual aim pad in Remote Control:

- Axis keyframes preserves base-relative pan, tilt and roll animation.
- World locked derives pan from a fixed scene yaw, entered next to the mode. Tilt and roll remain authored. It is a direction lock, not a fixed subject position.
- Aim target stores world-space `tx`, `ty`, `tz` metres per pose. Select a pose and drag its aim marker in the 3D viewer to change target X/Y; animate target height and coordinates using the graph. These channels support the same Bézier handles as the other channels. Pan and tilt derive from camera-to-target direction; roll stays authored. Switching into target mode seeds missing targets two metres along each compiled keyframe's current camera direction, preserving keyframe aim. That depth is a convenient editing distance, not measured subject range. Existing targets survive switching back to axis mode.
- Smooth follow is a simulated first-order yaw follow with editable time constant, 0.05–5 seconds. Pan keys specify follow offset. Tilt and roll stay authored because the simulated base has no pitch/roll trajectory. Compilation makes scrubbing repeatable. This is not an emulation of Hohem's full internal stabilizer.

Target axes are an idealized camera-orientation solve, not calibrated gimbal joint IK. The visual camera height is still 1.1 m. A physical target solve needs measured camera extrinsics, gimbal axis geometry, joint references, limits across postures and measured tracking error. The existing encoder/optical evidence in CAPABILITIES-2026-10-26.md shows why raw encoder readings must not simply be treated as world pan/tilt/roll.

### Teaching and native follow-mode integration

The intended physical teaching operation captures unwrapped wheel counts and all timestamped raw gimbal readings when the rig button is pressed, including changes made with the on-gimbal remote. Preserve those observations alongside derived base pose and camera orientation, with calibration/version/reference identity. Do not reconstruct raw measurements from edited targets. The same operation should serve the physical button and web capture, reject stale/moving samples with an actionable message, and show a saved-point receipt on the OLED and web UI. The current Save point / Update aim implement this workflow only for simulated poses.

Native X3 SE modes are documented locally in PROTOCOL.md: 0 Pan Follow, 1 Pan/Tilt Follow, 2 All Lock, 3 POV. A mode write shares packet 7C with rocker selection and follow-speed index, so integration must read fresh 57 settings, preserve other fields and verify readback. Only the documented PF/Lock tests establish current physical evidence; this UI does not issue mode writes. [Hohem's beginner tutorial](https://www.hohem.com/tutorial/isteady-x3/other-x3-en-beginner-tutorial) distinguishes the native working modes. A future executor must choose either native follow behavior or host-authored orientation control deliberately, rather than letting both fight over aim. Encoder telemetry remains necessary to monitor actual orientation and catch loss of reference.

Validation for this iteration: 23 Node tests and 20 Python tests. Added checks cover timing shape preservation, rate compliance, unfixable geometry, target orientation, deterministic smooth follow, and fixed rig projection with moving grid. Browser checks covered auto-retime receipt, target dragging and Undo, Sequenced Route timeline visibility, and manual driving with Follow rig. No hardware movement or firmware changes were performed.


## Set Home placement semantics · 11/07/26 correction

The user confirmed that Set Home relocates the reusable path to begin at the current rig position and forward, rather than preserving old room coordinates. Current pose becomes X=0, Y=0, heading=0; local +Y is the new forward. Each planning draft is translated by its own first camera position and rotated by the negative of its first compiled heading. This aligns path starts in follow mode as well as keyed mode. World aim and target positions rotate with the path; relative gimbal angles remain unchanged. Manual current aim is retained at the reset. Playback restarts at time zero, and Undo restores both draft documents, current pose, prior home and playback time. Pose rows show compiled headings when path-following is active, instead of dormant authored headings. No physical reference or motor command is created.

`anchorPathAtHome` in sequence.mjs performs the pure validated transform. Normal X/Y or target handle pairs with matching time fractions remain ordinary rotated Bézier handles. Independently timed axes cannot generally become one cubic after rotation. Optional `point.curveMix[channel]` preserves them exactly as a weighted sum of cubic residuals relative to linear interpolation. A term stores weight, delta and four control values. Validation bounds terms and values, graph rendering samples the exact result, and further rotations combine matching terms. Such a compound curve supports keyframe edits; selecting a Keyframe type preset explicitly replaces its handles with an ordinary cubic. The UI explains this and does not draw misleading single-cubic handles. Timing and spatial shape remain intact when setting Home.

Regression tests in tests/home.test.mjs execute the actual Home and Undo handlers and verify heading reset, path placement, exact rotated samples for unequal time handles, target transforms, repeated follow-mode resets and recovery. 27 Node tests and 20 Python tests pass. In-app checks use simulated manual turning/driving before Home; no hardware movement was involved.

See [Blackmagic Camera research](history/BLACKMAGIC-CAMERA-RESEARCH.md) for supported REST control and custom streaming, the proposed local WebRTC monitor, and the supplied Mac launch-crash analysis. Pixel video reception is now tested; camera API control remains future work. See the Pixel camera monitor section below.

## Aim spheres and ghost poses

Aim target mode draws a sphere at the sampled `tx/ty/tz` during playback and graph scrubbing, even without a selected key. The selected key's target crosshair remains the editing control. **Onion Skin** samples earlier/later positions along the base path at an adjustable distance in the current ft/m units. Counts range from 0 to 5 on each side of the playhead. Arc length is estimated from 64 samples per incoming segment and cached with the route; long waits do not reduce segment resolution. Ghosts include framing and sampled aim targets, fade with sample distance, stop at route endpoints and do not stack on stationary holds or pure turns. Unit switches preserve the physical spacing. View settings are session-only and change no saved points. Remote Control has no path ghosts.


## Pixel camera monitor

The camera-with-Wi-Fi icon toggles a bottom-right mini preview over the route. Its expand/shrink control changes its size without replacing the scene; hiding it does not stop reception. The lower-left controls puppet the simulated rig. The monitor also remains available alongside the Live USB controls, with reserved space so it cannot cover movement or Stop. Only Live USB controls send hardware commands. No fresh video is a button opening streaming settings with the specific failure and retry controls.

The first implementation uses `video_receiver.py` and the Mac's installed FFmpeg with SRT support. It listens only after **Start / retry**, bound to the selected current Mac IPv4 address on UDP 8890. SRT requires a generated passphrase. The control HTTP bridge stays on `127.0.0.1:8766`; video status, addresses and JPEG reads require the session token. Stop receiver terminates FFmpeg and clears the frame. Server shutdown also stops it. Switching views or closing the browser does not stop the receiver; use Stop receiver when finished.

Frames are decoded to fit within 960 × 540 at 12 fps, held only in memory, and fetched by the monitor at roughly 12 fps. This is a video-only preview, with no audio, recording or camera settings control. It is not a full-quality feed or a measured low-latency guarantee. Frames older than two seconds are no longer served, and the monitor dims stale video. Keep the phone stream at a modest resolution/bitrate for the first test. FFmpeg can decode codecs independently of the browser; H.264 remains the initial test choice.

Pixel setup:

1. Keep Mac and Pixel on a network that permits communication between clients. Public/guest Wi-Fi can prevent this even when both show the same network name.
2. Open the camera mini preview, then its gear button. In Camera stream settings, select the Mac's current address and Start / retry.
3. Download stream settings. Transfer `Open-Gimbal-Stream.xml` to the Pixel, then use Blackmagic Camera's Live Stream → Import Stream Settings. Choose **Open Gimbal Local** and **Desk preview**. This profile targets H.264 up to 1080p30 at 3 Mb/s. Start streaming on the phone.
4. On Android 3.5.1.0044, the user found that import leaves **Passphrase blank**. Enter the displayed **stream passphrase** in Live Stream → Passphrase manually. Do not use the Remote Camera pairing password. The XML contains this passphrase. It is not included in logs or saved shots. Receiver details redact it before displaying FFmpeg errors. The generated key is stored privately in `.video/receiver-key` with owner-only permissions, so bridge restarts preserve imported settings. Removing that key generates a replacement and requires reimporting. Changing network address requires an updated destination.
5. A fresh image and Receiving status establish decoded video. If waiting, check the selected platform/server, destination, passphrase, phone streaming state and local network. If the sender disconnects, use Start / retry before starting its stream again. A failed stream preserves the shot and simulation state.

The XML follows Blackmagic's January 2026 Streaming XML format. The user confirmed successful import on Pixel version 3.5.1.0044 and started streaming. The receiver subsequently reported SRT rejection 1011, Password required or unexpected. The phone’s imported Passphrase was blank, requiring manual entry. After entering the passphrase, the Pixel connected and fresh 960 × 540 frames rendered in the in-app browser. The native Remote Camera controller and HTTPS API on phone port 4444 are separate from SRT output. A timeout on that API does not establish a certificate problem; no TLS verification bypass is included.

Validation on 2026-11-07: an encrypted locally generated H.264 SRT test pattern reached the decoder and rendered in the in-app browser. The real Pixel subsequently connected after its passphrase was entered manually and Codex received macOS Local Network permission. Fresh 960 × 540 phone frames were verified in the in-app browser. Glass-to-glass latency and concurrent recording remain unmeasured. See `BLACKMAGIC-CAMERA-RESEARCH.md` for sources and remaining camera-control research.

Additional tests: `.venv/bin/python -m unittest -q tests/test_video_receiver.py`. These cover bounded chunked JPEG parsing, stale-frame rejection, local bind validation and XML/receiver credential consistency. `tests/route-render.test.mjs` covers aim-only redraw and ghost toggle behavior.


## Viewport layout and feedback pass · 11/07/26

The route and graph now take the full planner width. The lower-left driving controls are compact, collapsible and do not require internal scrolling. Saved poses and relative-step input are available through **Poses**, in the settings drawer, rather than a permanent right pane. Import/export are labeled icon buttons in the top bar; example loading stays with saved poses. No draft data was migrated or removed.

The camera preview is a bottom-right overlay with its own settings, expand/shrink and hide buttons. On narrow layouts an expanded camera moves above the manual controls rather than covering them. Stream setup lives in the settings drawer. The drawer header stays reachable while scrolling; Settings toggles it open/closed. Opening settings clears manual input and pauses simulation. On the live-control panel, space is reserved beside or above the iframe for video.

Connection chips show ESP32 USB state, the ESP32's fresh gimbal report, and stream receiver state. A stale or disconnected bridge reports the gimbal as unknown. Stream status is polled even when the mini preview is hidden; frame downloads happen only while visible. Signal strength is not exposed by the current bridge, so the UI does not invent bars or percentages. The camera/Wi-Fi symbol denotes video reception, not measured signal strength.

Motion settings group base movement, tripod geometry, base limits and gimbal limits into compact rows. The old Double travel times shortcut is removed. Automatic Fit timing remains the constraint-aware timing operation.

Feedback outcomes: #1 moved the permanent sequence pane to Poses and import/export to the toolbar; #2 compact floating driving controls; #3 camera/Wi-Fi toggle and separate setup; #4 Onion Skin counts/fading; #5 clickable stale-video recovery; #6 grouped motion settings; #7 removed arbitrary double-duration action; #8 Settings toggle; #9 independent connection chips. #10 is captured in the following backlog and remains open.

## Backlog: shared sequence and “shitty cameraman”

Feedback #10 proposes one authored sequence with two ways to add movement: capture a pose or enter a relative step. This fits the existing shared sampler and graph. Before merging the tabs, define how existing independently saved Posed Path and Sequenced Route drafts are selected/imported without overwriting either, and whether relative steps remain symbolic when earlier keys change. Preserve both drafts until that migration is implemented and checked.

A separate cameraman workspace could use the live stream to keep a selected subject within an editable framing box. Start with a simulation-only prototype: manual subject selection, visible tracking confidence, adjustable framing offset, dead zone, reaction delay, smoothing and bounded catch-up speed. Behaviors could range from steady framing to delayed, imperfect corrections. Show predicted pan/tilt and base motion on the route before considering a hardware executor.

Live autonomous movement requires measured gimbal orientation, calibrated limits, base odometry, command leases and stop behavior on stale video, subject loss or controller disconnect. Stream decoding alone supplies none of those. Subject tracking, behavior generation and autonomous base/gimbal commands are not implemented. Record this as a feature idea, not a working tab or hardware capability.

## Distance ghosts and grouped graph timing, 2026-11-07

The graph supports multi-channel overlays and whole-pose timing selection. A grouped edit creates one Undo step and commits only after a valid pointer release; Escape or pointer cancellation discards it. Invalid grouped transforms preserve the shot and explain how to recover. Channel selections and key selections are editor state, not exported animation data.

Validation: Node model/renderer checks cover atomic grouped transforms, duplicate-axis selection, shape preservation, minimum transitions, arc-distance interpolation, endpoint clipping and stationary paths. In-app checks exercised X/Y overlays, Shift selection, grouped dragging, proportional scaling, rig-limit adjustment, Undo and distance ghosts. Browser test edits were undone. No hardware commands were sent.

## Spatial aim curves and directional ghosts, 2026-11-07

Aim target mode shows each saved aim ball and a purple sampled target trajectory. Click a ball to select its pose and expose incoming/outgoing purple handles. Drag a ball or handle using **Aim: XY plane** for horizontal changes or **Aim: height** for Z. Height drag uses vertical screen movement at the current view scale, including Top view where height itself is not visible; the drag readout shows Z. Graph Aim height remains available for exact values.

Spatial handle editing links TX/TY/TZ timing fractions to TX, giving one 3D cubic segment. It preserves target endpoints, base curves and authored arrival times. The existing automatic timing pass may extend a shot to meet configured limits. Rotated compound target curves show an explanation instead of misleading handles; use a graph interpolation preset to replace those compound curves first. A completed drag is one Undo step; cancellation discards the draft. Target geometry shares the document cache with the base path.

Earlier onion skins are blue, later skins red, including tripod, camera framing and aim sphere. The current rig keeps its normal colors. Distance spacing and fading are unchanged. Tests cover XY and height handle changes, target height movement, cancellation and tint isolation; in-app checks verified XY/height edits and Undo without hardware movement.

## Path easing menu and right-button navigation, 2026-11-07

Right-click a saved base point or aim ball to choose Smooth / flatten, Linear, Ease in or Ease out. The menu labels its scope: Base XY or Aim XYZ. Presets replace that scope's curves on the adjacent incoming and outgoing segments, matching the graph presets through the shared `applyPreset` helper. They preserve point positions and unrelated channels. Automatic rig timing may subsequently adjust duration. Undo restores the complete pre-edit shot.

Right-button movement of at least four screen pixels pans, even when the gesture starts on a vertex. It suppresses the easing menu on release and never edits a point. A stationary right-click opens the menu; Shift-left-drag remains available for panning. Alt-right-click retains feedback capture. Menu arrow keys navigate, Escape dismisses, and playback blocks easing edits.

Validation: 41 Node tests passed, including preset scope, adjacent segments, menu hit selection and right-drag pan without edits or menu activation. In-app checks verified base/aim menus, applying aim easing and Undo. The right-button drag was verified through renderer pointer-handler tests. No hardware commands were sent.

### Spatial smoothing correction, 2026-11-07

The original Smooth / flatten path preset collapsed spatial handles to zero. That creates ease-to-stop timing along straight segments, not a rounded spatial corner. The path menu now calls this **Smooth path** and aligns the selected vertex's incoming/outgoing handles along the neighboring-point direction, with lengths one-third of each adjacent chord. XY or XYZ timing fractions are linked. Coincident segments retain zero handles; endpoints use a one-sided direction. This is geometric tangent alignment, not a guarantee of continuous speed or hardware feasibility. Other endpoint handles remain unchanged.

The single-channel graph preset retains flat value-versus-time tangents. Regression tests distinguish rounded spatial paths from straight chords, cover 3D targets and repeated points, and preserve graph flatten behavior. All 43 Node tests passed. The corrected aim preset and Undo were checked in-app; the browser test edit was undone.

## Independent timelines, aim gizmo and ground fade, 2026-11-07

The gimbal graph is above the base graph. Both use the same horizontal seconds scale, but selection, value edits, key insertion, deletion, holds and grouped retiming operate on their own list. `mountTrackGraphs` adapts each list to the graph editor and merges back only that list. `sampleRaw` samples both at the same timestamp before `compileMotion` derives base heading, target aim and joint limits. Total duration is the longer track. Route sampling includes segment times from both lists. Export/import, Undo, automatic timing restoration and Set Home support both lists.

Select an aim ball or gimbal target key to expose red X, green Y and blue Z translation arrows. Drag an arrow to change only that coordinate; free ball and curve-handle drags still use the XY/height chooser. In Top view, Z projects to zero length, so the height arrow uses a diagonal screen handle. Release creates one Undo step; Escape or pointer cancellation discards the draft. Coordinate values remain available in the graph.

The ground grid has a circular radial opacity mask in world space, enclosing the sampled base path and current rig with a margin. It fades into the viewport background before its generated outer rows. The mask applies only to the grid, before drawing paths, controls and the rig. The existing geometry cache remains in use.

Gimbal limit issues now identify the affected gimbal key. The existing Auto travel direction compares forward and reverse base solutions against geometric/joint violations. A general base-compensation solver is not implemented: it must preserve differential-drive constraints and distinguish speed violations from unreachable angles. Timing dilation cannot fix an unreachable target or joint range. These cases remain visible in Motion issues with recovery guidance.

Validation: 54 Node tests cover migration, independent sampling and timing, capture/delete scope, joint-limit attribution, home transforms, shared timing dilation, constrained XYZ gizmo drags, top-view height, cancellation, radial compositing and existing planner behavior. Browser checks verified gizmo height movement, independent numeric retiming, gimbal-only capture and Undo. Test edits were undone. Desktop and 390×844 viewport layouts were checked; the viewport override was reset. This was not a physical touch-device test. Hardware control was not exercised.

## Compact timeline controls

Each track has a labeled chevron to collapse its controls and graph. Collapse preferences persist locally across reloads and do not change the shot. The remaining expanded graph uses the available editor height; collapsing both gives more room to the route preview. Time and Value retain inline text labels and units. Capture, select-all, timing scale, easing, apply and frame actions use icons with accessible names and hover help. Playback, return-to-start, route framing and Settings also use icons; the global Stop retains its text label.

Verified collapse/expand independently, persistence after reload, and desktop/narrow layouts in the in-app browser. No shot edits or hardware commands were required. The existing 54 planner checks pass.

## Tier 1 closeout batch and Tier 2 preparation, November 8

The third tab is now Shitty Cameraman. Choose Demo subject, Select demo subject, then Preview following to exercise bounded simulated pan/tilt. Phone stream uses the same JPEG feed as the mini-preview. Click a textured region to select it. Frame X/Y and dead zone define the composition guide; reaction delay, smoothing and max speed shape following. A low-confidence match or a frame older than 500 ms stops following and asks for reselection. This patch tracker can lose an object on occlusion, scale changes or cuts. It does not recognize a person or recover automatically after loss. The base stays stationary and no tracker command reaches hardware.

Poses now includes relative-step entry in Posed Path. Open saved route retains the old route draft and its independent storage key. It opens the legacy editing workspace, not a destructive migration. Clicking Posed Path returns to its draft.

Browser autosave retains the preceding revision. Settings → Recover previous save validates that revision before restoring it and retains the previous raw value separately. Export stored draft can rescue malformed JSON. An invalid saved shot blocks automatic writes; a valid import is also a recovery path. Home, manual pose, playhead, selection, orbit/pan/zoom, onion settings, channel overlays and manual-panel collapse are stored per draft. Playback never resumes automatically. Timeline collapse remains a shared local preference. Camera credentials are not persisted in view state.

Selected graph keys expose Free, Aligned and Linked handles. Linked mirrors the tangent's time/value extent across the key, bounded by neighboring handles. Aligned keeps the opposite time extent while matching slope. Coupling uses seconds rather than segment fractions so unequal segment durations still align. Graph Delete/Backspace deletes the selected keys in that track; viewport deletion deletes its selected key. Cmd/Ctrl-Z restores one committed edit. Spatial handle linkage remains the existing XYZ coupling, not the graph's opposite-handle linkage.

The Stream chip has Start / retry and Stream settings nearby. Video session renewal handles a restarted bridge; the tracking view can request frames even while the mini-preview is hidden. Settings displays local request duration and decoded-frame age. These omit phone capture/encoding latency and are not glass-to-glass measurements. Retry is explicit and retains the shot.

Settings includes a telemetry demo with freeze, reboot and encoder-fault actions. These values are labeled simulated and cannot authorize physical teaching. See TELEMETRY.md for the integrated feedback contract and bench checklist. NETWORK.md covers USB provisioning, local discovery, authentication, ownership and the unverified physical Wi-Fi gate.

New module map: workspace-store.mjs handles draft backups/view state; tracking.mjs implements pure image matching and framing; cameraman.js mounts its simulation workspace; telemetry.mjs supplies diagnostic state classification/demo; connections.js mounts nearby connection menus; rig_network.py handles discovery/pairing/authenticated TCP; RigNetwork.h handles station Wi-Fi and authenticated command framing without changing BLE packet semantics.

Validation for this batch: 60 Node model/renderer tests and 35 Python bridge, feedback, video and network tests pass. JavaScript syntax checks and Python compilation pass. ESP32 firmware compiles with the documented huge_app partition, using 1,703,667 bytes of application flash and 66,188 bytes of global RAM. A temporary Bonjour advertisement verified discovery parsing and was removed afterward. In-app browser checks covered sustained demo tracking, stale-video recovery, handle modes, keyboard Delete/Undo, persisted onion settings, empty discovery and session renewal after bridge restart. Authored test edits were undone. Desktop and 390×844 layouts were inspected and the viewport override reset. Evidence images are output/tier1-cameraman-desktop.png and output/tier1-cameraman-narrow.png. No ESP32 was attached; no firmware was flashed or physical motion requested. Phone tracking, real-stream reconnect, glass-to-glass latency and CPU measurements remain unverified.


## Teaching and camera preparation, November 8

`measurements.py` owns measured references, calibration, odometry and the private teaching library. `usb_web/teaching.js` exposes the bench simulator, hardware readiness, calibration and stationary capture through authenticated bridge APIs. Browser-authored poses cannot enter the hardware measurement stream. See [TELEMETRY.md](TELEMETRY.md).

`camera-track.mjs` validates and samples optional `cameraTrack: {version: 1, keys: [...]}` in existing shots. Keys have independent `id`, `channel`, absolute `time`, `value` and outgoing `interpolation`. Up to 128 camera keys are allowed, with no duplicate channel/timestamp. Channels are zoom ratio, ISO, shutter seconds and white-balance kelvin. Zoom supports smooth, linear and step; the other settings step. Values before a channel's first cue remain unspecified. Current ranges are planning bounds, not discovered device capabilities.

`camera-track-editor.js` adds a third collapsible Camera timeline with shared playhead, key selection and numeric editing, deletion and Undo. It is a prototype: no draggable Bézier handles yet. Camera keys participate in shot save/export, total duration and automatic whole-shot timing adjustments. Editing one camera key leaves base/gimbal timing untouched. Camera readouts preview planned values; they do not change the stream, physical camera or preview frustum. Scrubbing never records or writes settings.

[BLACKMAGIC-CAMERA-AUTOMATION.md](BLACKMAGIC-CAMERA-AUTOMATION.md) records official REST API evidence and the next device checks. The pure camera write-readiness gate requires verified capabilities, fresh connection and timeline ownership, but no live API adapter is installed. Shitty Cameraman's fixed-size patch tracker cannot measure subject scale; automatic zoom needs a scale-aware tracker and a verified zoom adapter first.

## Printable checkerboards, November 16

The separate Motion lab service on port 8765 now links `/cube-tags` to `/checkerboard`.
This print tool does not connect to hardware. `checkerboard_tags.py` validates plate
size, square counts, white border, polarity and thickness; cells stay square and
extra space becomes border. Defaults are 210 × 150 × 2 mm, 10 × 7 squares at 20 mm
pitch, matching the existing Motion lab calibration. Custom layouts export their
measurements in `board.json` but do not reconfigure the calibration solver.

Geometry export contains registered black/white STLs and a two-part 3MF. P1S print
export additionally invokes installed Bambu Studio, reuses the tested manual swap
postprocessor, and checks the actual first-layer extrusion raster with OpenCV.
Only one black-to-white change inside layer one is accepted. It packages the
patched sliced 3MF, raw G-code, audit and raster; no printer upload occurs. The
profile is P1S 0.4 mm, ordinary PLA, textured PEI, 220°C / 60°C and 0.2 mm layers.
The previous coupon project template is bundled under `assets/printing/`.

Checks: `.venv/bin/python -m unittest -q test_checkerboard_tags test_cube_tags` and
`node --check web/checkerboard.js`. Mesh tests cover nonoverlapping, watertight
materials and checkerboard detection. Default 10-layer and custom 3-layer slices
passed manual-pause and raster checks. In-app checks covered navigation, invalid
width recovery, custom settings persistence and the P1S kit download. Physical
printing of the new checkerboard is still pending.

## November 29 Wi-Fi connection feedback

The connection popover follows actual bridge state after connect/disconnect: verified transport and rig ID, waiting, stale feedback, or actionable connection error. It no longer leaves the request receipt displayed indefinitely. `tests/connections.test.mjs` covers these states; the browser verified disconnected and verified Wi-Fi receipts. Base firmware battery-network-v10 separately allows 2.5 seconds for a pending Wi-Fi telemetry frame, while motor deadlines remain unchanged. See docs/BATTERY-MONITOR.md for physical test evidence and remaining power-source validation.

## Combined manual control, November 29

Prepared `combined-rc-v11` combines the current base firmware with the existing
0x67 BLE gimbal joystick protocol. `GimbalRemote.h` owns BLE only and does not
initialize motor/encoder/button pins. Gimbal status, motion, errors and encoder
readings have separate telemetry fields. `JSTOP` stops only the gimbal; global
STOP, the physical stop, and controller connection loss stop both. Planning
playback remains simulated. Physical combined Wi-Fi/BLE validation is pending.

`rc-input.mjs` handles radial deadzones, neutral-after-interruption and wheel
mixing. Full steering while translating defaults to 50% turn strength; neutral
forward input still permits turning in place. Motor ramps remain firmware-side.
`live-gimbal.js` owns an independent expiring joystick gesture for manual pan/tilt.
Remote Control offers Keyboard/buttons, Game controller, and Controller test
without motion. Standard gamepad axes 0/1 drive the base, 2/3 pan/tilt, B/circle
stops. No new third-party dependency. Native Gamepad API layout follows
https://www.w3.org/TR/gamepad/ . Unsupported mapping blocks movement explicitly.

Actual attached USB controller identifies as PowerA Xbox Series X EnWired
Controller Seafoam Fade, VID 0x20d6 PID 0x200d. macOS USB sees it, but Apple's
GameController framework returned no controllers and the in-app browser exposed
none after user input. Physical gamepad input verification remains blocked by
host/device recognition; do not describe the virtual GamePad-1 HID entry as a
verified physical controller. PowerA lists Xbox/Windows support:
https://www.powera.com/p/xbox/xbox-series-xs/controllers/wired/enhanced-wired-controller-for-xbox-seafoam-fade-1518828-02/

Firmware build uses the sketch's `partitions.csv`: one 0x280000-byte application,
existing NVS at 0x9000 and LittleFS at 0x290000 unchanged. No OTA slot. Compile
with esp32:esp32:esp32:PartitionScheme=huge_app and the verified NimBLE 2.5.2 library; the local CSV overrides the table.
Do not use the generic huge_app partition table when uploading this build.
For the v42 USB test firmware, use the [TLS build and verification instructions](CLOUD-CONNECTION-AUDIT.md#v42-forced-reconnect-on-the-usb-powered-rig) so the reduced transmit buffer is linked. The partition layout is unchanged.
Saved calibration, directions, pairing and logs must be verified after upload.
Regression checks include tests/rc-input.test.mjs, tests/live-gimbal.test.mjs,
tests/test_combined_gimbal.py and existing base/bridge tests. UI preview checked
without a hardware connection; no movement commands were issued.

### Upload and initial hardware verification

Installed combined-rc-v11 over USB, flash hashes verified. On boot 56, calibration
factor 21.03354, wheel directions LOW/LOW and confirmed flags survived; LittleFS
logging healthy, OLED errors 0, encoder errors [0,0], Wi-Fi joined existing network.
154 USB reports captured in runs/combined-rc-v11-usb-2026-11-29.json. No motion
requested. BLE scan ran and returned Gimbal not found; powered/discoverable gimbal
handoff requested. Free heap after scanning was 29,780 bytes, so connected BLE
memory/latency remains an explicit validation item. 82 Node and 44 Python/native
checks pass. Native tests compile actual joystick guards and verify the custom
partition boundaries. Hardware direction/feel and concurrent base/gimbal motion
are still unverified for this build.

### Combined radio memory and request scheduling follow-up

The initial Bluedroid combined build exhausted byte-addressable heap during BLE
scan/connection. USB traces captured failed C++ allocations in BLE scan/client
code, and incomplete String-built reports. This was reproduced by
`PYTHONPATH=. .venv/bin/python research/check_combined_connection.py --output runs/check.json`.
The first networking-only fix did not resolve the connection memory pressure.

Build combined-rc-v18 uses checksum-verified NimBLE-Arduino 2.5.2, pinned by a
compile-time version assertion. Run `python3 research/prepare_verified_nimble.py`
to extract the already-reviewed cached archive, then compile with
`--library /tmp/open-rig-verified-libraries/NimBLE_Arduino-2.5.2`.
See research/DEPENDENCY-AUDIT-2026-11-29.md and the NimBLE verification JSON.
No global dependency upgrade was performed. The archive includes its bundled
NimBLE/NPL/tinycrypt sources; provenance verification is not a full security audit.

Status JSON now uses the existing bounded serial buffer instead of allocating
large String chains. Wi-Fi signs directly into its pending output buffer using
one preallocated HMAC context, checks all signing results and retains signature
and sequence validation. JSON escaping and bounds failures are tested.
Telemetry distinguishes usable 8-bit internal heap from total internal heap.
Bluetooth scans retain no unrelated device records, stop at the target and use
an 80 ms interval / 40 ms window. The 4 KB connection worker reports measured
stack headroom. OLED address formatting no longer allocates a temporary String.

Status and angle requests previously could share a BLE write burst, producing
fresh angle feedback but intermittent general status. GimbalQuerySchedule
spaces regular writes by at least 20 ms and prioritizes status over angle
polling; motion remains on its 60 ms cadence and emergency Stop can bypass the
normal spacing. Actual scheduler tests exercise simultaneous motion/query
cadences and clock wraparound. Physical base/gimbal driving remains a separate
operator test, not established by connection-only evidence.

Spacing alone did not eliminate intermittent 0x57 general-status replies:
the v17 soak received 859 signed reports over 90 seconds, with angle feedback
never older than 501 ms, but general status sometimes older than eight seconds.
Version 18 treats either checksum-validated 0x57 status or 0x84 angle feedback
as evidence of a responsive gimbal. General-status delay remains separately
visible through gimbal_status_delayed and both feedback-age fields. Invalid
checksums and partial packets cannot refresh readiness. Motion command leases,
heartbeat expiry and Stop behavior are unchanged.

The browser gimbal release handler now ignores lost-pointer-capture after an
already-handled release, preserving the requested deceleration. Controller
discovery instructions are hidden when Keyboard / buttons is selected.
Regression verification: 83 Node tests and 48 Python/native tests passed.

Final v18 USB upload verified flash hashes. Connection-only evidence is saved in
`runs/combined-v18-connected-2026-11-29.json`: 850 authenticated reports over
90 seconds, one boot (76), 710 connected reports all with fresh feedback,
angle age at most 535 ms after connection settled. The first scan missed the
gimbal; a retry found it. No motion was requested. OLED and encoder errors were
zero, local logging healthy, direction confirmation and battery factor 21.03354
preserved. Usable byte heap ended at 74,624 bytes (minimum 62,168 connected),
connection-worker stack headroom 2,352 bytes.

There was one 1.24-second host receive gap. Adjacent device report timestamps
still advanced by 105 ms, maximum firmware loop remained 10.018 ms, and no
network disconnect occurred: evidence points to delayed delivery rather than a
firmware stall. Maximum pending network send age reached 1,014 ms. This idle
soak does not establish command latency under motion; retain monitoring for the
next operator-controlled test rather than claiming latency is fully resolved.

### Controller connection follow-up

See [CONTROLLER-INPUT.md](CONTROLLER-INPUT.md) for the Chrome detection evidence,
opt-in direct WebUSB path for the exact attached PowerA model, and keyboard
selector focus fix. Direct USB begins in no-motion preview and feeds the same
neutral/Stop/focus gates as native Gamepad API input. No driver or library install.
85 Node tests and 20 bridge tests passed; physical USB verification is separate.

## Field feedback and on-rig menu, November 29

Feedback #1–14 is tracked by the original IDs in the local note store. The existing
Posed Path relative-step workflow and Shitty Cameraman simulation resolve #1's UI
structure. Autonomous subject-following hardware remains a later milestone.

Device controls now share the header: OpenRig, Gimbal, Controller and Stream.
OpenRig includes an outlined battery icon and fresh percentage; unknown/stale
voltage never becomes 0%. USB-only operation shows a concise missing-battery
notice with a detailed hover explanation. A failed connection is a disconnected
rig with a warning and recovery details, rather than the label “ESP32 error.”
The controller's PowerA connection action lives in its popover and disappears
when input is available. Gimbal and stream settings have their own popovers.
Close actions use the existing Font Awesome close icon. Warning/critical feedback
uses yellow/red; ordinary preview badges, channel curves and future onion skins
use neutral/cool colors.

Remote controls retain the same source, steering, base and gimbal layout in both
modes. Base speed retains separate values and units for simulated and physical
motion. Hardware ramp preferences are visible in either mode; simulation does
not model motor acceleration. Simulated controller input never starts a physical
hold. Switching workspaces exits live mode. Live input animates an explicitly
illustrative command preview, including relative speed and steering changes.
Its distance scale is not calibrated wheel odometry, and planned playback still
cannot move hardware. Gimbal speed is visible without expanding a details panel.

A bounded, collapsible Activity feed keeps recent warnings and errors, with
expandable explanations and actions to reconnect the rig, inspect encoders,
recover a draft or connect the gimbal. Encoder recovery advice distinguishes
clearing an obstruction and retrying after recovery from powering off and checking
a repeatedly failing leg connector. The backend's journals remain supplementary
persistent diagnostics. Browser activity history itself lasts for the page session.

Firmware `combined-rc-v19` implements [OLED menu task #1](https://github.com/wareabouts/open-rig/issues/1).
The home screen emphasizes battery percentage. Idle gestures: tap next, hold
700 ms select/change, double click within 320 ms back. Battery, connections,
diagnostics and About are read-only pages. Brightness, button LED and auto-home
15/30/60 seconds are saved to their own NVS namespace. A moving press remains an
immediate Stop; that gesture is consumed through release. Opening the menu stops
holds and blocks new base/gimbal movement until exit. The display remains on the
existing I²C worker, with motion-time drawing suppressed as before.

Native tests cover debounce, gestures, no trailing click after hold/Stop, menu
navigation, settings cycles, timeout and uint32 clock wrap. App tests cover fresh
battery states, actionable errors, simulated controller isolation and stale live
preview termination. No new package or driver was installed.

Validation for this batch: 92 Node tests and 42 Python/native tests passed;
`git diff --check` passed. In-app checks covered USB/no-battery state, the four
device menus, shared RC layout, existing cameraman preview and 674×852 plus
desktop layouts, with no browser console errors. Screenshot:
`output/field-feedback-ui.jpg`. Firmware upload hashes verified. Final USB capture
`runs/menu-v19-final-usb-2026-11-29.json` reports boot 82, advancing OLED frames,
zero OLED/encoder errors, local logging healthy, saved battery factor 21.03354
and confirmed wheel directions retained. No motion commands were issued.
Physical button feel/readability and preference persistence after power cycling
still need the operator check; native gesture tests do not establish those.

### OLED direct browsing follow-up (2026-11-29)

Alex confirmed the v19 home screen and physical button gestures worked. Firmware
`combined-rc-v20` removes the submenu selection step: a tap opens the Battery
page with its contents already visible, and subsequent taps cycle all seven
pages. Hold changes brightness, LED mode or auto-home duration only; read-only
pages remain visible. Double click returns directly home. Stop consumption and
motion blocking while browsing are unchanged.

Headers now include a 16×16 monochrome icon and page count. Wi-Fi and gear masks
adapt the existing bundled Font Awesome artwork; the remaining symbols are local
pixel drawings. Attribution and regeneration instructions are in
`assets/oled/README.md`. No dependencies were added or upgraded. Nineteen targeted
Python/native firmware tests passed, including direct browsing and one change per
hold without a trailing tap. The final ESP32 build passed.

V20 upload hashes verified. USB capture `runs/menu-v20-usb-2026-11-29.json`
confirmed build v20, boot 84, 73 advancing OLED frames, zero OLED/encoder errors,
healthy local logging and retained battery factor 21.03354 plus wheel calibration.
No motion commands were issued. Physical inspection of the new icon size and
browsing flow remains the operator check.

### Battery badges and OLED connection indicators (2026-11-29)

Firmware `combined-rc-v21` centers the remaining percentage inside the battery
silhouette on both home and the Battery menu page. The web OpenRig chip uses the
same presentation, including 0%; unavailable readings use an outlined battery
with a dash. The OLED header shows Wi-Fi, gimbal and controller-site icons, with
a slash for unavailable connections. Wi-Fi follows association, gimbal requires
READY plus fresh feedback, and the controller-site icon requires a heartbeat
within 800 ms. A network association alone does not indicate a controller site.
As before, OLED drawing pauses during motion; icons update again when idle.

The existing local icon generator adds gimbal and browser glyphs. No dependencies
were installed. Visual checks exercised web badges at 100%, 75%, 9%, 0% and no
reading; `output/battery-badges.jpg` records those explicitly labeled fixtures.

V21 validation: 3 device UI tests and 19 targeted Python/native firmware tests
passed; build and upload hashes verified. Post-upload USB capture
`runs/menu-v21-usb-2026-11-29.json` confirmed advancing OLED frames, zero
OLED/encoder errors, healthy local logging and retained calibrations. No motion
commands were sent. Physical icon readability still needs operator confirmation.

### On-rig base teaching prototype (2026-11-29)

`combined-rc-v22` puts Teach move first and Gimbal second. Gimbal hold connects,
retries, cancels a connection attempt or disconnects; it does not move the gimbal.
“Auto home” is renamed “Menu timeout”: it only exits idle menu browsing.
Battery fills now scale with percentage; overlapping text switches between dark
and light at the fill boundary, on the web chip and OLED battery badge.

Base-only teaching is a separate physical executor, not planner playback. Hold on
Teach move sets the start with motors disabled. Push along the actual route; tap
while stationary to mark each stop. Hold to finish. Eight stops including the
start finish recording automatically. Tap cycles 10/20/30/60/120 seconds; hold
chooses the duration. The display shows the requested duration and the longer
actual duration if needed by this prototype's speed limit. Hold again to request
return; it begins only after button release and a 500 ms delay. It retraces the
recorded wheel-space path backward, waits at the start, and a tap plays forward.
Pressing the button during either movement stops immediately. Double-click exits
when stationary. Following Stop or a fault, hold starts a fresh recording.

Since v32, Teach keeps up to eight explicit poses in RAM. Hold for the start,
tap for each keyframe, then hold to finish. The finish adds an endpoint if it
has moved. Unmarked travel does not shape the route. Only the timing grid is
subdivided. Monotone cubic wheel interpolation preserves the marks and
smoothing adjusts the acceleration budget. Fastest is the initial whole-path
time. Allow two minutes and 65536 counts of route travel.
In v33, a connected head with fresh feedback at Set start adds a head track.
Each explicit mark needs a fresh angle reply. Teach can save changes in aim
while the wheels stand still. A session begun without the head uses wheels only.
Return and Play use the same keyframe clock for wheels and head. The direction
mapping follows the [October measurement](../research/HORIZONTAL-WIDE-RANGES-2026-10-28.md).
Head feedback comes from the pan joint, attitude pitch and tilt joint. Velocity
commands on the three joystick axes are capped at 50 raw units. Larger aim changes extend the minimum duration. Pan and the tilt joint take the shortest wrapped arc between marks. Add an intermediate mark to specify a longer turn. A stale head pauses both axes of the base and the
head, with a stop after three seconds missing. Blocked motors, excessive tracking
error, or a failed write end playback. Posed Path remains simulated. Wheel travel alone cannot
guarantee floor position or clearance, especially between turns. Mark corners.

Return uses a smooth distance profile; forward playback eases between marked
segments. Feedback targets the unwrapped wheel encoder coordinates. Signed
counts/pulse (-1.28 left, +1.28 right) follow the 3200-pulse setup and journal
`runs/20261129T064348Z-battery-watch.jsonl` (clean signed interval medians -1.25,
+1.24). These values are controller scaling, not a claim of loaded positioning
accuracy. Target profile peak is at most 600 counts/s, corrections at most 1200
steps/s. Stall, >512-count tracking error, >150 ms encoder age, missing battery
reading, end/start displacement, settle timeout or a button press stop execution.
The independent timer retains the 400 ms deadline and physical button check.
Manual RC's existing brief-gap recovery policy is unchanged.

OLED transfers now poll encoders between each changed 16-byte chunk so the
progress display cannot monopolize their I2C worker during playback. Normal RC
still suppresses display updates while moving. Base/gimbal remote motion is
rejected while teaching owns the rig, including while waiting. State, progress,
stop count and instructions are reported to the computer. A persistent web banner
shows ownership and Cancel; global Stop also cancels. Computer Stop exits teaching
and releases ownership; the physical Stop retains a cancelled page for local retry. Page heartbeat expiry and
Wi-Fi peer loss do not stop a locally owned move; explicit Stop always does.
A bridge disconnect requests Stop, and loss of board feedback still requests
Stop. State transitions, marked positions and recent movement diagnostics use
the existing onboard log. Cancellation is not automatic resume.

V22 validation: 93 Node tests and 46 Python/native checks passed across the UI,
bridge ownership, physical Stop/timer behavior, OLED chunk retries/interleaving,
and the teach controller. The simulated plant uses 50 ms encoder reports and
opposite-signed wheel sensors with unequal responses; return, replay, stale/missing
feedback, no power, stall, moved start, recording limits, cancellation and timer
wrap are covered. Teach entry additionally requires confirmed directions and a
working pulse timer. `output/teach-playback-ui.jpg` is a no-hardware visual fixture,
not evidence of physical playback. No new dependency was installed. The loaded
floor test remains necessary; no autonomous movement was initiated during upload.

Final v22 USB upload verified: boot 92, advancing OLED frames, zero OLED/encoder
errors and serial report drops, healthy local logging, teach state idle and
battery factor 21.03354 retained. Capture:
`runs/teach-v22-final-usb-2026-11-29.json`.

### Continuous on-rig teaching revision (v23, 2026-11-29)

The downloaded `runs/teach-fault-onboard-2026-11-29.jsonl` contains two return
failures with `Tracking behind; stopped` in boot 93, and a successful return in
boot 94 followed by `Start moved; teach again` on play. The prior log does not
contain the exact tracking-error sample or start displacement, so it cannot
establish the physical cause of those errors. Brief I2C/magnet-read errors also
occurred, but are not the recorded terminal reasons for those three attempts.

V23 retains a taught route through short encoder interruptions. Feedback older
than 250 ms pauses motor commands and the route clock; fresh feedback resumes
with a 500 ms clock ramp. Three seconds continuously waiting ends the move.
Recording also tolerates short gaps, but rejects a recovered jump over 1024
counts because manual pushing through a missed half-turn is ambiguous. The
manual RC 500 ms policy remains separate. Physical Stop and the independent
400 ms main-loop motor deadline remain immediate.

A tracking error above 512 counts must persist for three seconds to fault.
Gross error above 2048 counts still stops immediately. Stall detection uses a
three-second window. Small start displacement up to 128 counts is blended out
through playback rather than discarding the route; larger displacement leaves
the rig stationary at the Ready page with an instruction to move back and retry.
Encoder wait/recovery totals, current tracking error and start error appear in
status. Teach state logs now include error and encoder ages. This improves
postmortems without synchronous flash writes during movement.

The recorded route is resampled at uniform wheel-distance intervals, then
optionally filtered with two (Light, default) or six (Soft) passes. Off skips
filtering. Endpoints remain fixed; interior marked points guide the continuous
route rather than forcing stops. Monotone cubic wheel interpolation avoids
overshoot and joins wheel velocity continuously. Local curvature determines
speed limits, with forward/backward acceleration passes. The nominal limits are
1800 encoder counts/s and 2400 counts/s², with correction outputs limited to
2400 steps/s and 2400 steps/s². These are conservative controller limits, not a
measured loaded maximum speed. A real direction reversal may still require a
wheel to pass through zero speed.

Duration choices are Fastest, 3, 5, 10, 20, 30, 60 and 120 seconds for the WHOLE
path. The chosen value stretches the calculated profile; too-short requests are
lengthened to its minimum. The OLED shows effective total seconds, rounded up.
Encoder pauses and final position settling can extend wall-clock completion.
Return uses the same continuous route in reverse, with at least three seconds.

The menu is now Teach move, Gimbal, Path smoothing, Connections, Diagnostics,
and About. Battery stays on Home. Brightness is fixed, the button LED remains
enabled, and idle browsing has a fixed 30-second timeout. No timeout applies
while teaching owns the rig. Smoothing applies to the next taught route. Human
state titles replace strings such as `return_prompt` on the OLED and web banner.

V23 validation: 48 Python/native checks and 93 Node tests passed. The native
plant tests cover short gaps, a three-second persistent gap, continued motion
through a marked midpoint, all three smoothing levels, fastest/10s/30s whole-path
timing, small start displacement and endpoint arrival. A no-hardware IAB fixture
verified the friendly return title and Cancel banner. Firmware compiled, uploaded
and flash hashes verified. USB boot 101 produced 67 valid status frames, zero
encoder/OLED errors, advancing OLED frames, healthy local logging, retained
21.03354 battery calibration and confirmed LOW/LOW directions. Evidence:
`runs/teach-v23-usb-health-2026-11-29.json`. No motor commands were sent. Physical
return/playback under load remains the next validation step.

### Taught playback v24

Boot 103 completed the return and stopped 24.125 seconds into forward playback.
The terminal error was 2049 wheel counts with fresh readings (32 and 31 ms),
zero playback encoder waits and both wheel counts changing. The journal records
the v23 threshold crossing but does not identify what caused the discrepancy.

V24 slows the whole route clock progressively when either wheel falls behind.
Measured error alone no longer ends a move. Position correction is capped at
550 counts/s. Wheel demand slews at 1600 steps/s², and a 100 ms filter rounds
acceleration changes. The duration selection remains the whole-path target;
catch-up can extend the run. A wheel with a sustained command and no measurable
progress for 3 seconds still stops playback. After the nominal end, an 8-second
window without improvement ends an unsuccessful settle. Physical Stop, missing
feedback and the step timer retain their independent checks.

TaughtRoute owns geometry and timing; PlaybackWheel owns rate shaping and
stall detection. Recent onboard samples include tracking error and percent of
planned pace. Each terminal event includes the peak error even if earlier notes
filled their queue. A loaded trial is needed to evaluate tripod sway.

### Controller preferences

OpenRig uses the original controller layout. Older layout URLs open the same
interface. The browser keeps independent base speeds in metres per second
and steps per second, plus gimbal speed, ramps, steering, input source and
preview preferences. Live mode and button holds reset when the page reloads.
The hosted app is the primary controller. See [deployment and device access](../hosting/README.md).
Settings shows Firebase field notes for this browser and offers optional
migration of older browser notes. Draft shots remain local.

The v32 home screen links to https://openrig-cd7c9.web.app when no controller
is connected. About → App QR always has the larger code. The Wi-Fi menu
shows join progress, four saved networks, address and station MAC. Hold
Retry to scan and restart even during a join. Tap to browse saved networks.
Hold Use to select another network. The current one is marked Active.
Gimbal offers two tilt cycles or a native recenter. Hold and release to start.
The physical button requests Stop. Native recenter cancellation is unverified.

## December 4, 2026 · On-rig menu in v26

The two-column menu replaces the earlier sequence of full-screen pages.
Press to open it. Press again to advance the blinking dot down the left
column (Teach, Gimbal, Smoothing), then the right (Diagnostics, About).
Hold for 700 ms to open the highlighted page. Opening a page does not
start recording, change settings or connect the gimbal. Follow the prompt
on the page for those actions. Double-press to go back one level. In a
taught move, a press still stops motion immediately. A double press while
idle in Teach exits the session. Normal browsing returns home after 30
seconds without input.

The header shows Wi-Fi, gimbal feedback (crosshair) and a recent controller
heartbeat (gamepad). A slash means the corresponding link is absent. The
gamepad symbol does not indicate whether a physical gamepad is plugged in.
About includes the IP address once connected.

The idle cursor advances on debounced release. Only Teach defers a single
tap for 320 ms to distinguish playback from cancellation. The I²C task
checks navigation changes every 10 ms between frames, with a 50 ms target
for other menu updates. The bus stays at 50 kHz. Encoder polling continues
during browsing, with fewer redundant reads between OLED chunks. Teach still
polls between every changed chunk.

USB upload verified all four written images. A USB-only navigation check
showed all five selections and entry into Gimbal. The menu processed about
18 frames per second, compared with four on the home screen. Unchanged
chunks are skipped, so this measures renderer cadence, not panel scan rate.
Both wheel encoders and the OLED reported zero errors. Battery calibration
was retained. This test did not exercise powered motion.

## December 4, 2026 · On-rig diagnostics and progress in v27

The dot, bar and two-dot footer shows the actions available on each page.
Press to advance, hold to select, double-press to go back. In motion,
a single press still stops the move. The route bar follows the playback
clock including slowdowns and encoder waits. It empties during return
and fills during playback. Settling at the endpoint is labeled separately.

Diagnostics has Left wheel, Right wheel, Display and Power. Diagnostic
readouts stay open until dismissed. Spin a wheel gently with the motors
idle. Raw counts wrap at 4096. Change is signed and unwrapped. Hold to
reset the local reference without altering odometry. Error counts are
cumulative since boot. A read interruption invalidates the change until
the next zero. Check the connector or magnet if the reading is unavailable.
Display shows bus speed, the longest measured redraw since boot, errors
and recorder health. Power shows battery and ADC voltage and calibration
status. Live readouts do not write continuous samples to flash.

Gimbal uses individual countdowns for discovery (10 s), link (15 s)
and service/reply verification (10 s). The bar restarts for each stage.
The worker can remain in cleanup after a deadline while a blocking Bluetooth
operation returns. Late connection or verification results are rejected.

The panel is mounted upside down. Starting at the highest address draws
the visible top first. Only changed 16-byte chunks are sent, at 200 kHz,
with explicit addressing. Encoder reads remain at 50 kHz. The first OLED
transfer error invalidates the cached frame and latches 50 kHz until restart.
The right encoder bus returns to 50 kHz before polling and after every draw.

The transport regression measured 322.56 ms of wire time for a full frame
at 50 kHz and 80.64 ms at 200 kHz. On USB the slowest draw during the
first 556 status reports was 119 ms, including rendering and encoder
polling. Zero display or encoder errors. No powered route was run.
