# Hohem Joy Android movement protocol research

Investigated 2026-10-26. Static analysis only; the APK was neither installed nor executed, and no new movement commands were sent to the gimbal.

## Result

The panorama command already captured from the X3 SE contains **separate pan and tilt speed fields**. It is more capable than a position-only command. The bundled native SDK also implements continuous axis speed control. Neither the physical speed units nor X3 SE acceptance of the continuous-speed commands has been established. No acceleration or easing parameter was identified in the investigated movement path.

A significant correction: the native SDK names opcode **0x47 “centering.”** Its appearance when cancelling a panorama does not establish it as a general stop command.

## Artifact and method

Hohem's [official apps article](https://hohemtech.zendesk.com/hc/en-001/articles/37222820898461-Hohem-apps) links the [Android APK](https://storage.gimbalengine.com/app/joy/hohemjoy_2.00.01.apk) and lists iSteady X3 SE among supported Joy models. Downloaded as `vendor/apk/hohemjoy_2.00.01.apk` (about 489 MB), SHA-256:

`246988cb0c973bbf57ff834c818a3200382147945c3c80e56082cac81a8e3ef5`

The decoded manifest confirms versionName 2.00.01 and versionCode 886 (see follow-up below). Six DEX files were decompiled with [official JADX 1.5.6](https://github.com/skylot/jadx/releases/tag/v1.5.6). JADX processed 12,404 classes and reported 213 errors, so this is not a claim of complete source recovery. Useful movement routines decompiled successfully. Native ARM64 library symbols and instructions were inspected with Apple's LLVM objdump. `vendor/` and `tools/` are ignored in Git.

Local evidence:

- Decompiled Java: `vendor/decompiled/sources/`
- Native SDK: `vendor/native/lib/arm64-v8a/libblink.so`
- JNI bridge: `vendor/native/lib/arm64-v8a/libhohemlinklib.so`
- Initial motion disassembly: `tools/motion-disassembly.txt`
- JADX log: `tools/jadx.log`

Line references below are relative to the decompiled sources directory. Native addresses are ELF virtual addresses in this exact APK's ARM64 `libblink.so`, not runtime addresses.

## 0x6C: two angles, two speeds, two enables

`qf/a.java:196–263` builds panorama steps. At lines 242–253 it converts angles and constructs opcode 108 (0x6C). The twelve payload bytes are:

| Payload offset | Width | Meaning | Confidence |
|---|---:|---|---|
| 0 | 2 | Pan angle, signed big-endian | High |
| 2 | 3 | Pan speed, big-endian integer | High for role; units unknown |
| 5 | 2 | Tilt angle, signed big-endian | High |
| 7 | 3 | Tilt speed, big-endian integer | High for role; units unknown |
| 10 | 1 | Pan enable | High |
| 11 | 1 | Tilt enable | High |

Angle conversion is `trunc(degrees / 360 * 32767)`, then stored as signed 16-bit. Speed values in the Java panorama builder are clamped to 0 through 8,388,607. Both active axes use **100,000 = 0x0186A0** in its presets. In this builder the enable bytes are 1 when the corresponding encoded angle is nonzero, otherwise 0.

The field labels are corroborated by `com/example/bean/SpecValueAngleControl.java:8–28`, whose retained names are pan, panSpeed, panEnable, tilt, tiltSpeed, tiltEnable, and corresponding roll fields. The native `blink::spec::getBuffer_angleCtrl` at **0x1d3b24** passes each angle/speed/enable triple into `HHLink::cmd_angle_ctrl` at **0x15191c**. That function writes the two angle fields, the two three-byte fields, and two enable bytes, using opcode 0x6C. Its signature accepts roll arguments too, but this packet builder does not serialize them. `HHLink::setGimbalRotationAngle` at **0x125c7c** separately validates angles against ±360 and speed-like inputs against the 23-bit range.

Physical speed units remain unknown. Do not label 100,000 as degrees/second, milliseconds, or microseconds. Static naming establishes speed intent, not the scale or firmware dynamics.

### Matches against the captures

The landscape branch of the Android presets explains the angle values and enable flags already observed on the X3 SE. This is not a claim that every byte matches: Android A120 supplies zero for disabled tilt speed, whereas the macOS/iOS capture retains 100,000 for that disabled axis. `qf/o.java:15` maps preset case 1 to A120.

| Preset step | Degrees | Encoded angle |
|---|---:|---:|
| 120° initial pan | -60 | EAAB |
| 120° subsequent pan | +30 | 0AAA |
| Grid initial pan | -45 | F001 |
| Grid forward pan | +45 | 0FFF |
| Grid row return pan | -90 | E001 |
| Grid initial tilt | +35 | 0C71 |
| Grid subsequent row tilt | -28 | F60C |

The 120° sequence is -60 followed by four +30 moves. Grid begins (-45,+35), then two (+45,0), then (-90,-28), followed by two (+45,0), and repeats that row pattern. This strongly supports **relative movement increments** rather than a series of absolute headings. The protocol frame itself has not yielded an explicit absolute/relative selector; retain that qualification until direct small-angle tests confirm it. Portrait presets have different increments.

Cross-check of all 17 transmitted 0x6C frames in `three-modes-att.csv` agrees with the signed angle conversion and axis enable interpretation; Clone Me additionally uses -30 followed by two +30 increments.

This is strong X3 SE evidence because it matches recorded on-device behavior, rather than merely finding an unused function in a shared SDK.

## Continuous speed control exists in the SDK

`x7/l.java:87–115` exposes two methods that populate pan, tilt, and roll integer values and submit properties `SPEED_CONTROL_67` and `SPEED_CONTROL_68`. Their SDK property identifiers are `p224` and `p225` (`com/example/bean/LinkPid.java:75–76`). These property IDs are not wire opcodes.

`com/hohem/moudle/camera/t.java:508–522` routes separate camera messages to roll, pan, and tilt speed calls. The same class at line 217 calls `B(0,0,0)` on a stop path; `com/hohem/moudle/camera/g.java:150` also sends all-zero axis speed values. These establish an intentional zero-velocity operation in the application. They do not establish that zero velocity cancels an outstanding 0x6C position move on every model.

Native `HHLink::cmd_speed_ctrl(unsigned char,short,short,short)` at **0x151abc** constructs a six-byte payload of three signed big-endian 16-bit arguments with the opcode supplied by its caller. It contains metadata handling for opcodes 0x64, 0x67, and 0x6E. The follow-up below resolves `p224`/`p225` dispatch and axis order.

Native `HHLink::cmd_speed_ctrl_track(int,int)` at **0x151c20** clamps two inputs to ±510 and invokes the speed builder with opcode **0x64** and a zero third axis. The overloaded tracking function at **0x151cdc** uses a different packed opcode 0x60 path. These tracking functions are evidence of live speed commands, not a recommendation to use those values or opcodes on the X3 SE without validation.

The library also exports `isSupportSpeedControlV2` at **0x178904** and per-model capability checks. The APK registers X3 SE explicitly (`com/hohem/app/JoyApp.java:159`); the follow-up below resolves its Java product mapping and Fantastic Rotation velocity path. The native capability check itself remains untraced. **Do not treat all capabilities of this multi-model SDK as confirmed X3 SE features.**

## 0x47 is recenter

Native `HHLink::cmd_centering()` at **0x151738** emits opcode **0x47**, with no payload. The Java SDK also names a `TO_CENTER` property (`com/example/bean/LinkPid.java`). This explains why cancellation may return the gimbal toward center or interrupt a previous move. It must not be advertised as an independently verified emergency stop.

## Inception Speed is a separate setting

`com/hohem/settings/HohemSettingsView.java:1638–1640` and `1701` send the slider value directly to property `p155`. `LinkPid.java:15,39` aliases this property as `CTR_LCP_ROTATION_SPEED` and `MOMENT_INCEPTION_SPEED`.

Native `HHLink::setGimbalInceptionSpeed(int)` at **0x124ff8** calls `cmd_set_gimbal_inception_speed_and_time(speed,-1)`. The latter at **0x155a74**:

- Accepts speed values 1–100; substitutes **30** for out-of-range input.
- Replaces time=-1 with the cached time setting.
- Constructs opcode **0xC1**, with eight payload bytes: `04`, `speed+20`, time's low byte, then five zero bytes.

The observed Mac UI default of 30 agrees with this native fallback. The scale is a setting value, with no verified degrees/second interpretation. This is distinct from the 24-bit per-axis speed parameters in 0x6C. A controlled slider change while capturing would verify that the current X3 SE/macOS app uses the same encoding.

## Acceleration, easing, and next experiments

No acceleration, jerk, duration, or easing field was identified in the 0x6C builder or the examined velocity builder. Android Material/UI easing resources are unrelated to gimbal motion and were excluded. This scoped negative result does not prove that firmware lacks additional motion controls.

A feasible path to custom easing is to send a timed stream of velocity setpoints whose magnitudes rise and fall along a curve. That is an engineering inference, conditional on confirming X3 SE support, command cadence, latency, watchdog behavior, and stopping semantics. It should not be implemented by blindly replaying many relative position commands.

Recommended next steps:

1. Capture a small official app motion or tracking action that generates a velocity opcode, identifying the model-specific path and axis order.
2. Capture Inception Speed at two known slider settings and restore the original value, separating that mode setting from generic motion speed.
3. After defining a verified stop path, test the same small 0x6C displacement at two modest speed values. Measure actual duration and final angle to learn the speed scale and relative-position semantics.
4. Test short, low-magnitude velocity pulses with explicit zero commands, then disconnected-controller behavior and the maximum sustainable update cadence.
5. Only then implement host-generated acceleration/easing and compare measured movement to the requested curve.

No controller movement feature was enabled by this investigation. All packet details above should retain their stated confidence and unresolved units when carried into code or user-facing controls.

## Follow-up: exact velocity dispatch and X3 SE UI path

Further static tracing resolves the property dispatch and axis order:

| SDK property | Native dispatch | Wire opcode | Six-byte payload |
|---|---|---:|---|
| p224 | `blink::spec::exp_speed_ctrl_67`, 0x1d36fc | 0x67 | pan BE16, tilt BE16, roll BE16 |
| p225 | `blink::spec::exp_speed_ctrl_68`, 0x1d3910 | 0x68 | pan BE16, tilt BE16, roll BE16 |

All three fields are signed. Both functions load native `SpecValueMultiAxialValue<int>` offsets 0x10, 0x8, 0xC in that order, then call `cmd_speed_ctrl`. Its `describe()` function at 0x20cf44 identifies offsets 0x8=tilt, 0xC=roll, 0x10=pan using literal labels at ELF addresses 0xaa6fa, 0xa3748, 0xaa700. Thus this is a traced mapping, not a guess from parameter order. The p224 string is at 0xa51a2. Disassembly is saved in `tools/speed-dispatch.txt`. Six zero payload bytes encode zero on all axes for either opcode.

### Where official UI sends it

The Android app's **Moment** template carousel includes **Fantastic Rotation** (`FANTASY_ROTATE`) and **Smart Motion Time Lapse** (`MOBILE_DELAY`). Labels are resolved from `vendor/resources/resources/res/values/arrays.xml:215` and the matching `HH_Moment_DreamSpin_Title` / `HH_Moment_Timelapse_Title` entries in `values/strings.xml`. `CameraActivityKt.java:1922` adds Moment after Slow Motion in the ordinary camera mode list, and lines 8420–8423 populate the carousel. This does not prove identical menu placement in the macOS/iOS app.

The Java model mapping is now resolved: `vj/n.java:742–743` identifies **22 as iSteady X3 SE**, matching `JoyApp.java:159`. `vj/n.java:869–883` returns true for that model in its `s()` feature family. Therefore X3 SE takes the newer Fantastic Rotation branch in `MomentPlayView.java:1207–1227`, constructing `com.hohem.moudle.camera.c`.

That branch's timer (`cg/f.java:196–235`) sets roll velocity to preset positive/negative 280, with tilt and pan zero. `uf/m.java:62–65` runs its sender at **100 ms intervals** after a 60 ms initial delay. `cg/j.java:62–77` sends those values through `x7/l.B` when its selector is zero, therefore **0x67**, not the legacy message path. `com/hohem/moudle/camera/c.java:57–69` sets all three axes to zero on completion/cancel. This is model-specific static evidence of X3 SE velocity control, but acceptance and measured physical motion still require a live capture/test. The ±280 preset should not be treated as a calibrated gentle speed.

The older Fantastic Rotation branch uses camera handler messages 2001 (roll) or 2002 (pan), with 2100 for zero speed. Smart Motion Time Lapse uses message 2003 (pan via p225/0x68); cancellation also sends 2003 with zero (`MomentPlayView.java:533–535`, `camera/k.java:31–33`). No UI sender for message 2004 was established. Its handler exists and maps to tilt through p224.

The APK resources were additionally decoded without executing the app. The manifest now independently confirms package **com.hohem.hohemjoy**, version **2.00.01**, versionCode **886**.
