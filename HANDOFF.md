# Open Gimbal: current handoff

## 2026-10-29 recovery UI update

Use `Start Motion Lab.command` to start the loopback launcher on port 8766 and backend on 8765. The launcher stays up when the backend stops; the loaded Motion lab page can Start or Restart it. If both services are down, run the command file from Finder. No login item was installed. Console output is in `runs/backend-console.log` and `runs/launcher-console.log` when launched through the command file.

The backend panel distinguishes service health from BLE connection. Disabled controls show inline, accessible recovery instructions. Restart stops motion, disconnects BLE, and stops native capture before shutdown. The page refreshes its token and calibration metadata on recovery without reloading or automatically restarting motion/tracking. Saved calibrations and timeline drafts persist. Start and Restart were exercised from the in-app browser, including a fully stopped backend; invalid origin and missing-token launcher requests returned 403. No motion was commanded.

Current motion testing remains paused. See `TEST-PLAN.md` and `runs/batch-paused-2026-10-28.json` for latest batch results and resume position. The older handoff below is historical, not the current test status.

Updated 2026-10-26 after live testing. The original planning note is preserved below as historical context and is no longer the project status.

Start with [PROTOCOL.md](PROTOCOL.md), [INVESTIGATION-2026-10-26.md](docs/history/INVESTIGATION-2026-10-26.md), [PROTOCOL-MOTION.md](PROTOCOL-MOTION.md), and [PROTOCOL-READBACK.md](PROTOCOL-READBACK.md). The Python BLE controller and camera-tracking lab run at http://127.0.0.1:8765 using `.venv/bin/python controller_server.py`.

Key findings:

- All Lock mode2 reproduces the three-second pan plateau. Pan Follow mode0 sustains six-second holds in both directions. Mode tests restore the full original57 settings and verify them.
- Changing90ms/60ms cadence, acknowledgment mode,67/6E opcode, or alternating49/50 did not remove the All Lock plateau.
-84 returns gyro/encoder angles, raw torque, work mode, battery voltage/bars, charging and operating flags. Gyro pan drifts; use unwrapped encoder pan for measured relative motion.
- BLE firmware1.003.001; gimbal6.011.36. Native identity1004/series1, Java model22.
-6C position payload traced and nominal±1° probes responsive, but settling is asymmetric. Accurate/absolute positioning and stationary position cancellation are not verified.
- Host-generated smooth velocity envelope tested. Native acceleration/easing fields not found.91 position/time sequences remain partially traced, not validated for absolute playback.
- User requires the in-app browser for live tests. Camera permission works there; calibration has21views and RMS0.176px. SaveFrames off and tracking stopped after experiments. Calibration retained.
- Current physical work mode restored to All Lock. Remote is connected and user says it cannot be turned off separately. Do not assume remote isolation was tested.
-34 unit tests pass. Latest investigation evidence ends in runs/20261026T205748.341642Z-status.jsonl. Later journals may contain server startup/read-only final inspection.

The user authorized controlled testing within±50 raw, with heartbeat and hold limits, and wants broad interoperability mapping. Do not infer authorization to reset calibration, flash firmware, or drive to mechanical limits. Unknown protocol fields remain explicitly labeled in the documents.

## Latest: encoder-feedback positioning

See [POSITIONING.md](POSITIONING.md) for the current implementation, limits, and live evidence. The motion lab now accepts an encoder target, raw speed limit, and linear/smooth easing. Successful positioning leaves Pan Follow active because restoring All Lock shifted the endpoint. This supersedes the earlier “current mode All Lock” note above. Camera tracking remains required for positioning.

45 tests pass. Main positioning journal: runs/20261026T213955.623389Z-status.jsonl. Short moves reached encoder targets within 0.10° in the fixed-camera out-and-back test; optical moves measured about 4.24° for a requested 3° encoder move, with 0.101° optical return-to-start difference. Physical angle scale is unresolved. Alex reported moving the laptop during the earlier trials before the stationary-camera retest at 21:42:59 UTC, so earlier positioning camera evidence is confounded. See the results document before making accuracy claims.

## Historical planning note

# Open Gimbal: handoff

Written 2026-10-26. Status: planning only. Nothing has been decompiled, captured or built.

## Goal

Alex owns a hohem iSteady X3 SE (3-axis smartphone gimbal). The official app, Hohem Joy, is buggy, slow to update and missing features. The project is to reverse engineer the app's Bluetooth protocol and build a replacement app, ideally web-based, that connects to the gimbal and drives pan, tilt, roll and mode changes. A later feature is "puppeting": record a motion and replay it.

## What is known

- The X3 SE talks to the phone over Bluetooth Low Energy. Consumer gimbals in this class do not encrypt or sign that traffic. Expect short framed packets: header byte, command ID, small payload, checksum.
- No public write-up of the Hohem BLE protocol exists as of the search on 2026-10-26. Closest prior art is for other brands: [lib-osmo-ble](https://github.com/yigitkonur/lib-osmo-ble) (DJI Osmo Pocket 3) and [bleebil](https://github.com/Peter-Maguire/bleebil) (Zhiyun Weebil S). Both are useful as examples of the general shape, not as specs.
- Hohem Joy on the X3 SE offers Panorama, Inception and Dolly Zoom templates. Panorama implies the protocol has absolute-angle commands and some form of position report. Unconfirmed until captured.
- Face and object tracking in Hohem Joy run on the phone camera, not in the gimbal. A replacement app has to reimplement tracking itself. Plan on manual control and preset motions first.
- Alex's phone is Android (they asked about pulling an APK). The Hohem Joy Android package name is not yet confirmed. Read it from the Play Store URL or from `adb shell pm list packages | grep -i hohem`.

## Alex's Mac (checked 2026-10-26)

| Item | State |
|---|---|
| Bluetooth | on |
| Homebrew | installed |
| Python | 3.11.5 via miniconda |
| Node | 22.x via nvm |
| Java runtime | not installed |
| jadx, apktool, adb, Frida, Wireshark | not installed |

Project folder `/Users/alex/Developer/Open Gimbal` is empty apart from this file and is not a git repo.

## Constraints and risks

- Web Bluetooth works only in Chromium browsers (Chrome, Edge, Brave) on Mac, Windows, Linux and Android. No Safari, no iOS. Fallback for iOS is a small local bridge process that holds the BLE connection and exposes a WebSocket.
- Web Bluetooth needs HTTPS or localhost and a user gesture to connect.
- Never replay firmware-update commands. Identify that code path early and avoid it. Motor and mode commands are safe to experiment with.
- The X3 SE has limited travel on each axis. Recorded moves that hit a limit by hand will clip on replay.
- Reverse engineering for interoperability with hardware you own is fine. Do not redistribute Hohem code or assets.

## Plan, in order

1. Install tools: `brew install jadx android-platform-tools wireshark` (jadx pulls in a JDK) and `pip install bleak`.
2. Scan the gimbal from the Mac with bleak. Record advertised name, GATT services and characteristics, and whether it uses the Nordic UART service (`6e400001-b5a3-f393-e0a9-e50e24dcca9e`). Needs nothing from the phone.
3. On the phone: enable Developer options, USB debugging and "Enable Bluetooth HCI snoop log". Run Hohem Joy through a scripted session (pan left 2 s, tilt up, recenter, each follow mode, each button, Panorama, Inception) while noting the clock. Pull the log with `adb bugreport` and open it in Wireshark.
4. Pull the APK from the phone: `adb shell pm path <package>` then `adb pull` every path listed (Play Store installs are usually split APKs). APKMirror is the fallback source.
5. Decompile with jadx. Search for the UUIDs from step 2, `writeCharacteristic`, checksum routines and command tables. If the protocol lives in a native `.so`, add Ghidra.
6. Replay captured packets from the Mac with bleak and confirm the gimbal moves. Write protocol notes into this folder as they are learned.
7. Build the web app on Web Bluetooth. Start with connect and a joystick.

## Puppeting (record and replay motion)

Three ways to get the motion data, best first.

1. Gimbal telemetry. If the capture shows an angle stream (likely, given Panorama exists), put the gimbal in lock mode, move it by hand, record angles with timestamps, replay as angle commands.
2. Phone IMU. The phone is rigidly mounted to the stabilized cradle, so its orientation is the camera's. DeviceOrientation and Generic Sensor APIs give this at 60 Hz in the browser. Needs no cooperation from Hohem and doubles as a feedback loop for replay. Gyro yaw drifts over about a minute, magnetometer is noisy near the motors. Good for relative moves, weak for absolute heading.
3. Visual odometry from recorded video. Weakest. Confused by subject motion, rolling shutter and lens distortion, and only yields relative angles. Build only for clips shot without telemetry.

Design note: joystick control in these apps usually sends velocity commands, so open-loop replay drifts. Replay should be closed-loop against whichever angle source is available. The first BLE capture decides which path puppeting takes.

## Open questions

- Alex mentioned a "Reverse Engineer Anything toolkit". Nothing by that name is in the project folder or enabled in Claude Code. A community "Reverse Engineering" plugin by EncidXVII exists in the Anthropic Directory, not enabled. Ask Alex which they meant. The plan above does not depend on it.
- Does the gimbal stream angles continuously, or only on request?
- Where does the protocol live: Java/Kotlin, or a native library?

## Working preferences

Alex wants plain writing: no em dashes, no puffery, sentence-case headings, real opinions. A project memory file exists at `~/.claude/projects/-Users-alex-Developer-Open-Gimbal/memory/open-gimbal-project-goal.md`.

## Latest continuation: graph editor and SDK field coverage

See the afternoon follow-up in CAPABILITIES-2026-10-26.md. User's priority is full axis/range/SDK characterization before torque/compliance experiments. An async question is pending about clearance around the cardboard backing for full-range sweeps; do not assume no answer means clear. Small tilt probes and read-only queries continued. No torque characterization or motor-strength changes were sent.

Graph has in-timeline handles, adjustable 1–60 s end time, explicit disabled reasons, Fit span and Start path here. Joystick/timeline no longer require camera; encoder/heartbeat guards stay. Separate measured probes/single-target experiments still require camera. User's original edited keyframe times/angles are backed up in output/user-timeline-before-tests.json. Current browser draft was temporarily changed to a small out-and-back for validation; restore original values before final handoff or clearly identify the test draft.

New diagnostic queries and decoders in gimbal_telemetry.py, 313-symbol research/sdk-inventory.csv and byte-level research/sdk-field-catalog.csv. 16/24 current read requests replied. New traces in research/. Physical controllable range specs are known but have not been mapped to this unit's encoder zero. The last live server at this update was runs/20261026T223653.236619Z-status.jsonl; check process before reusing. Further source edits after start require a restart.

Final server for this continuation: session26308, journal runs/20261026T224529.815656Z-status.jsonl.12-second timeline with edited graph handle completed, final encoder error−0.075°;59 Python tests passed. Original three user keys restored (0,−159.7),(2.1,−170.8),(3.8,−155.1), timeline length7. They intentionally remain blocked by the10° experimental span limit, now explained beside Play with Fit span recovery. Do not claim full axis extents or all SDK fields have been experimentally established. Full-range clearance confirmation remains pending. No further motion is active.


## Full-sweep clearance confirmed

Alex confirmed the entire holder/arm sweep is clear. Bounded range surveys now run through the in-app browser with live camera frames, encoder and overload checks, 350 ms heartbeat, 60° per-run travel cap, 30 s maximum, and plateau detection. Torque/compliance experiments remain deferred. See the newest range-survey report for measured results.

Full-sweep results now recorded in CAPABILITIES-2026-10-26.md section "Full-range survey after clearance confirmation". Observed pan span299.0°, roll span325.2° in PF. Tilt upper plateau gyro+25.7°, lower endpoint unresolved after two BLE write stalls with4/5 stop acknowledgments. Separate stops succeeded5/5; positive tilt returns and all roll sweeps succeeded. Returned holder upright, stationary, tracking. Both non-pan encoder channels can wrap0/360; range validator fixed without changing raw decoder. New range survey controls inside existing measured-axis disclosure. 65 tests pass. Final live server session11573, journal runs/20261027T002035.706038Z-status.jsonl, includes final error preservation. In-app tab2 connected Ready, camera/tracking active, original user timeline unchanged. No torque changes. Next investigate transport stalls before pursuing lower tilt endpoint or claiming all ranges complete. Do not repeat pan/roll full sweeps without a specific new question.

## Tilt mapping completed, stall follow-up

Latest user requested stall investigation and tilt completion, then asked what is known about speed limits. Results appended to CAPABILITIES-2026-10-26.md. Tilt endpoints gyro−50.3/+26.0°, span76.3°; camera endpoint rotation76.964° from13-frame averages. Same cadence passed old failure positions;2081 acknowledged writes through endpoint completion, no stalls. No root-cause fix claimed. Original stall periods had regular camera processing, arguing against event-loop freeze; EA pairs also occur without failures. New research/check_ble_stalls.py replays logs and exits nonzero on unacknowledged writes. Controller.write now logs elapsed_seconds/write_failed with phase/connection/error,500ms timeout unchanged, user-visible recovery message.65 tests pass. Need HCI capture on recurrence for radio/peripheral vs CoreBluetooth cause. Do not keep sweeping endpoints unnecessarily. Speed±50 is our guard; raw50 pan/roll≈2.86°/s; SDK official roll±280 exists but maximum/angular acceleration unestablished.

Returned near starting pose, final encoder before restart pan−176.0,SDKtilt89.2,SDKroll5.0. Final server session18905, journal runs/20261027T003514.534471Z-status.jsonl with diagnostics enhancement. IABtab2 Ready/connected, camera tracking active, user's original timeline unchanged. Torque remains deferred.


## Faster speed ramp completed

Read the latest CAPABILITIES section and runs/speed-map.csv before further motion. Critical: raw±560 reversed tilt direction, consistent with signed10-bit wrap; partial pan+560 also reversed. gimbal_motion.velocity now rejects abs>510 globally (wire still signed16); speed_probe.py adds opposite-direction abort. Exact511 boundary untested.70 tests pass. New speed-pair button is inside existing measured-axis disclosure. Pan completed through480; tilt/roll through510. Pan400 telemetry24–28°/s versus camera23°/s; pan480 net stop travel4–5° so escalation stopped. Tilt510≈12.5°/s/1° stop travel; roll510≈28°/s/5.5–5.9° stop travel. High-speed pulses too short for steady-state/max claims or independent camera fits at480/510. Tilt/roll agree well with camera at lower levels. Two missing pan84 replies stopped safely; BT cause unresolved. Do not send torque/compliance writes.

Live server session79809, journal runs/20261027T010014.148349Z-status.jsonl. Final roll510 pair completed and stopped, IABtab2 Ready with tracking active. Earlier journal004909 contains lower pan/tilt and560 finding. Original timeline preserved. Chart output/speed-characterization.png/pdf, CSV runs/speed-map.csv. Ordinary joystick remains±50. Next work could model braking and pan direction/world-angle discrepancies, not repeat the whole ramp or seek speeds above510.


## Predictive braking implemented and tested

Current server session44096, journal runs/20261027T011949.661648Z-status.jsonl. PanServo now uses braking.py, conservative velocity-based stopping reserve scoped to current5–50 raw positioning limit. PanTimeline.braking_target finds next reversal/dwell/final target. Limits unchanged.76 tests pass plus JS UI regression. Fixed start-after-speed-probe toFixed error in positioning.js. Four live tests through IAB/camera passed: ±3° single-target final errors+0.025/+0.125°, smooth/linear out-back timelines+0.100/+0.125°. Middle-key errors−0.2/−0.1°. Camera endpoint averaging and plots in runs/braking-analysis.json/output/braking-validation.png; raw journal retained. Camera scale discrepancy unresolved, no claim of absolute world-angle precision or old/new A/B improvement. Original user timeline restored to0/2.1/3.8s,−159.7/−170.8/−155.1°,smooth curves,length7. Still exceeds10° span so Play appropriately blocked. IAB ready, camera tracking active, stationary.

Beep: p151 maps to getBuffer_tone/cmd_set_gimbal_tone_mode, opcode9A payload09 01 enabled +9zero bytes. Boolean enable/mute, no standalone beep trigger found. Current read-only tone query replied raw1=enabled. Setter not sent. Android app also plays local start/end/shutter WAVs via fn/I.java MediaPlayer; cannot yet attribute Alex's Mac panorama beep to physical gimbal. See CAPABILITIES latest section for exact sources and caveats. Torque remains deferred.


## Pan discrepancy investigation: physical view-change pending

Latest request asks for different starting angles/both directions and asks why we keep ending stages despite broader mapping authorization. Acknowledge scope was treated too narrowly; continue useful follow-ups without asking to restart each stage. Physical settling pauses are necessary for measurements. User has not authorized torque experiments; scope still prioritizes resolving pan discrepancy.

Eight nominal3° ladder moves from−169 to−157 and back completed through IAB/camera. Camera/encoder ratios vary0.68–0.92, gyro/drift-fit ratios0.74–0.96 repeat closely across directions. Old3.1°encoder/4.2°camera run also gives gyro ratio1.309 after drift correction. This challenges earlier camera-only explanation. Working hypothesis: firmware pan encoder coordinate is nonlinear relative to holder rotation, plus optical corner bias; exact hardware/firmware cause not identified, no conversion applied. Full details latest CAPABILITIES section, plot output/pan-view-comparison.png, analysis scripts and JSONs under research/runs. Read-only gyro fit explicitly includes drift; never replace absolute pan with raw gyroPan.

Extension toward−172 aborted when clamp occluded marker; five-stop cleanup. Bounded left pulse recovered view; camera-guarded return ended−163.175°, Ready/tracking. Frame saving off. Current server44096/journal011949 unchanged, original timeline untouched. Async question asks Alex to slide entire laptop10–15cm sideways without changing lid angle or moving gimbal/base, reply when stationary. WAIT for reply before new motion; changing view is needed to separate camera view dependence. If replied ready, inspect camera/validity then repeat targets−160 and−163 through UI at50linear, compare new ratios to current0.74–0.78. This is actual hardware assistance, not approval. Broader mapping limited by clamp covering fiducial at some views. Do not claim root cause fixed or exhaustively mapped.


## View-change reply received, but optical view unchanged

Alex replied twice that the laptop moved/preview shifted. Numerical comparison from02:33:35 to02:45:05 showed corner shiftRMS0.096px, rotation0.082°, translation0.003mm, so do NOT label the subsequent pair a new-view experiment. Camera was restarted and page refreshed; still same marker geometry. Added selected camera name/resolution to existing cameraStatus in web/app.js, syntax checked. UI identifies FaceTime HD Camera (D288:CE50),1280x720. Stream is live: person movement visible, frame times advance. No claim about why the physical move is absent from camera geometry.

Still completed another pair at50linear through IAB/camera: −163.1→−160.175, encoder+2.925°,camera2.100°,gyro ratio0.712; reverse−160.2→−162.9,encoder−2.700°,camera1.777°,gyro ratio0.732. Final errors−0.175/+0.100°. Saved runs/pan-view-repeat.json and output/pan-repeat-camera-source.png. Ready/stationary/tracking, frame saving off, same server44096/journal011949. Updated pan comparison JSONs include repeats.

NEW pending async question asks Alex to briefly cover/uncover the laptop FaceTime webcam and confirm whether THIS in-app preview goes dark. Needed to identify actual camera path before another claimed view-change test. Await answer; do not keep asking identical laptop-move questions or claim new-view invariance from unchanged images. If correct camera confirmed, a demonstrably different stationary optical viewpoint is still needed; the same−163/−160 pair is authorized once valid. Original motion limits and torque deferral remain.


## Camera viewpoint test completed; previous camera question resolved

Alex confirmed cover/uncover, then left marker off-center. Verified at03:02:56Z:239px shift,87.9mm estimated translation,10.35° orientation change. File runs/pan-second-view-setup.json. Do NOT keep asking camera identity/view-change questions: resolved. Thirteen successful second-view moves around−163/−160 then−178 and back, one aborted return excluded. Strong result: pan encoder is not a uniform physical-degree coordinate. Near−161.5 camera/encoder≈0.73–0.76; near−173.5≈1.32–1.34 in both directions. Gyro with fitted drift corroborates; −3.125encoder produced4.197°camera, gyro ratio1.338. Single physical rotation axis fit≈0.09°perpendicular RMS. Root sensor/firmware/mechanical mechanism unknown; no scale correction applied. Source decoder already matches SDK. This supersedes camera-only leading explanation.

One03:04:01Z0x84 WRITE acknowledgment timeout during settling afterzero, followed by1/5 stop-write timeout. Independent Stop5/5ack, stationarycamera, Connect gimbal clean recovery. Later series completed. BT remains unresolved; no guard weakened. Current server44096/journal011949 unchanged. New report/plot: runs/pan-verified-view-change.json/csv, output/pan-verified-view-change.png, research/analyze_pan_view_change.py. Camera status now names FaceTimeHD(D288:CE50),1280x720. Do not imply actual physical accuracy from encoder-only position/speed/range numbers. Experimental pose table not applied as calibration. Original timeline unchanged; torque/calibration/offset writes not authorized by this investigation and not sent.

## Foldable cube-tag generator, October 28

User requested print-flat, two-color ArUco cube with a same-first-layer black-to-white swap, plus a coupon before a full print. New /cube-tags page linked from main UI, served by controller_server.py; geometry in cube_tags.py. Defaults: 50 mm nominal outside cube, 1 mm walls, .2 mm layers/white hinge, .4 mm hinge gap, beveled inside edges; plain seams for pen welding. Cube net 149 x 198.8 mm. Coupon two 25 mm nominal panels, 49.2 x 24.4 mm footprint. Six DICT_4X4_50 IDs default1..6, coupon1..2. UI adjusts size, wall and firstID; flat mirrored top preview, draggable folded view, bed bounds, input-specific errors and disabled invalid download. No motor commands or tracking changes.

Export is ZIP with generic multipart assembly.3mf, black.stl/white.stl sharing bed coordinates, layout.json and PRINT-FIRST.txt. Black confined to0..0.2; white fills the same first layer and covers black above. Black cell corners .02mm relief avoid nonmanifold diagonal contacts; quantize polygons to.00001mm before booleans. White labels have joined strokes. Raised split hash label inside cube bottom, IDs/version on others. Layout has ideal outside-view TL/TR/BR/BL corner coordinates and normals; ID hash includes geometry_revision2. 7 tests pass in test_cube_tags.py: mesh watertightness/winding, connected hinges, nonoverlap, underside actual-mesh detection, layout frames, boundary settings and 3MF assembly. Runtime validates exported STLs. Dependencies manifold3d3.5.4 and trimesh5.2.0 installed/pinned.

Final artifacts output/cube-tags/coupon-kit.zip and cube-kit.zip with extracted coupon/ and cube/ folders. Coupon C29D02EC7; cube CE02913A9. Browser download verified /Users/alex/Downloads/coupon-C29D02EC7.zip. Current server session11766, journal20261028T174519.524691Z-status.jsonl, gimbal disconnected. IAB generator tab1.

Physical print workflow NOT yet validated. Generic 3MF is not a Bambu profile/G-code and cannot guarantee a manual P1S mid-layer pause. Must slice black first then white within layer1, exactly one material change; ordinary pause at layer2 wrong. Do not concatenate two default print jobs with independent homing/leveling/purge/centering. User needs supported manual material-boundary change or reviewed profile-specific G-code. Bambu Studio launched very slowly; native file-picker input did not complete import, so do not claim slicer import or sliced paths verified. No print sent. Current vision still only tracks planarID0; cube layout import/fused tracking remains separate after coupon success. PLA hinge strength, opacity, material registration and assembled geometry await physical validation. Future edge snaps deferred per user.

## P1S coupon slice and manual pause preparation

User requested validating in Bambu Studio and making ready to print; confirmed ordinary PLA + textured PEI. Native UI imported generic assembly successfully, dimensions49.2x24.4x1.2 and two parts. Set.2layers, added secondfilament and SaveAs coupon/coupon-preparation.3mf. GoTo file picker works by type path THEN doubleclick resolved suggestion; Return was unreliable.

prepare_coupon_project.py builds separate native coupon-source.3mf with parts1black/2white, P1S.4, 220/60C, .2layers, .42firstline, elephantfoot0, Arachne, no prime/brim/support, slowerfirstlayer20/25. Installed BambuStudio CLI02.08.02.61 sliced successfully/no warnings into output/cube-tags/p1s/coupon-sliced-source.3mf and plate_1.gcode, sixlayers and one0->1change inlayer1. Different_settings_to_system must mark edits when reloading presets. 100% rectilinear triggered validation so sparse15% with5top/5bottomshells ensures thinpartsolid.

prepare_coupon_print.py replaces exactly sole P1S AMS block with attended M400U1pause, keeping original modelpaths. Parklift3.2mm/X70Y245. Manualexternalspool load/purgewhite whilepaused; afterresume G90/M83/M109S220, purge20mm atX70Y265, stockP1Swipe path, retract2, restoreZ3.2 and originalreturnto.2/unretract2. No T1executed; ;VT1H-1tracksvirtualcolor. Stockstart/endleftintact. Writes coupon-P1S-MANUAL.gcode and .gcode.3mf withupdatedMD5. Do NOT re-slice preparedfile; sourceprojectusesautomaticchange. START-HERE.txt explains useAMSoff, blackloaded, manualswap/whitepurge/resume, no plate/homing changes, physicaltestunverified. audit_coupon_paths.py rasterizesactualfirstlayer and detectsIDs1/2. print-audit.json recordshash/counts. No printsent.

GUI openedfinalgcode3mf but stoppedatCustomizedPresetnotice for CouponordinaryPLAblack/white; CUA clickreturnednoWindowsAvailable and keytimedout. Askeduser viaasync toclickOKonly, notPrint. Need continuePreviewverification whenuserdismisses. Physicalpause/resume andprintremainuntested. Do notclaimhardwareproven. Nativeappbindingbambu; IABgeneratorunchanged.

### Coupon print preparation completed
User confirmed ordinary PLA + textured PEI. Final files in output/cube-tags/p1s:
- coupon-P1S-MANUAL.gcode.3mf opens directly in Bambu Studio Preview, six layers,
  Print plate enabled. No print started or file sent to printer.
- coupon-P1S-MANUAL.gcode is the raw equivalent.
- START-HERE.txt contains external-spool manual change instructions.
- studio-verified-preview.png records final UI; first-layer-underside.png is
  rasterized actual extrusion paths and decodes ArUco IDs 1 and 2.
- prepare_coupon_print.py removes original AMS change and inserts one M400 U1
  within layer 1, parks, reheats, purges and wipes before returning to Z0.2.
- Packaging follows Bambu SkipModel: empty model resources/build, no model
  objects/instances/assembly, uppercase G-code MD5, pause_count=1.
Bambu color preview reports one filament/zero automatic changes because T1
was removed; it does not interpret the virtual-color comment for manual swap.
Physical pause/unload/load/resume and hinge durability remain untested.
Preset dialog resolved by refreshing app handle then Return. Final Studio is
left in Preview. Do not re-slice source project and expect manual pause retained.

### 2026-10-28 cleaned coupon corner geometry
Geometry revision 3 applies .02 mm relief only at diagonal-only black contacts;
shared-edge and four-cell junctions remain solid. Added regression volume test;
all 8 cube tests pass. Regenerated cube/coupon kits (coupon C325613B8,
cube CD79A3462). prepare_coupon_project.py now injects fresh generator meshes
into the native template, preserving component transforms and printer settings.
Re-sliced and re-applied unchanged manual pause. Actual first-layer paths decode
IDs 1,2; black extrusion segments decreased 1373 to 507. One M400 U1 in layer1,
no T1, six layers. New final G-code SHA256:
6789056325ed0c139483906671a98379ad69db070b2f34d925e26d7f5bccc5c4.
Final same-name MANUAL.gcode.3mf reloaded in Studio Preview with Print enabled;
clean first layer visible, screenshot studio-cleaned-preview.png. No print sent.

### Gabarito labels
Geometry revision 4 replaces raster Hershey labels with real Gabarito Bold
outlines from bundled OFL font in assets/fonts. TextPath curves flattened at
100x then simplified at .005 mm, nonzero winding preserves glyph counters and
merges overlapping variable-font contours. Raised .2 mm; font size4.5 mm em.
Eight mesh tests pass; coupon/cube archives regenerated; manual print file
re-sliced and audited, same single first-layer pause, IDs1/2 decode.
Coupon CC3631238, cube C46677023. Gcode SHA256
df776cad93daed34b6f3caf2431836676948d1f386f4de330825c2ca7b274571.
User has unsaved changes to coupon-source open in Studio; preserve them.

### Physical coupon result, 2026-10-28
User reports successful intended manual filament swap and good coupon print.
Measured both black squares approximately17.6–17.7 mm vs nominal17.568 mm.
Hinge bends a few degrees beyond90; this is user-observed overtravel, not an
angle measured from photos. No geometry change made based on this report.
OpenCV DICT_4X4_50 at 2000px long edge decodes both IDs1/2 in photos
192722718,192724866,192615103; onlyID2 in192620994; side-on192701765 none.
Full evidence in output/cube-tags/p1s/physical-coupon-test.json.
For rigid cube pose tracking, fixture faces square during pen-welding; hinge
alone should not be treated as an accurate90-degree stop.

### Full 50 mm cube prepared for printing
output/cube-tags/p1s-cube/cube-P1S-MANUAL.gcode.3mf opened in Studio Preview,
Print plate enabled, six layers, Gabarito labels visible. No print started.
Cube C46677023, IDs1..6, marker35.568mm, footprint149x198.8mm.
Same verified coupon swap block: single M400U1 after all black in layer1,
no T1, returnZ0.2, P1S0.4/texturedPEI/220C/60C. Checksum verified.
Actual first-layer extrusion raster decodes all six IDs. 8 geometry tests pass.
Studio estimates1h36m excluding manual pause, model18.70g.
Scripts prepare_coupon_project.py, prepare_coupon_print.py and
 audit_coupon_paths.py now accept --kind cube; default remains coupon.
Gcode SHA256 0f12a9680a6f2fda23838efbe3edc468eb6653e7edd35b823d2cb445a0e14d5c.
START-HERE.txt and layout.json included alongside file. Screenshot studio-ready.png.

### Six-face cube tracking implemented, 2026-10-28
cube_tracking.py validates full layout v1 (six distinct square face frames,
DICT_4X4_50, mm, canonical corner order), seeds IPPE in each face's local XY
plane, transforms solutions into cube coordinates, refines jointly against all
usable visible corners. Positive depth/outward-facing checks; reject ambiguous
single-face solutions and any face fit >2px. Exclude min edge<35px or projected
altitude<25px, reject duplicate target IDs; unrelated IDs ignored.
vision.py supports persistent target selection in runs/vision/tracking-target.json.
Target changes reset reference, measurements UI, and controller stale observation.
Visible IDs, per-face corners/errors, face_changed, cube_id and rotation/translation
are logged/exported. Relative rotation remains camera-frame Rodrigues vector,
NOT Euler gimbal axes or unwrapped cumulative turns. Rotation matrix is primary
for comparisons across large rotations. Reference survives lost frames/reacquisition.
Web Camera observation has printed cube shortcut + JSON upload + flat ID0 mode;
selection disabled while tracking, errors preserve previous target with recovery.
Selected actual printed cube C46677023 from p1s-cube/layout.json, IDs1..6,
35.568mm markers. Calibration kept. Physical cube handoff accuracy NOT yet tested.
Tests:20 cube/vision/geometry tests passed;27 cube/vision/backend tests passed
(the backend motion messages are mocked tests, no real gimbal motion).
Synthetic full revolution, each six-face orientation, rendered-image detection,
loss/reacquisition, invalid layouts, duplicate IDs and disagreement all covered.
IAB controller tab2 successfully reused FaceTime 1280x720 calibration and ran
tracking with no cube in view, correctly invalid/no inferred pose. No gimbal
connection or motor commands sent; Bambu print untouched.

### Second cube and navigation, 2026-10-28
Prepared output/cube-tags/p1s-cube-ids-7/cube-IDs7-12-P1S-MANUAL.gcode.3mf.
Cube CAD51B625, IDs7–12, same 50mm/Gabarito/1mm wall settings. First cube
C46677023 IDs1–6 remains selected for tracking. New layout.json alongside print.
Scripts now accept --start-id; nondefault IDs get separate output folders.
Explicit first_layer_print_sequence 1,2 prevents white-first slicer ordering.
Actual sliced raster decodes all six new IDs; audit verifies one black-to-white
M400 U1 pause on layer1, no remaining T1, and retained original movement paths.
Resume assertion accepts intervening non-extruding XY travel before unretract.
Bambu file picker experienced input conflicts; second file not confirmed open.
User can open the clearly named prepared file directly. No print started.
Motion lab header now says Cube maker; Tracking target also has Open cube maker.
Cube maker help explains IDs1,7,13 and actual layout upload workflow.
Found/fixed cube tracking JSON serialization of NumPy bool: normalize ambiguous
with bool(). Tests serialize pose results; 13 cube geometry/tracking tests pass.
Restarted local server to load fix; current session19489, disconnected at startup.
Navigation screenshot: output/cube-tags/cube-maker-navigation.png.

### Live camera recognition overlays, 2026-10-28
Added recognition canvas over video, optional checkbox, ID/corner outlines,
accepted green / rejected amber / unrelated gray, decoded top-left dot.
vision.py now returns detections for every decoded ID, including rejected poses.
tracking_overlay.py projects face-local X right, Y down, N outward normal using
calibrated distortion and accepted cube pose; flat ID0 supported with outward -Z.
No arrows for rejected/ambiguous poses. Clears on stop, errors, camera-off and
response age >500ms. Overlay shares intrinsic video dimensions/responsive sizing.
20 unittest cases passed (including inherited/imported fixture cases); JS syntax
checked. Projection tests verify normals and projected endpoints against layouts.
Server restarted disconnected, session45943. Browser CUA attachment failed with
browser.user unavailable, so live UI visual validation remains for user refresh.
No motor commands sent. Refresh Motion lab, enable camera and Start tracking.

### Tracking cadence performance fix, 2026-10-28
User noticed sluggish overlays vs 30fps camera. Deterministic actual trackLoop
harness tests/tracking-cadence.cjs reproduced 130ms capture cadence with 10ms
response, caused by hardcoded 120ms post-response sleep. Real IAB baseline40
samples averaged156.6ms intervals (6.4fps), median server19ms.
Replaced sleep with max(0,1000/30-loopElapsed), preserving single in-flight
request/backpressure and generation cancellation. Added visible tracking FPS,
capture-to-result, capture encoding, and server-processing timing readout.
Regression test passes for10ms fast response and60ms slow response.
Reopened IAB tab4; tracking active with cube C46677023 and camera1280x720.
Measured200 updated samples at29.9fps; median server11.1ms,168valid poses.
UI showed30fps,19–21ms capture-to-result,5–6ms capture,11–12msserver.
Pose acceptance thresholds unchanged. No motor connection/commands.
Screenshot output/cube-tags/tracking-performance.png; tab kept as deliverable.

### Motion lab interface cleanup, 2026-10-28
Moved existing rotation plot directly under video with matching max640 width and
compact camera-axis legend. Camera card now precedes timeline. Kept tracking
buttons/status/visible faces/overlay toggle visible. Folded legend+performance,
calibration, recording, target editing, protocol tools, timeline, diagnostics/logs,
and safeguards. Shortened intro/joystick copy. Preserved all control IDs and saved
keyframes; HTML nesting and ID uniqueness verified. IAB tab5 opened updated UI,
camera and tracking running; timeline expansion showed existing three keyframes.
Old tab4 wrapper errored browser.user unavailable; did not close user's old tab.
Screenshot output/cube-tags/motion-lab-clean.png. No motor commands.

### Cube digital twin overlay, 2026-10-28
Added independent enabled-by-default 3D cube twin checkbox over camera canvas.
Backend tracking_overlay.py projects full six face polygons from layout size,
accepted pose, calibration intrinsics and distortion. Depth sorted translucent
front faces, solid front/dashed rear edges, face IDs, projected cube XYZ axes,
and camera-frame center translation mm readout. Same video intrinsic resolution
and display aspect ratio. No twin on rejected/stale/flat poses; separate marker
recognition toggle still works. 9 projection tests passed including translated
cube full-face geometry. JS syntax check passed. Restarted disconnected server,
session89082. Live200-frame sample had181 accepted poses, all with cube overlay;
all rejected frames omitted it. Screenshot shows twin aligned with two real
faces: output/cube-tags/cube-twin.png. IAB tab6 kept live tracking. Existing tab
handles fail browser.user unavailable, so created new view; no motor commands.

### Display hold/fade and robust face recovery, 2026-10-28
web/overlay-hold.js holds last accepted display pose up to200ms from capture,
fades tozero at500ms, labels HELD/display only in amber. Timer animates even
without new responses. Reset on tracking stop/error/target change/toggle/camera
loss. Separate presentation copy stays valid:false; original measurements and
backend observations untouched. Actual renderer regression tests verify timing,
expiry and no input mutation. Script served explicitly by controller_server.py.
CubeTarget.solve fallback tries leave-one-face-out subsets after rejection;
requires >=2 agreeing faces, original2px checks, rejects contradictory recovered
subsets (>2deg or3mm difference). Does not arbitrarily choose between two
conflicting single faces. excluded_ids logged, visible_ids are accepted subset.
Subpixel corner refinement was already enabled. 23 Python tests passed, JS hold
and canvas rendering tests passed; cadence test remains30Hz. Replay150 prior
rejected3-face frames recovered126, retained24 rejections (accuracy not separately
measured). IABtab7 started camera/tracking,29.6fps verified. Cube absent during
live check; asked user to show cube, no reply by turn end. Live recovery/physical
flicker visual check pending. Server session88076, disconnected, no motor writes.

Live follow-up after user rotated cube: movement window00:15:22–00:17:31UTC,
3847frames at29.8fps,2142accepted including175 recovered by excluding one face.
All six face IDs were excluded on some frames (23/36/38/20/27/31 counts).
67 completed loss gaps <=200ms,7 additional <=500ms. Longer gaps included a
49.85s absence; overall acceptance rate is not a clean in-view tracking metric.
Live data confirms recovery path and gaps covered by display hold/fade timing;
no frame-by-frame screenshot verification of amber fade was captured.

### Camera60fps capability check, 2026-10-28
User prefers prioritizing camera/uncertainty over geometry calibration.
web/app.js now requests ideal60fps and displays negotiated settings plus
getCapabilities frameRate range. Live FaceTimeHD(D288:CE50) in IAB negotiated
1280x720@30fps, advertised0–30fps. Cannot get60fps through this current camera
browser path; tracking remains30Hz. IABtab8 kept running. Screenshot
output/cube-tags/camera-fps-limit.png also visually captures amber HELD149ms
pose, confirming live hold rendering. Browser existing-tab reload continues
browser.user unavailable; new view created. No motor commands.

### Frame synchronization, exposure, display-only prediction, 2026-10-28
FrameClock uses requestVideoFrameCallback with one pending callback/in-flight
request; skips repeated mediaTime; currentTime fallback when unsupported. Logs
video_frame metadata, exposes callback/fallback in performance. Tests verify
scheduling/cancellation/duplicates and actual trackLoop next-frame scheduling.
Camera getCapabilities exposed no exposure/ISO/focus/whitebalance controls in IAB;
reported visibly in Overlay legend & performance. No exposure changes applied.
MotionEstimate adds separate motion_estimate/display_only metadata to results;
never modifies valid/rotation/translation. Strong requires accepted>=2faces,
fit<1.2px,noexcludedface. Three samples15–100ms apart; angular/linear velocity
and consistency gates; constant velocity forecasts33/66/100ms projected for
renderer. OverlayHold can use forecast during brief invalid-frame gaps<=100ms,
labels PREDICTED display only; beyond that hold/fade. Optional UI toggle.
Quality levels strong/limited/rejected are heuristics, not calibrated uncertainty.
31 Python tests and frameclock/hold/render/cadence JS tests pass. Live IABtab9
sample300 frames:300unique mediaTime,29.7fps,264accepted,87forecasteligible.
No quantitative forecast accuracy assessment performed. Screenshot
output/cube-tags/frame-sync-diagnostics.png. Controller disconnected,session10526.
Previous tab wrappers still fail browser.user unavailable; new tab kept running.

### New USB webcam identified, 2026-10-28
macOS sees Full HD webcam, UVC VID3034 PID20871 (0x0bda:0x5187),
uniqueID0x11000000bda5187. Read AVFoundation device formats via Swift.
Advertises1280x720@60 and1920x1080@60;2560x1440/2592x1944 max30.
These are advertised device modes, not a measured browser capture rate.
No camera switch/calibration changes made. New webcam requires own calibration.

### Camera selector and USB browser trial, 2026-10-28
Added cameraSelect + Refresh cameras near Camera observation, enumerateDevices,
devicechange refresh, persisted selection, explicit deviceId, exact1280x720 and
ideal60fps. Live switch stops old stream, cancels tracking/frame clock/overlay;
recovery messages for unplug/open failure. Disabled during experiments/open.
Added independent video callback meter and presentedFrames counter, calibration
mismatch guidance; existing calibration untouched. IABtab10 verified list of
FaceTime/OBS/FullHDwebcam, selected USB; selection survives reload.
USB negotiated1280x720@60fps, capmax60, but observed29.8–30 callback AND presented
frames/sec. Actual60fps delivery not established. Tracking correctly disabled for
uncalibrated USB. Preview left active. Screenshot output/cube-tags/usb-camera-selector.png.
No server restart or motor commands. JS syntax/unique DOM ID checks passed.

### Native USB 60fps diagnosis, 2026-10-28
Created diagnostics/camera_fps.swift native AVFoundation timing probe. No images
saved. Must use exact advertised CMTime 1000000/60000240, not1/60 (camera rejects
rounded rate); startRunning resets interval so reapply activeFormat/rate AFTER
start. Counts actual sample timestamps/wall time, discarded initial30 frames,
8s runs, no dropped frames. Per-run outputs in diagnostics/native-*.txt.
Browser reported30 previously. Native with previewsactive29.93; user closed all
previews, nativealone720p60 still29.93. Native30control29.93. Portrait/StudioLight/
backgroundreplacement false. API original exposureMode0 locked; enablescontinuous
mode2 for exposure tests and restores original mode afterward.
Original lighting continuous60 delivered19.97fps. User brightened scene:continuous
720p60 delivered29.93. Bright640x48060 unchanged exposure29.93. Final720p60 locked
29.93. All zero reported drops; min/max configured16.6666ms throughout finaltests.
Browser not sole limit; upstream camera/macOS capture path remains~30. Exposure
and lighting demonstrably affect20vs30. Cannot distinguish firmware/driver or
remaining shutter policy without lower-level UVC shutter control/other-hosttest.
macOS AVFoundation exposureDuration/ISO/custom shutter APIs unavailable (compile
errors); native mode control available. Probe restores exposure MODE, not unknown
original shutter duration. Native session stopped, no browser preview restarted.

### Direct UVC exposure tests, 2026-10-28
Downloaded/inspected/compiled jtfrey/uvc-util source under diagnostics/uvc-util;
binary /tmp/gimbal-uvc-util. Targets VID0bda PID5187 only. Direct IOkit USB
controls working. Original values saved diagnostics/usb-exposure-original.json:
auto-exposure-mode1 (manual),priority0,exposure-time-abs166 (100us units=16.6ms).
Range1–10000. Modified native probe to set UVC AFTER capture starts, then read
back immediately and again after8s while stream running. Test exposures83,40,10
(8.3ms,4ms,1ms). Each readback matched request, native PTSfps29.9289,29.9288,
29.9291 respectively,0drops,AVFoundation interval16.6666ms throughout.
No60fps unlocked. No physical shutter image validation done; controls accepted
and retained, but sensor/driver correctness not independently known.
Python diagnostics/test_usb_exposure.py finally restored mode1 priority0 exp166
and asserted readbacks match original. Logs native-60-usb-exposure-{83,40,10}.txt.
Session ended, no image recordings/motor commands. Remaining frame-rate source
camera firmware/stream mode vs macOS driver path unresolved; exposure writes alone
not sufficient. No app UI changes this turn.

### StreamCam exposure UI and calibration start, 2026-10-28
New webcam Logitech StreamCam VID046d PID0893 location01200000; previous generic
webcam disconnected. Added usb_exposure.py locked allowlisted read/apply/restore
API /api/camera/exposure/{action}, validates selected camera label VIDPID against
unique connected USB entry, range/step checks, readback and failure rollback.
Binary tools/uvc-util copied from inspected source build (source diagnostics/uvc-util).
Snapshots original settings under runs/usb-exposure; Restore baseline is firstread
for current server session. Frontend camera-exposure.js in collapsible USBsettings
has manual/auto, ms field, range, read/apply/restore; bound to live MediaStreamTrack,
disables writes after camera switch until reread. Backend does not accept arbitrary
UVC controls or command args. Existing camera selector retained.
StreamCam range0.3–204.7ms; auto mode8, startup read33.3ms. Applied manual1,
priority0,8.3ms throughUI and verified readback. Browser720p negotiated60 but
callback/presented~30 still. Left manual8.3ms active as requested for motion.
Tests2USB guard/range and7vision passed, JSsyntax passed. vision.archive_calibration
backs up calibration+samples before reset/solve under runs/vision/calibration-archive.
Archived prior21samplecollection; previous calibration still active/preserved.
User readycheckerboard; first sample accepted, now1/15. Told user followguide,
nextleftside, then other positions/tilts, Capture each, Solve after15. Calibration
NOT complete. IABtab11 kept open, screenshot streamcam-calibration-start.png.
Server11034, disconnected; no motors. User can continue capture independently.

### StreamCam 60fps and nearby calibration UI, 2026-10-28
Moved collapsible USB exposure directly under camera selector. Calibration panel
now beside video on wide screens, directly below on narrow screens; capture and
preview together, existing IDs and saved sample preserved (1/15).
Added decoded-frame counter to browser camera meter, alongside rVFC unique and
presented frames. Native diagnostics/camera_fps.swift accepts camera name as sixth
argument. StreamCam native unchanged exposure at720p60 and1080p60 delivered
59.82PTSfps/59.78–59.89wallfps, zero drops (diagnostics/streamcam-native720.txt
and streamcam-native1080.txt). Probe explicitly reapplies interval after session
start. Following probe, IAB720p delivers59.9–60.0 on all three frame counters;
stopping/restarting browser preview retained60.0fps. No browser constraints change.
Earlier30fps cause not definitively isolated: effective capture state vs requested
rate suspected; do not claim proven WebKit defect or permanent reconnect fix.
Current preview720p60 for existing calibration workflow; native1080p60 validated.
Calibration unfinished; user collecting independently. No motor commands.

### Camera mode selectors and saved profiles, 2026-10-28
Added Resolution (1080p/720p/480p) and Requested FPS (60/30) selectors near camera.
Changing live mode reopens stream; settings remembered locally. Camera open errors
now include exception name and actionable close-other-previews/lower-mode retry.
Vision stores calibration and unfinished samples per camera deviceId + resolution
in runs/vision/camera-profiles.json, atomic replacement. Legacy data migrated;
20-view StreamCam720p RMS0.165 preserved. Verified UI roundtrip720 restores20views
and calibration;1080 starts0. FPS shares intrinsics at unchanged resolution/zoom.
New test_camera_profiles tests camera/resolution isolation, restart persistence,
and reset not clearing another profile;8 combined vision/profile tests pass.
Profile selection clears pose estimator/reference; backend invalidates observation.
Server session62636. IABtab15 single current preview1080 requesting60. IMPORTANT:
actual browser delivery~30 on all counters at both1080 and720 this turn. Native
1080 unchanged exposure again59.817PTS/59.908wall,0drops. Native initialization
no longer sufficient to restorebrowser60; uncapped ideal60 and explicit exact60
applyConstraints also delivered30. Earlier60 observation is not a durable fix.
Native process completed; browser1080 preview active, calibration0/15. User can
calibrate1080 now; smooth tracking speed still unverified until calibration.

### Isolated browser/native cadence diagnosis and direct native proof, Oct28
User stopped old preview for isolated tests. Minimal diagnostics/browser-capture
page served on127.0.0.1:8766 (session96443), no lab polling/overlays/tracking.
Explicit StreamCam1080 ideal60 returned negotiated60, actual29.9386fps with
unique timestamps AND changed160x90image hashes.720 returned29.9693 on all3.
Thus lab workload excluded. First default-camera run was FaceTime30; not evidence
about StreamCam. last-result.txt saves explicit720AX result.
Enhanced diagnostics/camera_fps.swift with luma hashes, optional format-only mode.
Native1080 explicitdeviceinterval:59.825PTS/59.884wall,439/439successiveimagechanges,
0drops. Same native format-only (no activeVideoMin/MaxFrameDuration writes):
29.926PTS/29.851wall, configuredMin0.0333333 max0.0416666, allimagesdifferent.
Evidence streamcam-distinct1080.txt,streamcam-format-only1080.txt. Strong causal
native timing difference, not proof of exact installed browser internals.
Current Chromium HEAD video_capture_device_avfoundation.mm sets connection timing
then activeFormat, doesn't set activeVideoMinFrameDuration; explicitly warns FPS
logging may not reflect actual format. Apple activeVideoMinFrameDuration docs say
preset changes reset timing. These support browser capture initialization hypothesis.
Historical720p60 transient not fully explained; prior counters didn't hashimages.

Built bounded diagnostics/native_frame_stream.swift -> /tmp/gimbal-native-stream:
60sec native1080p60, length-prefixedJSON(metadataPTS,sequence,width,height,stride,
drops)+rawluma overstdout. Python diagnostics/native_tracking_preview.py reads
continuously into latestframe slot, independent ArUco detection worker and inRAM
960x540JPEGpreview up to10fps atlocalhost8767. No poses/calibration/motorcommands.
Final native-tracking-proof.json:59.65capturefps,59.54detectionfps,0capturedrops,
3572processed/3579sequence, detectorlast120mean11.03ms. No cube visible/IDsnone;
NOT full calibratedposeperformance, default detector parameters (notproduction
SUBPIX). Nativecamera released after60sec; previewserver exits20sec later.
Screenshot output/cube-tags/native-capture-proof.png. Prototype notintegratedinto
Motionlab yet. User optionally asked toholdcube but noresponse bytestcompletion.
Mainserver62636 unchanged, calibration profiles preserved. No images recorded by
bridge; final screenshot only. Native approach proven feasible; calibration needs
native stabledeviceidentity and explicitprofile association before actualposes.

### Native capture integrated into Motion lab, Oct28
Implemented native/camera.swift + native/build.sh -> tools/native-camera.
AVFoundation enumerates native uniqueIDs/modes; explicitly applies selected format
and min/max device frame durations AFTER startRunning. For30/60 chooses highest-rate
format supporting requested mode so format/framing stays consistent. Outputs
length-prefixedJSON + raw luma; metadata camera PTS, host-clock-converted capture
UTCepoch,sequence,dimensions,stride,drops. Parent owns lifetime.
NativeCapture/CaptureSession in native_capture.py: separate reader/latestframe slot,
full Vision.track worker, independent previewJPEG worker20fps (960wide grayscale),
12frame preview cache keyedsequence pairedwith exact pose. Processing never backlogs;
results600deque delivered in batches. Sessionnonce protects preview/status fromoldtabs.
10sec clientheartbeat lease,2sec stalledframe detection, process terminate/wait cleanup.
Realcaptureepoch usedforcontroller freshness (subtract latency from publishtime).
Held/predicted poses remain displayonly. Images only savedifexistingcheckboxenabled.

controller_server.py uses sharedthreadingRLock for Vision onbackgroundthreads; APIs
GET/native cameras/status/preview, POST/native start/stop/tracking/recording, under
existing localhostHost/token/origin guards for mutations. Worker publishes measured
poses tocontroller/journal onasyncmainthread. Native sample capturesraw latestframe;
Vision.decode supports internal ndarray withoutJPEGroundtrip, browserpath retained.
Frontend native-camera.js defaultnative/backendselector plusexistingbrowserfallback;
camera/res/FPS persist; USBexposureboundnativecamera labelVIDPID, verifiedmanual8.3ms.
Native UI receives posebatches at~20polls/s but logs/processes~60; matched preview
loads drawoverlay onlyitsownpose. Existinggraph/export receivefullposebatch.
Cameraoff/tracklock explanations improved. Nativeframe size guarded;unsupportedmode
shows actionablelower-mode retry. Missinghelper instructsnative/build.sh.

Calibrations: legacybrowser720 preserved (20views,RMS.16465475). NativeID
native:0x1200000046d0893 nowhasnative1080 calibration,24views,RMS.19013992647.
Usercollected24; agentclickedSolve thenStarttracking, explainedgreySolve whiletracking.
Savedprofilelibrary insidecalibrationpanel supports explicit samecamera/framing reuse,
validatesresolution andcopieswithoutoverwritingoriginal. Native/browserprofileskept
separate byidentity. Switchingnative720->1080 andpagereloadrestored24views+calibration;
720native has no calibration, correctly doesnot borrowbrowser720. 30fpsselector
measured29.9;60restored59.8. NativehardwareID maychange withUSBport; reuse onlywith
explicit verifiedsameframing. No gimbal motor commands, disconnectedthroughout.

Validation31tests: native frameposeequivalence, modevalidation, sessionpreviewaccess,
profiles/copyisolation, vision,cubetracking,overlays,USB. Syntheticfullpipeline200/200
valid1080poses with2/3faces, mean7.66ms,p959.48 (diagnostics/native-full-pose-benchmark.json).
LIVE fullpipeline30s:1776/1776validposes,3visiblefaces,59.19594posefps,
59.82958capturefps,19supersededsequences skipped (~1%),0nativecapturedropsobservedUI,
processingmean14.292ms,p9516.109ms,capture-to-resultmean46.384ms,p9554.186ms.
Rotationstd [.04189,.04758,.02337]deg, translationstd [.0457,.0803,.1219]mm,
meanreprojection1.05469px. Stationaryprecision, NOT absolutegimbalaccuracy.
Evidence diagnostics/native-live-pose-benchmark.json, analyzer+startjson;
fulljournal runs/20261029T015123.437069Z-status.jsonl. Afterrestart59.6fullposefps,
threefacesvalid. Brief2face rejects whileuserpositionedcube excluded fromstationarywindow.

Finalserver session48374, IABtab18 labNative isdeliverable, native1080p60trackingON,
calibrationpanelcollapsed,preview+overlaysvisible. Final screenshot
output/cube-tags/native-motion-lab-live.png. Pendingcalibrationquestionsresolved.

## Faster native preview, Oct 28 evening
User requested preview/overlays closer to 60 fps and explanation of grayscale.
Removed fixed 50ms encoder throttle. Native encoder samples newest completed pose
at 1ms idle intervals; still 960-wide grayscale JPEG85, tracking uses full1080 luma.
New session-bound GET /api/native/frame?after=N&session=... returns little-endian
uint32 JSON length + JSON descriptor + JPEG. Descriptor and JPEG acquired under
same lock, source sequence matched exactly. 204 means no newer frame. Existing
preview endpoint retained. UI consumes separate preview loop, decodes ImageBitmap,
draws canvas + matching overlay in one requestAnimationFrame, closes bitmap.
Only one request/decode in flight, skips superseded frames, generation guard on
restart. Measurements still batched at50ms independently. Display FPS and image
age visible beside capture/pose metrics. Preview errors retry with actionable UI.
Canvas nativePreview is position:relative (override generic absolute overlaycanvas).
Grayscale began with native integration: luma-only pipe avoids color conversion;
not an accuracy requirement, color preview would need UV transport/conversion.
32 tests pass, including packet exact pose/JPEG pairing, duplicate suppression,
wrong-session rejection. JS syntax checked. 30s stationary live test:1790/1790 valid,
59.663 posefps,59.830 capturefps,5 skippedsequences,mean15.03ms processing,p9516.50,
47.13ms capture-to-result (prior46.38). UI preview59.7–59.8fps steady, occasionally
55–59 during interaction/motion; no guarantee locked60. Displayage usually51–73ms.
Evidence diagnostics/native-fast-preview-benchmark.json, diagnostics/analyze_fast_preview.py
(last30s, discards earlier session aftersequence reset), screenshot
output/cube-tags/native-fast-preview.png. Sourcejournal runs/20261029T021529.188389Z-status.jsonl.
Server session62700; IABtab19 speedTab deliverable; native1080p60 trackingON, saved
calibration restored. No gimbal connection or motor motion. User moved cube during
final screenshots, twofaces tracked. Older inaccessible tab18 not reused.

## Cube pan discrepancy retest, Oct28 19:40 PDT, in progress
User authorized controlled pan tests, StreamCam on tripod, laptop may be used.
IABtab20 panTab opened, native1080p60trackingON, cube C46677023 ID5 only initially.
Gimbal connected SX3S-B4R2WR, Pan Follow, startingencoder178.9deg,gyro~40.6,
tiltencoder89.2 roll2.7. Nativecalibration restored. No higher speed limits.
research/cube_pan_repeat.py uses existing /api/position/start(speed50,smooth,
require_camera true), heartbeat80ms,22sec outertimeout, alwaysPOSTstop finally.
Settled before/after8runningstate reads at120ms and epochwindows. Records in
runs/cube-pan-repeat.json, matched journal still20261029T021529.188389Z-status.jsonl.
research/analyze_cube_pan.py streamsjournal, SVD mean rotation eachsettledwindow,
full3Drelative Rodrigues magnitude, encoder/attitude meanwrappedpan differences.
Completedtargets176,179,176: encoder magnitudes2.900,2.7875,2.8125;camera3.241,
3.240,3.264;gyro/attitude3.3375,3.025,3.300. Ratios1.118,1.162,1.161.
OnlyID5 visible; exclude inference of absoluteaccuracy. Tilt/roll stable~.1deg.
Target173 stoppednear173.1 at4.95sec dueinvalidcamera;nexttarget170 stopped
near173 at.35sec for same reason. Both alwaysstopguard worked; no furthermoves.
These interruptedmoves aren't insettledcomparison. Currentgimbalstopped~173,
phaseReady, errorcamera missing/ambiguous/stale. Livepose recoversID5 afterward.
Asyncquestion pending: move webcam sideways/aimtwofaces, keepgimbaluntouched,
thenstationary; required for furthermotiontesting andsecondviewbias comparison.
Need continue targets across173/176/179 plus170 ifstable, comparebothdirections.
No sourcecontroller/trackingguards loosened. DiagnosticHTTPerrors nowprintdetail.

### Cube pan retest completed after second viewpoint
User confirmed two faces/tripod stationary. CUA confirmed faces2,5 accepted and
thinface1 consistentlyexcluded forinconsistency. Same native1080calibration.
Completed11 additional guardedmoves withoutfailure,14 totalsettled comparisons.
Targets secondview176,179,176,173,170,173,170,167,164,167,170. Allreached, final
encoder~169.975, alwaysstopfinally; positionstatusreached, no active motion.
Two earlier singleface-interruptedmoves remain excluded. 1832/1832 valid settled
endpoint frames across14completedmoves. Rawreads/timewindows/result/log in
runs/cube-pan-repeat.json; analyzed runs/cube-pan-comparison.json and.png.
Analyzer additionally re-solves eachface independently using CubeTarget andsameK/D,
subsampling everythirdframe, agreementnotdependent on jointcubepose fit.
Ratioscamera/encoder:
176–179 originalview1.118,1.162,1.161;twofaceview1.109,1.150.
173–176~1.12–1.13;170–173~1.085–1.112;
167–1700.8995decreasing/0.8986increasing;
164–1670.8101decreasing/0.8133increasing.
At164–167,encoder2.8875/2.8375deg,camera2.3391/2.3077deg,
attitude2.2/2.5deg. At167–170encoder3.05/2.925,camera2.7434/2.6285,
attitude2.6/2.8deg. Meanabsolute camera/encoderdiscrepancy.3827deg,
camera/attitude.1445deg across14moves. Twofaceindependentangles typicallywithin
.05–.17deg. Strong evidence ofangle-dependent reportedencoder-to-physical-angle
relationship, notoneglobalcamerascaleerror. DoesNOT establishexact sensor/electrical
cause or absolute metrology. No correctionfactor deployed. Recommend calibrated
pan mapping orvalidatedattitude feedback, heldoutangle validationbeforecontrollerchange.
Currentserver62700 unchanged; IABtab20panTab deliverable, nativecamera/trackingON,
BLEconnected, stoppednear+170. Laptopcanmove buttripod/base muststayfixedforfurtherdata.

## Corrected pan positioning implemented and held-out validation, Oct28
User explicitly reports current VERTICAL shooting mode and double-press button
switches horizontal/vertical. Mechanism remains unproven: do not assert encoder
sensor error or universal scale. Preserve configuration-specific interpretation.
Built research/fit_pan_map.py from previous two-face training11moves only. Six
piecewise-linear encoder knots [164,167,170,173,176,179], physical coordinates
[-5.11394852,-2.68331520,0,3.29168192,6.68161387,10.07231571]. Least-squares fits
signed camera displacements, anchor encoder170=physical0. TrainingRMS.03426deg.
Persisted runs/vision/pan-map.json. No validation data refit into model.
pan_mapping.py PanMap monotone checked forward/inverse interpolation, noextrapolation.
Configuration fingerprint mode0/orientationpacked0/tilt89.2/roll2.75 tolerance1.5deg;
this is NOT a verified portrait-mode flag. Fixedbase, unchangedmount/posture required.
PanPositioner PositionRequest coordinate encoder(default) orcorrected; corrected
requires camera andsingle target. Initialfreshencoder+everyread validatefingerprint
andrange. Convertphysicaltarget toencoder beforeexistingservo, preserves caps,
heartbeat,camera,stop,braking. Physicaltarget/start/final/error returnedseparately;
finalphysicalstatuschecked±.5deg. Speed/easing/internaltrajectory remainrawservo;
endpoint correction only. Timeline explicitlyremainsencodercoordinate.
Controller snapshot pan_map; UI Anglecoordinate dropdown under Go to a panangle,
correctedrange/zero/confighelp,target minmaxvalidation,current±3/readmapped, rawencoder
plot remainslabeled. New test_pan_mapping4 tests;47combined tests passed.
Node syntax positioningchecked. No correction ofgyroabsoluteheading.

Heldouts research/corrected_pan_holdout.py (sameboundedAPI+heartbeatdriver),
8completed targets at encoder-equivalent168.5,165.5,168.5,171.5,177.5,174.5,
171.5,174.5, i.e. five intermediate targets not used in training.
Oneinterruptedtarget174.5 encoder-feedbacktimeout near174.6 stopped/zeros,
excluded; reconnected+freshread thencontinued. No timeoutloosening.
Raw runs/corrected-pan-holdout.json; research/analyze_corrected_pan.py computes
SVDmeanendpointrotation, projection onto signed physicalpanaxis fromtraining,
anchoredtofirststartpose withmappedstartangle(-.067deg approx). This measures
relativepositionaccuracy, notabsoluteorientationmetrology. No cameramotionduringtests.
Results runs/corrected-pan-validation.json:8/8within±.5deg,meanabs.086682deg,
RMS.143940deg,maxabs.382983deg. Cameraendpoint errors [-.01099,+.04692,-.05933,
-.10134,+.02137,-.38298,+.03223,-.03830].1132/1132valid settledframes.
Independentface2/5solves included. Mappedencoder errors distinctfromcameraerrors.
Camera/pose rate~50–55fps here dueface1 recovery overhead, nativecapture59.8.

Finalserver39587 journal runs/20261029T025358.757120Z-status.jsonl. IABtab21mappedTab
marked deliverable, BLEconnected Ready/stopped, encoder174.5, corrected~+4.99deg.
Camera native1080p60trackingON,savedcalibrationrestored,faces2+5 acceptedface1excluded.
UIcorrectedselected,target4.99,defaultspeed40. Screenshot runs/corrected-pan-controls.png.
TemporaryUIloadinstrumentationremoved. Earlierreloadleftpositioningscriptinactive;
subsequentreloadverifiedselection/help/currentread/Moveenabled; no persistentrootcause
established, avoidclaimingfixedUIloadrace. Browseroldtabsnotcontrollable, fresh21 used.

## Horizontal mode map + validation, Oct28 20:15 PDT
User switched horizontal via doublepress after stoppedverticalbaseline recorded in
runs/vertical-before-mode-switch.json. Post-switch runs/horizontal-after-mode-switch.json:
SDKtiltencoder89.3->.5,roll2.8->2.6,pan174.5->174.7;orientationpacked remains0.
Do NOT label that byte a shootingmode flag. Twoacceptedfaces1+5, excludedface4.
Horizontal training11rawtargetmoves complete, output runs/horizontal-pan-training.json,
analysis runs/horizontal-pan-comparison.json. Panrange164..179 exactlysameasvertical.
Fit research/fit_horizontal_map.py produces runs/vision/pan-map-horizontal.json:
physicalnodes[-5.12269763,-2.63657764,0,3.41297217,6.69497779,10.04219692],zeroenc170,
trainingRMS.05831. Largestnodeoffsetvsvertical.12129deg. Localpanrelationshipsimilar;
mode-switch doesnotremove distortion. Cannotgeneralize beyondlocalrange/oneunit/load.
Gyroattitudedriftlargerinthisrun; camera usedforfit/validation, notgyro.

Preservedvertical runs/vision/pan-map-vertical.json plusoriginalpan-map.json.
PanMap.load(profile) whitelistvertical/horizontal, defaultverticalbackcompat.
PositionRequest map_profile explicitdefaultvertical, correctionguardconfigeachread.
Horizontaltilt.5/roll2.6,tolerance1.5deg. Controller snapshot pan_maps; UIcoordinate
optionsencoder/correctedvertical/horizontal, selectedmapranges/read/targetconversion.
Added profileisolation/mismatchtest. Fixedmappinglifetime:clearedinrunfinally so
laterrawaxis/rangesurveys don'tinheritcorrectedrangeguard.49combinedtests pass.

Validation research/horizontal_pan_holdout.py +analyze_horizontal_holdout.py.
Sevenfullyrecordedheldoutmoves atencoder-equivalent177.5,174.5,168.5,165.5,168.5,
171.5,174.5;fiveuniquetargets,noneusedinfit. Firstattempt171.5 reachedbutsubsequent
settledread failed andfinallystopreported4/5ack, thusnoendpointrecord andexcluded.
Camera120frames/2.17secrotationrange.146deg confirmedstationary; reconnect,
explicitstopandreadverifiedReadybeforecontinuing. UnderlyingBLEissueunresolved.
Results runs/horizontal-pan-validation.json:meanabsanchoredcameraerror.121990deg,
max.265109deg,all7within.5deg;960validendpointframes. Referencefirstcamerapose
anchoredtomappedinitialangle,relativeaccuracyonly. Errors[+.15926,-.26511,-.16880,
+.10415,+.05225,+.09861,+.00575]. Noheldoutdatausedtofit.
Trainjournal20261029T025358.757120Z;validation20261029T031107.611817Z.

User askswhy onlysmallmoves/needextents: explainedlocalmaptestsnotfullrangeproof.
Prior~299pan/~325physicalrollspans arepreviouspostureonly,notbothmodevalidatedlimits.
Appended explicitdefinitionofdone/remainingplan toCAPABILITIES-2026-10-26.md:
allaxis/modecoordinates,fullrange/endpoints/speed/braking/coupling,fieldcoverage,
BLEfault/stopreliability,physicalmulti-axisSDK/timelines,thencompliance(deferred).
No newfullrangesweep thisturn; userquestionansweredwithoutclaimingdone.

Finalserver94892, journal20261029T031507.961189Z;IABtab22horizontalTabdeliverable.
BLEReady/stoppedpan174.6,native1080p60trackingON,profilehorizontal selected,target5.16,
speed40. screenshot runs/horizontal-pan-controls.png. Actualcapture59.8,pose~54fps
becauseinconsistentface recovery overhead. Currentconfigurationhorizontal.

## 2026-10-29 horizontal wide sweeps in progress
User requests overlapping pan/tilt/roll horizontal ranges, then vertical, plus orientation-toggle command and BLE stalls. runs/horizontal-wide-sweeps.jsonl records each guarded leg; research/wide_sweep.py and overlap_sweep.py drive existing /api/axis/survey with heartbeat. Native StreamCam1080p60 remains active, IAB tab23 sweepTab.
Pan horizontal endpoints -33.5 and -94.3 via long arc through ±180: ~299.2 encoder degrees. Starting174.5 swept toward-33.5 then reverse with~15° overlaps and~59° legs to-94.3. Restored near174.3. One missing0x84 reply at03:21:14.732UTC: request ACK30ms, no notification, all five stops ACK. Reconnected and continued. Camera occluded by arm around one pan interval; do not claim complete optical coverage. Preliminary coverage analysis runs/horizontal-wide-analysis.json, endpoint rotations approximate because first30frames include startup motion; NOT precision calibration.
Tilt+50 reached plateau gyro~26°, encoders tilt347.6 roll34.9 pan155.7. Reverse tilt lost BLE at03:32:59UTC. USER CONFIRMED manually disabling Mac Bluetooth while disconnecting headphones caused it, and gimbal physically stopped itself. Not spontaneous stall. All0/5 stops undeliverable; subsequent reconnect, stops, and stable reads succeeded near tilt350.1 roll29.9 pan159.3. Resume reverse tilt then roll, no vertical switch yet.
PacketLogger Untitled2 captured03:31 onward incl deliberate host radio interruption; stopped capture, save dialog currently stuck disabled Save/NewFolder despite filename horizontal-wide-stalls.pklg and runs folder. Trace remains in window, not yet saved. Native app CUA menu can stick; performSecondaryAction(menu,'Cancel') resolves.
SDK immediate orientation candidate now traced: p48 string atELF0xab36e, dispatcher1bf418 -> getBuffer_setTurnRoll90@1d00f8 -> cmd_set_gimbal_over_turn_roll@157700 -> opcode48 empty payload, frame aa55060000484eff. NOT tested yet. research/probe_orientation_switch.py prepared standalone single-write probe; requires server BLE disconnect first, keeps native camera active. Test AFTER horizontal ranges from centered visible posture. Boot-direction setter is unrelated; isSupportGimbalScreenOrientation excludes nativeX3SE1004. p75 horizontal reverse not yet traced.

### Wide horizontal pass completed; Bluetooth orientation command works
See research/HORIZONTAL-WIDE-RANGES-2026-10-28.md for full results and caveats. Horizontal-start pan endpoints−33.5/−94.3 longarc299.2encoder°, camera longarc~295.6°. Tiltattitude+26/−50.5,camera75.99°. RollSDKtilt281.1/316.0 longarc325.1encoder°,camera~324.9°. 6916samples exported horizontal-wide-mapping.csv, exploratory plot output/horizontal-wide-mapping.png. No broad correction model enabled.
Orientation command0x48 VERIFIED once horizontal→vertical: startSDKtilt359.6,end88.8;camera90.307°,stableposes. Gimbal nowSTOPPED VERTICAL. No button press needed. Reverse/universalposturebehavior not tested. New orientation_switch.py + route/api/orientation/probe shareheartbeat/Stop; nearhorizontallevelstartguard. Tests14passed coveringnewprobe+range+panmap. research/run_orientation_probe.py used; older standaloneprobe_orientation_switch.py was prepared but NOT run and is superseded.
Backend restarted: activeexecsession40638, journalruns/20261029T034945.322198Z-status.jsonl. IABtab23 sweepTab reloaded, native1080p60 calibrationrestored andcube trackingactive. Keep/markdeliverable.
PacketLogger UI became unresponsive after export, but ORIGINAL capture continues to file /Users/alex/10.28.26 8.29.04[NNBSP]PM.pklg. Copied snapshot runs/horizontal-wide-hci-0.pklg; anothertrace -1.pklg andtext saved. No source erased. HCI proves03:34:44 missingreplyabsentathostdespitenormalACK;03:48:11.754statusrequestACKdelayedto12.804(~1.05s),EAa03000remoteoff12.787,flags0instatus,EAa03001at13.222. Correlationnotcausality. FourstopsACKafterqueueunblocked;reconnectstableandcompletedreturnbeforeorientationtest. HostBT-off03:32:59wasUSERactionnotspontaneous;userconfirmedgimbalstoppeditself.
