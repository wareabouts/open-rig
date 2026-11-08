# Development tiers

Updated 2026-11-07. This is the priority and dependency map, not a schedule or a claim that planned hardware works. The tiers below are a proposed delivery order. Feature behavior and validation evidence live in [APP.md](APP.md) and the linked protocol documents.

## Current baseline

Available: simulated base/aim control; separate Posed Path and Sequenced Route drafts; Bézier graph/path editing; aim targets; sampled kinematics and automatic timing; editable rig geometry; Set Home reanchoring; Onion Skin; camera mini-preview; local feedback and diagnostics. Live USB gimbal control is separate from simulation. Pixel SRT video has been tested end to end. Base motion, physical teaching and sequence execution are not integrated.

Recent planning work includes distance-spaced blue/red onion skins, multi-channel selection and grouped retiming, editable spatial aim curves, vertex easing menus, right-drag panning, selected-key deletion with Undo, independent stacked base/gimbal timelines, aim translation gizmos and a fading ground grid. These are Tier 1 improvements; they do not advance the physical execution gates.

Current status: Tier 1 is active. Tier 2 has component experiments but still needs integrated measurement and stopping tests. Tiers 3 and 4 are not implemented. Tier 5 has working Pixel video and USB gimbal control as partial groundwork; ESP32 Wi-Fi and camera API control remain future work. Tier 6 remains planned.

## Tier 1: Finish the planning workflow

**Can proceed now, without assembled motors.**

- Combine pose capture and relative-step entry in one sequence workspace. Preserve both existing drafts during migration; decide whether relative instructions remain symbolic after earlier edits.
- Add a constrained base-compensation planner for unreachable gimbal targets, distinguishing changes to travel direction, axle pivots and path edits. Timing adjustment alone cannot solve joint range violations.
- Extend the existing multiselect/channel overlays with linked/aligned handles and further Blender-style shortcuts. Add these incrementally rather than promise Blender parity.
- Persist useful view preferences, keep selected poses easy to find, and test complete capture/edit/preview/undo flows at narrow and desktop sizes.
- Improve camera reconnection and setup recovery; measure stream latency and CPU cost before selecting a higher-frame-rate or WebRTC path.
- Keep new feedback tied to a concrete feature or defect with an observable completion condition.

**Exit:** an operator can build and revise a representative shot, recover from a disconnected stream or page reload, and preserve both old drafts. Automated model checks and in-app interaction checks cover those flows.

## Tier 2: Establish trustworthy rig measurements

**Firmware preparation can run alongside Tier 1. Physical validation needs the assembled rig.**

- Integrate two motor drivers and both wheel encoders. Verify pin assignments, I²C addresses, direction signs, unwrapped counts and driver disable behavior.
- Calibrate effective wheel travel and spacing with the installed 80 mm wheels and adjustable tripod geometry. Test repeatability, load and floor slip.
- Expose timestamped raw gimbal joint readings alongside wheel feedback. Determine which calibrated camera orientations are supportable; raw encoders are not world pan/tilt/roll.
- Track physical-reference validity after reboot, lifting, slipping or manual repositioning. Keep planned, commanded and measured poses separate.
- Test watchdogs, stale feedback, motor/encoder disagreement and physical stopping independently of browser/video refresh.

**Exit:** recorded bench and floor tests demonstrate measured motion, known signs/units, explicit reference invalidation and stopping on connection or feedback loss. A simulation pass does not satisfy this gate.

## Tier 3: Teach and recall a real pose

**Depends on Tier 2 measurements and bounded control.**

- Capture a coherent stationary pose from wheel counts and gimbal feedback, including adjustments made with the on-gimbal stick.
- Use the same capture operation for the web button and a handle/battery-box button. Reject stale or moving samples with a recovery action.
- Add SSD1306 status and saved-pose confirmation. Confirm the final harness and module electrical requirements before treating proposed pins as final.
- Recall one measured pose at bounded speed; validate gimbal repeatability and distinguish measured-pose recall from world-space target solving.
- Specify physical Home/return behavior separately from the planner's current scene reanchoring operation.

**Exit:** teach, manually adjust, capture and recall poses repeatedly on the real rig; feedback and OLED agree on success/failure. A requested command alone never counts as arrival.

## Tier 4: Execute coordinated shots

**Depends on Tier 3. Begin with a two-pose move.**

- Give the ESP32 ownership of the motion clock and a complete validated plan. Define a versioned plan/capability contract and explicit live arming.
- Coordinate base and gimbal motion through acceleration/deceleration, arrival and settling. Compare requested and measured progress.
- Stop the whole shot on a failed segment. Define cancellation, resume and restart behavior; verify them with dropped connections and stale feedback.
- Expand from A→B to multiple poses, holds, reversals and validated point/memory limits. The current editor's 32-pose cap is not a proven firmware capacity.
- Validate continuous curves and camera target compensation against actual kinematics and joint limits. Add physically executable return/loop paths.

**Exit:** repeatable measured multi-pose playback, with failure handling tested on hardware. Browser animation and video delivery are not used as the motor clock.

## Tier 5: Make remote operation practical

**Depends on the relevant Tier 4 stop/ownership guarantees; camera-only work can proceed earlier.**

- Add authenticated ESP32 Wi-Fi provisioning, capability handshake and controller ownership. Choose AP versus existing-network operation; test Wi-Fi/BLE coexistence and lost-controller stopping.
- Improve video quality/frame rate or transport using measured latency, CPU and reconnect evidence. Test simultaneous phone recording and streaming.
- Investigate the Pixel's Blackmagic camera API for status, recording and supported settings. Establish scoped certificate trust and authentication; the current stream does not provide camera control.
- Add reusable shot management, repeat/timelapse workflows and unified replayable diagnostics where operator testing demonstrates a need.

**Exit:** desk operation works through connection changes and failures, with independent camera/rig status and clear recovery. Camera API controls require actual device readback validation.

## Tier 6: "Shitty cameraman" and subject-aware motion

**A video-only prototype may start in parallel; autonomous movement waits for Tiers 2–5's relevant guarantees.**

- Start with manual subject selection, tracking confidence and an editable framing box drawn on video.
- Prototype framing offset, dead zone, reaction delay, smoothing and bounded catch-up speed. Compare steady and deliberately imperfect behavior in simulation.
- Preview predicted pan/tilt and base movement before authorizing execution. Make subject loss, stale video and manual override explicit states.
- Enable bounded physical following only after calibrated orientation, base feedback, ownership, travel constraints and stop behavior are validated.

**Exit:** tracking and behavior tests pass on recorded/live inputs; hardware tests demonstrate stopping on loss and limits before autonomous operation is considered available. This does not imply obstacle avoidance.

## Immediate work queue

1. Specify the unified sequence migration and relative-step semantics.
2. Measure Pixel stream latency and test reconnect recovery without disturbing a shot.
3. Prepare the integrated firmware/telemetry contract and bench checklist while the rig is being wired.
4. Once assembled, complete Tier 2 measurements before exposing live teaching or planned base motion.

## Backlog and decision maintenance

A tier is a dependency/priority classification, not issue status. Track implementation tickets in [GitHub Issues](https://github.com/wareabouts/open-rig/issues) and link them here as they are created. Record settled choices in [DECISIONS.md](DECISIONS.md), with source, rationale, consequences and any superseding decision. Keep unconfirmed ideas labeled proposed; do not turn this roadmap's suggested order into a user-approved commitment.

The in-app feedback store is a local intake queue, excluded from Git. Accepted work needs a versioned ticket or roadmap entry so it survives independently of that store. Completed UI feedback from 2026-11-07 is summarized in [APP.md](APP.md#viewport-layout-and-feedback-pass--110726).
