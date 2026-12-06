# Motion and configuration protocol map

Investigated 2026-10-26 using Hohem Joy Android 2.00.01 build 886. This is static analysis of Hohem's APK, with previously recorded X3 SE captures identified separately. No hardware commands were sent during this investigation.

## Findings that matter for the slowdown

The SDK has a separate joystick command, **0x6E**, exposed as `JOYSTICK_CONTROL` / `p223`. Its normalized input range is approximately -1 to +1, converted to signed raw values with magnitude up to 500. The current controller sends **0x67**, which Hohem also uses for continuous timed panorama motion. This distinction is a useful next experiment, but does not establish that changing opcodes will fix the slowdown.

Native `LinkPanorama::speedRun()` repeatedly writes an unchanged 0x67 packet, waits 60 ms after each write, and sends an explicit zero packet at the end of each step. The Android X3 SE Fantastic Rotation path instead uses a 100 ms timer. There is no universal 60 ms requirement established by these sources, and no 2.5-second firmware watchdog can be inferred from them.

No acceleration, easing, duration, or displacement field exists in the six-byte 0x67/0x68/0x6E payload. No automatic slowdown or recenter logic was found in those packet builders. Firmware handling, follow mode, configured limits, and physical stabilization remain possible explanations. They must be separated experimentally.

Sources: [native panorama sender](tools/panorama-speed-disassembly.txt), addresses 0x188e08–0x1890e0; [native joystick dispatch](tools/joystick-dispatch-disassembly.txt), 0x1d33b8–0x1d36fc; `uf/m.java:62–65`, `cg/j.java:62–77`, and model selection described below.

## Evidence and scope

All Java paths below are under `vendor/decompiled/sources/`. Native addresses refer to ARM64 `vendor/native/lib/arm64-v8a/libblink.so` in the exact APK identified in [APK-RESEARCH.md](docs/history/APK-RESEARCH.md). Hohem distributes this APK through its [official app support page](https://hohemtech.zendesk.com/hc/en-001/articles/37222820898461-Hohem-apps) and [download](https://storage.gimbalengine.com/app/joy/hohemjoy_2.00.01.apk).

- **Traced** means the local vendor implementation directly establishes the encoding or call path.
- **Captured** means the project has observed the command on this X3 SE. Captures do not prove every input or firmware mode works.
- **Candidate** means the shared SDK contains the capability, but X3 SE applicability or physical semantics remain unverified.

The shared SDK covers many products. Java model ID 22 is X3 SE, but native capability functions use a different product-number system. Do not substitute Java 22 into native product comparisons.

## Motion command inventory

| Operation | Wire form | Evidence | X3 SE status |
|---|---|---|---|
| Timed continuous velocity | 0x67, pan/tilt/roll signed BE16 | `x7/l.B`, p224; `exp_speed_ctrl_67` 0x1d36fc; `cmd_speed_ctrl` 0x151abc | Captured in official app; our pan/tilt holds tested |
| Alternate velocity | 0x68, same six bytes | `x7/l.C`, p225; `exp_speed_ctrl_68` 0x1d3910 | Candidate; Android Smart Motion Time Lapse uses this path in some branches |
| Remote joystick | 0x6E, same six bytes | p223; `exp_rocker_ctrl` 0x1d33b8; `setRemoteRockerControl` 0x1252b8 | Candidate; no live X3 SE confirmation from this analysis |
| Legacy tracking velocity | 0x64, first two signed BE16 values, zero third | `cmd_speed_ctrl_track(int,int)` 0x151c20 clamps each input to ±510 | Candidate |
| Packed tracking | 0x60, different format | `cmd_speed_ctrl_track(short,short,int,int)` 0x151cdc | Candidate; do not reuse six-byte velocity layout |
| Relative angle steps with speed | 0x6C, twelve-byte payload below | `qf/a.java:242–253`, native `cmd_angle_ctrl` 0x15191c | Captured in X3 SE panorama sequences; relative interpretation strongly supported |
| Center | 0x47, no payload | `cmd_centering` 0x151738 | Captured; recenter is not a general zero-velocity command |
| Timelapse positions and playback | 0x91 with subcommands | Native builders 0x152078–0x152ab8 | Family captured from official Mac app; exact Android position encoding remains to test |
| Quaternion/sensor control | SDK `SENOR_CONTROL` p180, four float inputs | `x7/l.A:73–85`, `cmd_set_gimbal_motion_control` 0x157498 | Candidate; not decoded enough here to send |

The command table intentionally does not prescribe packets for untested families. In particular, the same numeric value can be an opcode, payload subcommand, or SDK property number.

### 0x67, 0x68, and stop

`x7/l.java:87–115` names the Java arguments as tilt, roll, pan by assigning them to retained bean fields. Native dispatch reads native bean offsets 0x10, 0x08, 0x0C and passes them to the speed builder in pan, tilt, roll order. `SpecValueMultiAxialValue<int>::describe()` at 0x20cf44 corroborates these offsets. See [speed dispatch](tools/speed-dispatch.txt) and [packet builders](tools/motion-disassembly.txt).

Payload offsets 0–1, 2–3, and 4–5 are pan, tilt, and roll signed BE16. The packet builder accepts shorts without a physical-unit conversion. Consequently raw 50 is not established as 50 degrees/second. The ±50 controller limit is a project test limit, not a discovered firmware limit.

Zero on all axes is intentional application behavior. `com/hohem/moudle/camera/t.java:217` and `g.java:150` call `B(0,0,0)`. Native panorama `speedRun` constructs all-zero 0x67 at 0x188fac–0x188fe0. Zero cancels this velocity request; it is not yet established as a universal cancel for 0x6C or 0x91 playback.

The speed builder also sets fields in its host-side `LinkBuffer` object, including values 0x6400, 0xff98, and 0xff91 for selected opcodes at 0x151b78–0x151bd0. These are **not additional wire payload fields**. Their queue/response bookkeeping meaning must not be confused with motion parameters.

### 0x6E normalized joystick

`LinkPid.java:34` names p223 `JOYSTICK_CONTROL`; `x7/l.java:313–325` packages three floats. `com/hohem/remote/remoteactivity/RemoteActivity.java:1108–1128` sends joystick and roll-slider inputs through this method.

Native `exp_rocker_ctrl` produces the following for inputs within [-1,1]:

```
wire pan  = trunc(-500 * normalized_pan)
wire tilt = trunc(+500 * normalized_tilt)
wire roll = trunc(-500 * normalized_roll)
```

Source instructions are 0x1d3450–0x1d35a0. The function's out-of-range tilt/roll branches appear to store into the pan temporary, rather than their respective temporaries. This is a static implementation observation, not an explanation for the current in-range tests. A custom implementation should validate every axis independently.

The older public wrappers independently support this interpretation: `setRemoteRockerControl(float,float)` at 0x1252b8 explicitly clamps its two inputs to ±1, multiplies the first by -500 and the second by +500, then calls opcode 0x6E; `setRemoteControlRoll(float)` at 0x1253f8 clamps and scales roll by -500. See [remote wrapper disassembly](tools/remote-control-disassembly.txt).

The official Android remote UI explicitly sends **five all-zero 0x6E writes on release**. `ii/a.java:61–64` loops five times calling `x7/l.v(0,0,0)`. Joystick release in `com/hohemtech/hohempro/baselib/utils/a0.java:805–814` cancels its timer then calls this helper; start at163–170 schedules a100ms timer, and update at959–964 sets the inputs. Roll-slider release in `cg/l.java:140–151` uses the same stop helper. This establishes intended stop semantics more strongly than merely observing that zero maps to center. X3 SE hardware acceptance remains untested in this static investigation.

### 0x6C position and speed

| Payload offset | Width | Field |
|---|---:|---|
| 0 | 2 | signed BE16 pan angle |
| 2 | 3 | BE24 pan speed parameter |
| 5 | 2 | signed BE16 tilt angle |
| 7 | 3 | BE24 tilt speed parameter |
| 10 | 1 | pan enable |
| 11 | 1 | tilt enable |

Java panorama uses `trunc(degrees / 360 * 32767)`. Speed is clamped to 0–8,388,607, and presets use 100,000. Native `setGimbalRotationAngle` at 0x125c7c validates angles against ±360 and the same 23-bit speed range. That encoding range is not a mechanical range.

The Android panorama sequence -60,+30,+30,+30,+30 matches recorded X3 SE packets, strongly supporting relative increments. No absolute/relative flag was found. `SpecValueAngleControl.java:8–28` has roll fields, and the native function signature accepts roll arguments, but 0x6C does not serialize them. Do not expose roll position using this layout.

Physical speed units, acceleration profile, and interruption behavior remain unknown. Sources and capture comparisons are detailed in [APK-RESEARCH.md](docs/history/APK-RESEARCH.md).

### 0x91 timelapse

The Android builder exposes a second route to positions, separate from 0x6C. [Disassembly](tools/timelapse-builders-disassembly.txt) gives this inventory:

| Native function | Address | Payload prefix |
|---|---|---|
| `cmd_timelapse_enter` | 0x152078 | 63 |
| `cmd_timelapse_add_point(int)` | 0x15213c | index,00,00,index,00; capture current point |
| `cmd_timelapse_add_point(int,double,double,double)` | 0x152234 | 6E for two axes; additional 6F packet for the remaining axis |
| `cmd_timelapse_preview_point(int)` | 0x1525c8 | 62 |
| `cmd_timelapse_stop_preview` | 0x1526a4 | 66 |
| `cmd_timelapse_remove_last_point` | 0x152768 | 64 |
| `cmd_timelapse_move_start_point(bool,int)` | 0x152838 | 65 |
| `cmd_timelapse_start` | 0x152928 | 67 |
| `cmd_timelapse_stop` | 0x1529f4 | 66 01 |

`move_start_point` builds five payload bytes `65 previewFlag 00 00 timeLowByte`, at 0x152890–0x1528bc. `SpecValueTimelapseMoveToStartOption.java` names the inputs `isPreview` and `time`, and the Java callers establish minutes, as detailed in the follow-up below.

The explicit-angle add-point overload divides supplied doubles by 2 and truncates them into byte fields at 0x1522bc–0x1522dc and 0x1523b8–0x1523cc. This is not the 0x6C signed-BE16 angle format. The Java bean `SpecValueTimelapseAddOption.java:8–13` names anglePan, angleRoll, angleTilt, and index. The higher-level SDK can also record current positions by index and preview them. This is a promising route to stored-position playback, but a native function named angle or point does not prove global absolute orientation, units, or behavior across recenter/power cycles.

## Cadence and model applicability

The Android app registers X3 SE in `com/hohem/app/JoyApp.java:159`; `vj/n.java:742–743` maps Java model22 to its name. `vj/n.java:869–883` includes22 in feature family `s()`. `MomentPlayView.java:1207–1227` routes that family through `com/hohem/moudle/camera/c` for Fantastic Rotation.

That branch sets roll±280, pan/tilt0 in `cg/f.java:196–235`, sends using `x7/l.B` through `cg/j.java:62–77`, and schedules at100ms after an initial60ms in `uf/m.java:62–65`. Completion/cancel zeros all axes in `camera/c.java:57–69`. This establishes the Android X3 SE application's intended 0x67 cadence, not physical support for every axis under every firmware.

Separately, native panorama's `speedRun` at0x188f54–0x188f9c calls write, constructs a60ms duration, sleeps, and adds60 to its step elapsed counter. It sends one explicit zero at each step's end. This supports the60ms spacing observed in official Mac Panoramic Video, but Android and Mac app internals need not be identical.

`isSupportSpeedControlV2` at0x178904 returns false for native product IDs0x1000,1001,1002,2000,2001,3000,4000,4001,4002,5000. For1003,1004,2002,2004,2005 it compares BLE and gimbal version strings. Other products reach a true fallback. The exact X3 SE native product mapping was not resolved. The predicate's two callsites were resolved: `LinkTrack::update` at0x19e600 and `blink::spec::TrackBuffer` at0x1daba4. A true result selects `cmd_speed_ctrl_track(short,short,int,int)` and opcode0x60; false selects `cmd_speed_ctrl_track(int,int)` and opcode0x64. **This is a tracking-format capability, not a67-versus68 selector.** See [capability disassembly](tools/speed-capability-disassembly.txt) and [tracking selection](tools/tracking-v2-selection-disassembly.txt).

No device watchdog interval was recovered. The controller's browser heartbeat timeout is our own safety mechanism. A firmware timeout must be measured separately, without confusing dropped tracking with motion stopping.

## Settings and initialization

Mode and speed settings are separate from per-frame velocity. Several packet builders read cached settings and preserve other fields, so writing a guessed mode byte can silently overwrite a neighboring setting.

| Setting family | Evidence and encoding | Applicability |
|---|---|---|
| Work mode | `WORK_MODE` p100; `x7/l.F:131–137`; native `cmd_set_gimbal_work_mode`0x152c60 calls shared builder0x15305c | Traced shared SDK; model-specific enum translation required |
| Mode/follow/rocker combined | Shared builder emits0x7C with four payload bytes: zero, first argument, second argument, third argument. Work-mode setter transforms its enum and reads cached rocker/follow values | Do not construct from one field alone |
| Follow speed | p105; native0x153144 uses0x7C combined builder | Separate from velocity setpoint |
| Triaxial follow speed | p102/103/104; native0x1534e0 clamps three arguments to1–5;0x9A payload `08 arg0 arg1 arg2 00 00` | Candidate; axis order must be traced through callers before writes |
| New custom follow speed | p107 bean has tilt,roll,pan,mode,isCustom; native0x153760 emits0x9A twelve bytes beginning `0D 01 arg2 arg0 arg1 ((arg3 | arg4<<1)&3)` followed by zeros | Candidate, no acceleration field identified |
| Motor response | p130–134, settings UI sends axis values at `HohemSettingsView.java:307–313`; native names `cmd_set_motor_force` | Motor tuning, not a proven easing parameter; leave unchanged during motion diagnosis |
| Inception speed/time | p155/p156;0xC1 `04 speedPlus20 timeLowByte` then five zeros; speed1–100, fallback30 | Shared SDK traced; live setting capture needed |
| Gimbal limit | p190; native0x157898 emits0x9A twelve-byte payload `0B valueLowByte` plus ten zeros | Meaning of value and X3 support unresolved |
| Joystick speed/reverse | p110/p111/p112/p113; names LR/UD reverse and speed | Separate saved settings; no proof they affect0x67 |
| Sensor sensitivity/speed/enable | p170–180; many native setters | Sensor-control subsystem, not proof of acceleration control |

Sources: `com/example/bean/LinkPid.java`; [mode builders](tools/mode-config-disassembly.txt); [follow builders](tools/follow-config-disassembly.txt); [limit builder](tools/limit-config-disassembly.txt); [APK-RESEARCH.md](docs/history/APK-RESEARCH.md) for inception decoding.

The SDK additionally exports setting left/right angle limits, enabling them, and moving to either limit at0x125e2c,0x125eb0,0x125f34,0x125fd8,0x12605c. These are untraced candidates, and their presence does not establish that this model has user-configurable limits. No mechanical pan/tilt/roll range was derived here. Do not drive the hardware to a hard stop to discover it.

No special initialization payload is required by the observed 0x67 serializer. That is only a statement about serialization: device mode, connection setup, or prior app state could still affect firmware behavior. A capture from fresh connection through the first motion is the evidence needed to separate them.

## What remains unproven

No firmware source was available. This investigation cannot exhaustively describe how the gimbal interprets every command. In particular:

- Raw velocity to degrees/second conversion, low-speed deadband, and behavior under load.
- Whether67,68,6E differ in follow-mode interaction, velocity scaling, persistence, or interruption.
- Absolute vs relative position frames outside the strongly supported6C panorama increments.
- Native firmware acceleration, easing, jerk limits, and parameter units.
- Device timeout after command loss, and whether disconnection itself stops movement.
- Mechanical ranges and whether reported limits are configured values or hardware boundaries.

A host can generate easing by varying validated velocity setpoints over time, but that remains an implementation proposal. Camera or device feedback should measure the resulting trajectory before presenting it as calibrated motion.

The highest-value next comparisons keep the current±50 raw limit and change one variable: actual write interval, then opcode67 versus6E, then known work mode. Record zero-command times separately from camera motion. A repeatable plateau with continued commands does not itself prove a Bluetooth timeout, and a small return afterzero does not establish a reverse command was sent.

## Follow-up: position interruption, 0x68 scale, and timelapse units

### A bounded 0x6C experiment

A one-degree pan step encodes as signed91, which represents approximately0.9998 degrees under the recovered scale. Keeping the previously captured100,000 speed fields and disabled tilt yields these candidate frames:

```
+1 degree: aa551200006c005b0186a000000186a0010028ff
-1 degree: aa551200006cffa50186a000000186a0010071ff
```

These are calculated packets, not a record of a hardware test. Their framing and checksum were computed locally from the recovered format. A small angle bounds requested displacement;100,000 is a familiar captured parameter, not a known slow speed. Zero speed and zero angle must not be assumed to interrupt an outstanding position trajectory.

The native angle-panorama interruption path is now traced. `LinkPanorama::stop` at0x18bf50 sets a cancellation flag, cancels delayed tasks, and calls `next`. For angle-capable products, `next` at0x18b930 checks that cancellation flag and reaches `cmd_centering` at0x18b978. Thus the official cancellation path requests recentering, with potentially more displacement than the original small step. It does not provide a stationary emergency stop. Sources: [stop path](tools/panorama-stop-disassembly.txt), [next path](tools/panorama-next-disassembly.txt).

Java panorama preparation checks work mode3 and temporarily sets mode0 at `qf/a.java:179–187`; its queue does the same at114–121 and restores3 at164–166. Cleanup can restore3 at286–288. This is evidence of mode handling in an application sequence, not proof that all position or velocity commands require mode0. X3 SE specifically joins the0x6C sequence at `qf/a.java:152–158`.

### 0x67 and 0x68 have different intended scales on some models

The Android Smart Motion Time Lapse path for Java model IDs66 and68 contains numeric speed formulas:

- Initial positioning uses0x67 and `raw = -int((angleDegrees / durationSeconds) / 0.05)`, at `MomentPlayView.java:752–790`.
- After the countdown it changes the timer selector to1, hence0x68, and uses `raw = -int((angleDegrees / durationSeconds) / 0.012)`, at `com/hohem/moudle/camera/b.java:101–123`.
- `cg/j.java:62–77` dispatches selector0 to67 and selector1 to68. Both use the100ms timer from `uf/m.java:62–65`.

This is direct evidence that the app intends different velocity scales for67 and68 in this branch:0.05 and0.012 degrees/second per raw unit. The model gate is `com/hohemtech/hohempro/baselib/utils/x.java:400–409`, which accepts only Java66/68. **It is not a calibration for X3 SE22.** The X3 SE must be measured independently.

The older0x68 path also contains duration-dependent speed tables: `camera/b.java:140–222` selects values for90/120/180 degree sweeps over60/300/900/1800 seconds, then sends message2003. `camera/q.java:25–64` first positions with another2003 command, and `camera/r.java:44–51` sends2003 withzero to stop. `camera/t.java:516–518` maps2003 to0x68. These reinforce intended speed semantics, but do not define firmware interpretation for every model.

No special enable packet or work-mode change was found inside the67/68 property serializers. The Android application can still send setup outside them. The different model gates and version checks in `MomentPlayView.java:726–1070` make broad extrapolation unsafe. The apparent repeated five-degree excursion in the current X3 SE tests remains unexplained by this static evidence.

### 0x91 time is minutes in the app

`TimelapseTemplateView.java:351–355` and410–416 send `DurationCenteredEntity.getMin()` to `x7/l.q`. The entity defines minutes as `duration / 60` and seconds as `duration % 60` at28–33. Native `cmd_timelapse_move_start_point` places that minute count in the final byte of `65 previewFlag 00 00 minutes`.

`MomentPlayView.java:864–875` independently divides its selected recording duration by60 when creating the same payload. This is the selected timelapse playback duration supplied while moving to the start point, not evidence that moving to the start itself takes that many minutes. The native builder keeps only the low byte. Do not expose arbitrary multi-hour values without validating range and behavior.

### Exact native point fields

Native `SpecValueTimelapseAddOption::describe` at0x1ffe2c labels object offsets0x10 as tilt,0x18 as roll, and0x20 as pan. The literal labels are at ELF addresses0xaac4b,0xa51b8,0xa4040. `exp_timelapse_add` at0x1d4354–0x1d4368 passes index, tilt, pan, roll to `cmd_timelapse_add_point(int,double,double,double)`.

The resulting five-byte payloads under opcode0x91 are:

```
Explicit point: 6E byte(trunc(tilt/2)) byte(trunc(pan/2)) indexLowByte 00
Roll extension: 6F byte(trunc(roll/2)) 00 indexLowByte 00
Capture current point: indexLowByte 00 00 indexLowByte 00
Preview point: 62 ...
```

Sources: [point dispatcher](tools/timelapse-add-dispatch.txt), [field labels](tools/timelapse-add-fields.txt), [builders](tools/timelapse-builders-disassembly.txt), especially0x152198–0x1521ac,0x1522b4–0x1522f4,0x1523b4–0x1523e4. The explicit builder returns a collection of packets and conditionally adds the roll packet, so blindly sending a roll extension to every model is not justified.

The field names identify angles; the native serializer divides by2. The older Java `q1/o.java:54–57` directly emits `6E tilt pan index 00` without that division, and some decompiled preset branches have contradictory conditions. Therefore byte units and axis interpretation should be checked against the live X3 SE capture before building an absolute-position API. Stored-point preview supports revisiting a device-local point, but persistent global headings across recenter or power cycles are still unproven.

## Follow-up: X3 SE work modes and preserving settings

X3 SE mode labels are now traced directly to model-specific image arrays in `q6/l.java:135–152` for native model4100 and at194–210 for Java model22:

| Raw mode | X3 SE app label |
|---|---|
| 0 | Pan Follow |
| 1 | Pan and Tilt Follow |
| 2 | All Lock |
| 3 | POV |

`workModeTransform` at0x177774 leaves native X3 SE0x1004 unchanged. Its0/1 swap applies to older IDs1000,1001,1002,2000,2001; product3000 has another mapping. Thus the mode2 observed in the current X3 SE status is All Lock. See [mode conversion](tools/work-mode-transform-disassembly.txt).

The native work-mode setter reads the cached left/right rocker selection and follow-speed mode, converts follow-speed back to its wire index, and constructs opcode0x7C with payload:

```
00 rockerLeftRightSelection requestedRawMode followSpeedModeIndex
```

The first byte is explicitly zero in the native shared builder at0x1530bc. `parseFrame57` reads payload13, compares it to1, and stores the boolean at context0x158, at0x196a3c–0x196a50. `exportRockerCtrlLRValue` at0x20a2dc reads this same context byte. Work-mode setting preserves it via0x152ca8. Follow-speed wire index is status57 payload15; parser0x196d80–0x196db4 maps that index through the supported-mode array, and setter helper0x152f80 maps the cached enum back to its index. Reusing the unchanged raw index preserves the setting without inventing an enum value.

For the recorded57 payload `00050003000101000403020100000201`, payload13=0, mode=2, follow index=1. The corresponding calculated reversible packets are:

```
Set Pan Follow, preserve rocker/follow: aa550a00007c0000000187ff
Restore All Lock, preserve rocker/follow: aa550a00007c0000020189ff
```

These examples only apply while fresh status still has rocker0 and follow index1. Construct from a fresh57 response, retain the whole original payload, then query57 after changing mode and after restoring it. Only payload14 should change. The joystick pan/tilt direction and speed fields at57 payload0–3 are separate configuration values; this0x7C builder does not serialize or change them. The expected preservation should still be checked on-device. A mode change can affect how the stabilizer follows the handle, even without an explicit motion setpoint.

### Torque telemetry, not generic axis state

The three84 bytes at payload12,13,14 are consumed as result keys10,11,12 by the explicitly named `exportGimbalMotorTorque` at0x209e90. It passes them to `SpecValueMultiAxialValue<int>` constructor0x209fb8, which places the values at offsets8,C,10: tilt,roll,pan. This establishes the labels **tilt torque raw, roll torque raw, pan torque raw**. See [export and constructor](tools/torque-export-disassembly.txt).

Their scale and saturation threshold remain unknown. A high or flat raw value cannot yet be labeled overload. The separately named `ContextGetAxisState` reads context170/174/178, whereas these torque values occupy200/204/208; the similarly named getter is not evidence for labeling84 payload12–14 as state enums. Correlation between pan torque, measured motion, and the explicit overload byte is the next useful diagnostic.


## Subsequent live verification

See [INVESTIGATION-2026-10-26.md](docs/history/INVESTIGATION-2026-10-26.md) for the later hardware tests.6E moved both ways but shared the All Lock plateau;68+50 produced no clear motion;6Cnominal±1degree probes had asymmetric settling.7Cmode0 and restoration2 were verified with complete57settings comparison. Pan Follow sustained six-second pan motion, while All Lock plateaued. A sin²host velocity envelope was tested. Earlier candidate labels in this static-analysis document describe the evidence available at the time; the investigation and PROTOCOL.md give the consolidated live status.
