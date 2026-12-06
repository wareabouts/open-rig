# Hohem alternate motion paths and speed

Investigated 2026-11-06 against the locally retained Hohem Joy Android 2.00.01 APK, decompiled Java, native disassembly, and existing X3 SE hardware records. No motion or settings writes were made for this investigation. APK provenance and SHA-256 are recorded in [APK-RESEARCH.md](APK-RESEARCH.md).

## Finding

The app does have a **different remote-joystick command: 0x6E**, distinct from the ESP32's current 0x67. This makes a matched comparison worthwhile, but neither the source nor our prior tests establishes a higher top speed. Mode selection has already demonstrated a stronger effect on sustained motion: Pan Follow avoided the All Lock plateau with the same 0x67 input. That is persistence of movement, not proof of a higher motor speed ceiling.

## Evidence by path

| Path | What the app actually does | What it tells us about faster movement |
|---|---|---|
| Remote joystick, 0x6E | `RemoteActivity.t1()` passes normalized joystick coordinates into `x7/l.v`; p223 `JOYSTICK_CONTROL` dispatch multiplies them by signed 500 and emits 0x6E. Release sends five zeros through the same path. | A real alternate control path, not a guessed opcode. Its raw500 is a normalized full-stick request and cannot be equated to raw500 in0x67 without measurement. |
| Direct velocity, 0x67 | `x7/l.B` populates pan/tilt/roll integer values under p224. Used by the newer Fantastic Rotation branch and native timed panorama. | Current ESP32 opcode is an official motion path. No boost flag or speed multiplier appears in this serializer. |
| Timelapse velocity, 0x68 | `x7/l.C` and timer selector1 use p225. One model-gated timelapse branch computes raw from desired degrees/second divided by0.012, versus0.05 for its0x67 preparation move. | Evidence for a *finer/slower* scale on those models, not a turbo mode. Gate covers Java66/68, not X3 SE22. |
| Angle-plus-speed, 0x6C | Panorama builder emits signed16-bit angles, separate three-byte speed fields, and enables. | Separate trajectory path worth investigating for planned moves. Larger numerical fields do not establish greater physical speed; units and interruption behavior remain unresolved. |
| Rocker/follow speed settings | UI writes p111 LR values2/5/9 and p113 UD values1/3/7; follow-speed is p105 and separate per-axis/custom properties. | Saved configuration, not a larger0x67 setpoint. No primary-source evidence found that these multiply0x67. Their effect on0x6E needs a matched test. |
| “SpeedControlV2” | Native capability gates tracking command format0x60 versus0x64. | Not a high-speed67/68 selection.0x60 has a different packet format; substituting it into the six-byte speed frame is invalid. |

Primary-source references:

- Remote joystick caller: [RemoteActivity.java](../../vendor/decompiled/sources/com/hohem/remote/remoteactivity/RemoteActivity.java), lines1108–1128; property assembly: [x7/l.java](../../vendor/decompiled/sources/x7/l.java), lines313–325; native scaling/opcode: [joystick-dispatch-disassembly.txt](../../tools/joystick-dispatch-disassembly.txt), lines105–129 (ELF0x1d3540–0x1d35a0); release: [ii/a.java](../../vendor/decompiled/sources/ii/a.java), lines61–64.
- Direct/alternate speed properties: [x7/l.java](../../vendor/decompiled/sources/x7/l.java), lines88–115; dispatch [cg/j.java](../../vendor/decompiled/sources/cg/j.java), lines63–77; native [speed-dispatch.txt](../../tools/speed-dispatch.txt), `exp_speed_ctrl_67`0x1d36fc and `exp_speed_ctrl_68`0x1d3910. Model-specific Fantastic Rotation trace is recorded in [APK-RESEARCH.md](APK-RESEARCH.md), “Follow-up: exact velocity dispatch and X3 SE UI path.”
- Timelapse scale: [camera/b.java](../../vendor/decompiled/sources/com/hohem/moudle/camera/b.java), lines101–123; initialization [MomentPlayView.java](../../vendor/decompiled/sources/com/hohem/moudle/camera/view/MomentPlayView.java) (detailed trace in [PROTOCOL-MOTION.md](../../PROTOCOL-MOTION.md), lines173–185); model gate `com/hohemtech/hohempro/baselib/utils/x.java:400–409`.
- Angle/speed serialization: [qf/a.java](../../vendor/decompiled/sources/qf/a.java), lines242–253; speed/angle roles cross-checked with `SpecValueAngleControl` and native builder in [APK-RESEARCH.md](APK-RESEARCH.md).
- Rocker setting writes: [HohemSettingsView.java](../../vendor/decompiled/sources/com/hohem/settings/HohemSettingsView.java), lines649–676; follow property definitions: [LinkPid.java](../../vendor/decompiled/sources/com/example/bean/LinkPid.java), lines20–24. Native follow setter emits combined0x7C configuration: [follow-config-disassembly.txt](../../tools/follow-config-disassembly.txt), lines5–68. This combined configuration preserves cached companion fields; avoid guessed writes.
- Tracking capability predicate and callsite selection: [speed-capability-disassembly.txt](../../tools/speed-capability-disassembly.txt), `isSupportSpeedControlV2`0x178904; [tracking-v2-selection-disassembly.txt](../../tools/tracking-v2-selection-disassembly.txt). X3 SE native mapping and version comparison are consolidated in [PROTOCOL-READBACK.md](../../PROTOCOL-READBACK.md), line114 onward.

## Existing hardware results supersede earlier “untested” labels

[INVESTIGATION-2026-10-26.md](INVESTIGATION-2026-10-26.md), lines27–46, records that0x6E±50 **did move this X3 SE in both directions**, but still plateaued around three seconds in All Lock.0x68+50 over six seconds produced no clear motion above roughly0.2° variation. Nominal±1°0x6C probes responded asymmetrically and did not establish accurate position or speed semantics. Raw writes and feedback are retained in `runs/20261026T204810.553148Z-status.jsonl`, `runs/20261026T204932.052903Z-status.jsonl`, and `runs/opcode-analysis.csv`.

The same investigation, lines5 and48–63, documents that changing All Lock mode2 to Pan Follow mode0 sustained0x67 motion for six seconds, restoring mode2 reproduced the plateau, and complete settings were restored after each temporary change. The later speed characterization used Pan Follow; mode0 therefore does not itself unlock an untested higher ceiling beyond those results.

The parent investigation read the running USB bridge state on2026-11-06: USB and gimbal connected, fresh status, stopped, `mode_code:0` (Pan Follow). The current setup therefore already avoids the known All Lock condition. Hohem’s [official X3-series guide](https://hohemtech.zendesk.com/hc/en-001/articles/36382711392669-All-about-iSteady-X3-series) describes PF/PTF/L/POV in terms of following handle movement; this does not establish a faster remote-joystick mode.

## Next useful comparison

First verify current mode and saved joystick settings. Then compare0x67 and0x6E with the same brief, modest input, axis, mode, pose, load, cadence, and measured physical movement, using each opcode's own zero stop. This answers whether the joystick command has different scaling or response. If it does, compare the app's slow/medium/fast rocker setting while preserving and restoring every original setting. Increase only within a characterized range after establishing direction and stopping. Do not repeat the known560 reversal to seek speed.

A low-input0x6E comparison in Pan Follow is more informative than simply changing the production opcode or repeating the already tested All Lock plateau.0x6C speed-field characterization is a separate planned-move experiment, not a drop-in joystick replacement. None of these hypotheses currently justifies advertising a faster maximum.
