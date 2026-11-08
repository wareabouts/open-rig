# Decision log

Recorded 2026-11-07. These entries summarize earlier user choices and the implemented baseline retrospectively; this is not a claim that a formal log existed throughout development. Implementation details and dated checks remain in [APP.md](APP.md), [PROTOCOL.md](../PROTOCOL.md) and their linked research.

## Confirmed product choices

| ID | Decision and source | Reason and consequences |
| --- | --- | --- |
| D01 | Keep base movement simulated for now. User explicitly requested this when approving the three-tab planner. | The complete tripod is not wired. Planner previews must not imply physical execution or measured arrival. Live gimbal control remains separate. |
| D02 | Start with a USB connection to the ESP32. User selected USB for the first control test. | Provides the initial working control path. Wi-Fi is future work, not a functioning alternative implied by a settings choice. |
| D03 | Set Home places the existing path's first pose at the current rig position and aligns its initial forward direction with the rig. User explicitly confirmed “reposition the path to start here.” | Supports reusable shots. Grid origin and forward reset together; path and aim coordinates must transform consistently. This is a scene operation, not physical homing. See APP.md's Set Home placement semantics. |
| D04 | Rig geometry must be editable; default wheels are 80 mm diameter. User supplied the wheel size and explained that adjustable tripod legs change geometry. | Fixed wheel spacing and camera-to-axle offsets would misrepresent the rig. Physical calibration still needs measured values and travel tests. |
| D05 | Automatically adjust timing to respect motion limits while preserving path shape. User requested this instead of warnings alone. | Timing changes need visible feedback. Slowing down cannot repair an impossible path, unreachable aim or invalid geometry; those require an actionable explanation. Current checks use simulation estimates. |
| D06 | Support both aim-target animation and explicit gimbal-axis editing. User requested an aim workflow while retaining individual axes. | Preview targets and orientation together. Measured motor positions cannot be treated as calibrated world orientation without validation. |
| D07 | Put an expandable camera preview in the route viewport's bottom-right corner. User requested simultaneous driving and viewing instead of a separate camera tab. | Keep aiming controls usable beside the feed and keep hardware/simulation state clear. Video failure must not erase a shot. |
| D08 | Keep a local Git repository and commit updates. User explicitly authorized initialization and a baseline commit. | Baseline is e2986c3 on main. Credentials, recordings and generated runtime files are excluded. No remote is configured; local history is not an off-machine backup. |

## Repository and tracker setup, 2026-11-07

The user selected GitHub Issues for collaboration and approved the private repository `wareabouts/open-rig`, the five default triage labels, and the agent configuration draft. The local repository now tracks that GitHub remote. Configuration lives in `docs/agents/`; the roadmap and decision log remain versioned alongside the code. This updates D08's initial local-only state.

## Implemented technical choices

These describe the existing implementation, not separate user approvals.

- **Differential-drive simulation:** model the two fixed front wheels, rear caster and camera offset from the axle. Path-following orientation and wheel limits matter because arbitrary sideways base motion cannot be executed by this arrangement. Hardware validation remains outstanding.
- **Local video receiver:** receive encrypted SRT through FFmpeg and expose bounded JPEG previews through the local bridge. This enabled a working Pixel test with the available tools. Latency and concurrent recording still need measurement; WebRTC remains an option, not a selected replacement.
- **Separate stream and camera control:** Blackmagic live video does not establish native remote-control or HTTPS API access. A working picture must not imply that recording or exposure controls work. The imported Pixel stream profile required manual entry of its SRT passphrase.

## Open decisions

- Whether to merge Posed Path and Sequenced Route into one sequence workspace, and how relative steps react to earlier edits. Preserve both drafts if migration proceeds.
- Physical home/reference validity, calibration and return behavior after slip, lifting or reboot.
- Calibrated gimbal limits, world orientation and target solving; supported native gimbal modes.
- Wi-Fi provisioning, controller ownership and loss-of-connection behavior.
- Video transport improvements and Blackmagic camera-control integration after device tests.
- Subject-tracking behavior and the boundaries of any future autonomous base motion.


## Keeping this current

When a choice is settled, add its source, rationale and consequences here. Mark proposals as open until confirmed. When a decision changes, keep the old entry and link its replacement rather than erase the history. Use a separate architecture decision record under `docs/adr/` for a costly architectural trade-off that needs more explanation.

The [roadmap](ROADMAP.md) records proposed delivery order. [APP.md](APP.md) records implemented behavior and validation. Local in-app feedback is intake, not the sole durable record of accepted work.

## Planning closeout and local Wi-Fi, 2026-11-08

Source: Alex asked to finish the proposed Tier 1 batch, prepare Tier 2, replace the Sequenced Route tab with a near-MVP Shitty Cameraman tab, and connect the ESP32 through the existing network.

- Shitty Cameraman takes the third tab. Relative steps are available in Posed Path's Poses drawer; the old route draft remains accessible through Open saved route. Relative steps still resolve to poses when added. This settles the tab replacement, not symbolic route semantics.
- ESP32 station mode preserves the laptop/phone network for video. The laptop bridge owns discovery and authenticated transport; the browser remains a loopback portal. USB provisions a per-device key and Wi-Fi credentials. See NETWORK.md for the wire contract and hardware validation limits.
- Subject following begins as a video-patch tracker and simulated gimbal output. It does not identify people, infer subject distance, command the base or send tracking motion to hardware. Physical following retains the Tier 2–5 gates.
- Saved view/Home state is a simulation convenience. It must never restore a physical reference after a reboot. TELEMETRY.md defines the preparation contract and bench evidence needed before teaching.

The remaining general base-compensation solver and symbolic route editing are follow-up planner work, not part of this closeout batch. End-to-end video latency and CPU measurements await an active phone stream; displayed local delivery timings do not substitute for them.
