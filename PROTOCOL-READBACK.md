# X3 SE readback protocol investigation

Investigated 2026-10-26 against Hohem Joy Android 2.00.01 build 886, SHA-256 `246988cb0c973bbf57ff834c818a3200382147945c3c80e56082cac81a8e3ef5`. This investigation used the vendor APK already downloaded for [APK-RESEARCH.md](docs/history/APK-RESEARCH.md), without executing it or sending hardware commands.

The most useful finding is a traced, model-applicable telemetry query, **0x84**. Its reply can contain gyro and encoder angles, battery, charging, sleep, overload, remote state, and work mode. Live queries later in this investigation confirmed responses; see the validation section below. Discovery of an SDK parser is not proof that every firmware sends every field.

## Sources and reproduction

All native addresses below are ELF virtual addresses in `vendor/native/lib/arm64-v8a/libblink.so`. Java references are relative to `vendor/decompiled/sources/`. The source is Hohem's shipped implementation, not a public specification. Use `xcrun llvm-objdump -d --demangle --start-address=... --stop-address=...` to reproduce the instruction traces.

Saved bounded evidence:

- `tools/readback84-disassembly.txt`, full `HHLink::parseFrame84`, 0x198e38.
- `tools/readback57-disassembly.txt`, full `HHLink::parseFrame57`, 0x1967a0.
- `tools/readback-evidence.txt`, query builders, device resolution, version predicates, response parsers, and battery exports.

These vendor/tool paths are ignored by Git. This document records the offsets and behavior needed to reproduce the findings from the APK.

## X3 SE identity and applicability

There are two different model enumerations. Java uses model 22 for X3 SE, established by `com/hohem/app/JoyApp.java:159` and `vj/n.java:742-743`. The native SDK uses **product 0x1004, series 1**.

The native table starts at virtual 0x2532cc. `HHLink::Device_GetDevice`, 0x173c98, iterates 92-byte records, compares the advertised prefix at record+0x34, and copies the matched record. The X3 SE record starts at virtual 0x253608, file offset 0x24b608. Its first words are `04 10 00 00`, `01 00 00 00`, `02 00 00 00`; its strings include `iSteady X3 SE`, `SX3S`, `isx03s`. `HHLink::connect`, instructions 0x123470-0x123498, loads the first two words into `ContextSetProductType` and `ContextSetProductSeries`. Those setters store context+0xd4 and +0xd8 respectively.

This matters because `parseFrame84` branches on these exact context fields. X3 SE reaches the series 1 branch at 0x19952c, rather than the product-specific 0x4002/0x4003/0x4004/0x5000/0x5001/0x5002 branch or single-axis series 5 branch.

## Traced read-only requests

Each full frame below has metadata byte 0, no payload, and the checksum already used by the project. These are candidates for a controller's explicit query whitelist. They are not instructions to probe arbitrary opcodes.

| Request | Full frame | Builder | Applicability and response |
|---|---|---|---|
| Running state | `aa55060000848aff` | `cmd_get_gimbal_running_state`, 0x1577c0 | X3 SE response layout traced below; live acceptance still to validate |
| Charge and status | `aa55060000494fff` | `cmd_queryChargeAndGimbalStatus`, 0x151058 | Shared SDK; four-byte response parser includes battery voltage-derived fraction |
| BLE firmware version, legacy form | `aa55060000343aff` | `cmd_queryBleFirmwareVersion`, 0x150cbc | Shared SDK; 0x34 has multiple version formats |
| Gimbal firmware version | `aa55060000353bff` | `cmd_queryGimbalFirmwareVersion`, 0x15110c | Parser copies eight payload bytes as version text |
| Activation/settings status | `aa55060000575dff` | `cmd_queryActivationFlag`, 0x151468 | Already exercised on X3 SE in project captures; also returns joystick/settings/work-mode fields |
| Follow parameters | `aa55060000565cff` | `cmd_queryFollowParameter`, 0x151684 | Shared SDK; parser56 only saves raw payload and clears a status byte; it does not delegate to parser57 |

0x34 also has traced one-byte selector variants. `cmd_queryBleFirmwareVersion_v2`, 0x150e2c, sends payload `01`; combined BLE/follow-focus v2 at 0x150d70 sends `00`; follow-focus v2 at 0x150ee0 sends `02`; v3 at 0x150f9c passes its caller's selector. No need to guess selectors. The no-payload version query is the simplest candidate, but firmware may prefer a newer variant.

The request builders allocate length6, set metadata0, set the listed opcode and attach zero payload bytes. All use the same packet construction helpers at 0x1509f4, 0x150aa8, 0x150af0 and 0x150b38. The running-state builder also sets local LinkBuffer scheduling fields to 1, 0, and 200 at object offsets0x1c,0x24,0x20. Those are not extra wire payload or a firmware stream-rate setting.

## 0x84 running-state response

`parsePayload`, 0x194fb4, defines payload as frame+6 and length as frame length minus8. The offsets below are **payload offsets**, not absolute frame offsets. Validate frame/checksum/length before decoding. A client should represent absent values as unknown rather than reading beyond a short response or retaining stale values without timestamps.

| Payload offset | Bytes | Interpretation for X3 SE | Evidence |
|---|---:|---|---|
| 0 | 2 | Gyro tilt, signed BE16 /10 | 0x19952c-0x199558; getter 0x15bcd4 |
| 2 | 2 | Gyro roll, signed BE16 /10 | 0x19955c-0x19957c; getter 0x15bcec |
| 4 | 2 | Gyro pan, signed BE16 /10 | 0x199580-0x1995a0; getter 0x15bcbc |
| 6 | 2 | Encoder tilt, signed BE16 /10 | 0x19969c onward; getter 0x15bd1c |
| 8 | 2 | Encoder roll, signed BE16 /10 | Same series branch; getter 0x15bd34 |
| 10 | 2 | Encoder pan, signed BE16 /10 | Same series branch; getter 0x15bd04 |
| 12 | 1 | Tilt motor torque raw | Stored context0x200 and result key10; exportGimbalMotorTorque0x209e90 |
| 13 | 1 | Roll motor torque raw | Stored context0x204 and result key11 |
| 14 | 1 | Pan motor torque raw | Stored context0x208 and result key12 |
| 15 | 1 | Orientation-related decimal packed value | Tens digit stored context0x20c; units digit times90 stored context0x218; exact labels pending |
| 16 | 1 | Raw work mode | 0x199c10 onward; passed through model-dependent custom-work-mode logic and `workModeTransform` |
| 17 | 2 | Battery voltage, unsigned BE16 /1000 | 0x1999a4-0x1999d4, then conversion to estimated charge fraction |
| 19 | 1 | Total display battery cells/bars, raw | Extended branch 0x199a18, context0x220; Java interpretation below |
| 20 | 1 | Low7 current battery display cells; high bit charging | 0x199a24-0x199a54; export uses low nibble of current cells |
| 21 | 1 | Sleep state raw | 0x199a58-0x199a6c; getter 0x15bdbc |
| 22 | 1 | Overload state raw | 0x199a70-0x199a84; getter 0x15bdd4 |
| 23 | 1 | High bit remote state | 0x199a88-0x199aa0; getter 0x15bdec |

The SDK enters the extended battery/sleep/overload/remote block only when total frame length is at least36. Preserve that threshold in a faithful decoder even though the explicitly read fields end earlier. Do not invent meaning for the remaining bytes.

Angle labels are established from named getters and their shared context offsets: gyro tilt0x1d0, roll0x1d8, pan0x1e0; encoder tilt0x1e8, roll0x1f0, pan0x1f8. The generic `ContextGetGimbalAngle` at 0x15bc70 returns **gyro tilt, gyro roll, encoder pan**, which is a significant distinction. A generic three-angle UI could otherwise mix sensors invisibly. Keep all six measurements separately named.

The scale /10 is certain in the instructions; interpreting it as tenths of a degree is strongly supported by the angle API names but still should be checked against the camera. No global reference direction, wrap range, encoder zero, homing permanence, world heading, or multi-turn accumulation is established. Gyro pan may drift; the SDK's choice of encoder pan in the generic getter is a reason to compare both.

There is an apparent vendor inconsistency: the series1/2/3 branch stores signed gyro values in the context, but builds some result-event gyro values from `ldrh; rev16; scvtf` without sign extension at 0x1995a4 onward. Follow the signed cache interpretation and validate negatives on hardware. Blindly copying the event branch would turn a small negative reading into a huge positive angle.

### Battery interpretation

The battery fraction is not a literal percentage byte. For native product0x1004 the conversion helper at0x19ae20 uses voltage bounds3.4 and3.9, returning `clamp((volts-3.4)/0.5, 0, 1)`. `exportGimbalPowerPercent`,0x20950c, exports that float from context0x21c.

`exportGimbalPowerCell`,0x2095ec, packs `total&15 | (current&15)<<4` from context0x220 and0x224. Java `vj/k.java:77-99,166-182` unpacks these as total/current cells, clamps current to total, and uses the fraction only when total is zero. These are UI battery bars, not a proven count of electrochemical cells or a seven-bit percent. `vj/k.java:245-280` identifies the properties p80, p81 and p82. `x7/l.java:266-274` requests those through service s8a1.

Charging is exported from context0x228, sleep0x22c, overload0x230, remote0x234. Apart from charging==1 in the Java battery reader, the full enum meanings are not established. Preserve raw values alongside any later labels.

## 0x57 settings status

The SDK builder's name is `cmd_queryActivationFlag`, but the reply parser handles much more than activation. In this project `aa55160000570005000300010100040302010000020184ff` has a16-byte payload.

Traced fields from `parseFrame57`,0x1967a0:

| Payload offset | Interpretation |
|---|---|
| 0 | Rocker/joystick pan direction, passed to named setter |
| 1 | Rocker/joystick pan speed, passed to named setter |
| 2 | Rocker/joystick tilt direction, passed to named setter |
| 3 | Rocker/joystick tilt speed, passed to named setter |
| 4 | Stored context0x12c; label not resolved here |
| 5 | Motor force setting with capability-dependent representation |
| 6 | Stored context0x130; label not resolved here |
| 7 | Boolean-like state, true for values≥2; exact label pending |
| 8..11 | Tested against exact sequence1,2,3,4 to set an activation-related flag |
| 12 | Not assigned by the examined parser |
| 13 | Left/right joystick selection flag, equality to1, context0x158; exportRockerCtrlLRValue0x20a2dc |
| 14 | Work mode, model-dependent conversion/custom-mode support |
| 15 | Follow-speed mode index, guarded by model capability and available mode array |

The motor force field splits into2-bit values+1 when custom force is supported, or follows other model-specific paths. Do not expose it as universal raw motor strength. A later trace should resolve the X3 SE motor-force predicates before interpreting this field.

This status packet does not contain live angles. Absolute frame byte20 is payload14, explaining the earlier observed work-mode changes there.

## Firmware, capabilities and response events

`parseFrame35`,0x195c20, copies exactly eight payload bytes, appends a NUL, and calls `ContextSetGimbalVersion`. Keep raw bytes and decode printable ASCII conservatively. `parseFrame34`,0x1955a0, has multiple model/version branches; the BLE legacy and V2 selector1 layouts are resolved in the live-validation section below. Other selectors remain unfinished. It must not be flattened into the 0x35 layout.

`isSupportAngleCtrl`,0x179114, returns true for native product0x1004. `isSupportSpeedControlV2`,0x178904, uses version checks for that product when both cached strings exist: lexicographic `strcmp(BLE, "1.000.032") >= 0` and `strcmp(gimbal, "6.006.88") >= 0`. Constants are at ELF0xa8156 and0xa97e1. Missing cached strings fall through to true. These predicates are app assumptions, not a handshake announcing firmware capabilities. Their permissive missing-version fallback is another reason to query and record versions first.

`parseFrame6C`,0x196130, maps the first two response payload bytes by equality to1. Neither1→result1, only first1→result2, only second1→result3, both1→result4. It publishes result key13, and `exportGimbalAngleCtrlState`,0x20bd08, exists. The exact semantic enum labels still need tracing; these bits must not yet be called target-reached or movement-finished. This provides a concrete next lead for observing position-move completion without a fixed sleep.

No acceleration, easing or trajectory-feedback field was found in these readback parsers. Existing motion research covers the distinct speed and angle command payloads. A telemetry stream could support host feedback and easing once its timing, angle conventions and dropouts are measured.

## Notification and polling behavior

The existing project has already established FFE1 writes and FFE2 notifications. These query replies arrive through that same protocol parser; a request must keep notifications enabled and handle fragmentation/coalescing through the project's frame decoder.

Static findings show a polling path rather than an identified telemetry subscription command. `cmd_get_gimbal_running_state` emits an empty0x84 packet; `blink::spec::getBuffer_getGimbalState`,0x1d06b0, uses that builder. The similarly named singular `getBuffer_getGimbalRunningState`,0x1cd6b4, instead calls charge/status0x49, so names alone are insufficient. Java `vj/k.java:105-135` subscribes to SDK property callbacks, which is an in-process subscription, not proof of a BLE streaming-enable packet.

No fully traced wire command enabling a continuous angle stream was found. Poll0x84 at a conservative cadence first, log request/response timestamps, and increase only after confirming response behavior. Commands should be serialized with the controller's BLE writer so telemetry requests do not distort measured velocity cadence. Distinguish explicit responses from unsolicited state notifications in logs whenever possible.

## Remaining work and limits

The highest-value next check is one stationary0x84 query, then compare gyro and encoder pan against small already-validated motion while logging overload/sleep. A changing overload value near the slowdown would support a load or travel-limit explanation; steady overload would not rule one out. The camera remains independent evidence when telemetry is missing or model assumptions prove wrong.

Further static work remains for complete0x34 variants, full0x57 capability branches, axis-state enums,0x6C result labels, remote-control0xCB and extended0xEF parsers, notification cadence and all SDK service property mappings. This document is a substantial traced readback map, not an exhaustive claim about the firmware or every command in the shared multi-model SDK. It does not recommend firmware update, calibration, reset, shutdown, arbitrary selectors, or unknown setting writes as protocol probes.

## Additional traced query builders

These payloads were traced from the named getter builders after the initial report. They are shared-SDK read candidates, with X3 SE acceptance and response layouts unverified. All use metadata0. Payload zeros are intentional. The packet length and selector distinguish these reads from writes sharing the same opcode. No command was executed by this investigation. Evidence is in `tools/read-query-builders.txt`.

| Query | Address | Opcode | Full frame |
|---|---|---|---|
| Follow speed | 0x153410 | 0x9a | `aa551200009a070000000000000000000000b3ff` |
| Custom follow speed | 0x153690 | 0x9a | `aa551200009a0d0000000000000000000000b9ff` |
| Triaxial motor force | 0x153ef0 | 0x9a | `aa550c00009a0c0000000000b2ff` |
| Accelerometer offset read | 0x154838 | 0x9a | `aa551200009a010000000000000000000000adff` |
| Encoder offset read | 0x154b9c | 0x9a | `aa551200009a030000000000000000000000afff` |
| Tone read | 0x155364 | 0x9a | `aa551200009a090000000000000000000000b5ff` |
| AB duration seconds | 0x155678 | 0xd2 | `aa55100000d203000000000000000000e5ff` |
| AB duration minutes | 0x15573c | 0xd2 | `aa55100000d201000000000000000000e3ff` |
| Inception speed and time | 0x1559bc | 0xc1 | `aa550e0000c10300000000000000d2ff` |
| Motion-control attributes | 0x155d18 | 0xc3 | `aa55100000c301000000000000000000d4ff` |

The boot-direction getter at0x155654 calls a setter-named helper with arguments5,2,2,2. Its wire semantics are not yet traced, so it is deliberately excluded from the query whitelist. Remaining named queries include product info0x53 at0x15151c, product date0x54 at0x1515d0, remote-control0xCB wrappers at0x1511c0/0x1512e0/0x151314/0x151348/0x15137c, AI software0x2A at0x1513b0 and AI direction0x2B at0x157a88. These remain inventory leads until their complete metadata/payload and target applicability are documented.

## Live validation relayed by the controller investigator

During the same investigation the parent controller session sent the traced queries and reported these responses. This section records that experiment separately from this agent's static work.

- 0x84 `aa552200008400490000061e0362007806cefd080300021d3e0383000080000000002fff`.
- Legacy0x34 `aa550c00003401000101030147ff`.
- V2 BLE0x34 `aa550d0000340101000101030149ff`, following exact request `aa5507000034013cff`.
- 0x35 `aa5516000035362e3031312e3336312e3130302e303056ff`.
- 0x49 `aa550a00004901011d3eb0ff`.

This confirms acceptance on the tested X3 SE. The0x35 parser's first eight bytes give firmware `6.011.36`; the next eight bytes are printable `1.100.00`, whose role is not established by this parser. Keep the trailing bytes rather than call them a particular board revision.

The complete0x34 BLE layouts are now traced: legacy format reads payload3,4,5; V2 selector1 reads payload4,5,6. Both format them with `%d.%03d.%03d`, constant at ELF0xa817c. These captures both decode to `1.003.001`. A decoder must check length and form explicitly: the six-byte legacy response cannot be passed to the seven-byte V2 decoder. `isSupportBleVersionV2`,0x177560, returns true for native product0x1004, and the app would normally choose that request. Evidence saved in `tools/readback34-disassembly.txt`.

The reported0x84 reading yields gyro tilt7.3, roll0, pan156.6; encoder tilt86.6, roll12, pan174.2. The parent later measured gyro pan97.7 after about80 seconds idle while encoder pan remained174.2. This is direct evidence against using the gyro-pan value alone as a stationary heading reference. Use encoder pan for motion comparisons and compare the camera independently; do not silently compensate or call the camera inaccurate because these sensors disagree.

Voltage decodes to7.486 from both0x84 and0x49. This conflicts with the shared SDK's3.4..3.9 normalization for product0x1004, which would saturate at1.0. Therefore the native normalized fraction is not a trustworthy calibrated battery percent for this unit. The same0x84 reports total3/current3 battery display bars, charging1, sleep0, overload0, remote flag1. Prefer the reported bars and raw voltage, and preserve the mismatch in diagnostics.

## Additional response decoders

`parseFrame9A`,0x197888, uses payload0 as subcommand. Evidence saved in `tools/readback9a-disassembly.txt`. These are static schemas until matched to a received response:

| Subcommand | Response fields |
|---|---|
| 1 | Accelerometer offsets from payload1,2,3, each `(unsigned byte-100)/20`; axis ordering not established here |
| 3 | Encoder offsets from payload1,2,3, same formula; axis ordering not established here |
| 7 | payload1 tilt follow-speed setting,2 pan setting,3 roll setting, all unsigned raw bytes |
| 9 | payload1 tone setting raw |
| 12 | payload1 tilt motor force,2 roll,3 pan; payload4 auto-self state; payload5 selected axis when state2 or error reason when state4 |
| 13 | payload1 pan,2 tilt,3 roll,4 mode,5 custom, all unsigned setting values |

The sub7 axis order is proven by `ContextGetTriaxialFollowSpeedValue`,0x15b930, and `exportTriaxialFollowSpeedValue`,0x20a3b8, which maps them to p102/p103/p104. Sub12 axis names are proven by getters0x15b994,0x15b9ac,0x15b9c4. These settings are not measured physical speed or torque.

`parseFrameD2`,0x197fec, treats payload0 selectors1/2 as minutes and stores payload1*60 in duration-seconds context0x1ac. Selectors3/4 decode unsigned BE16 at payload1..2 directly to seconds. `ContextGetABDurationSecond`,0x15bb78, reads that field.

`parseFrameC1`,0x1980f0, selectors3/4 copy payload1 to inception-speed context0x1b0 and payload2 to time context0x1b4. The parser does not subtract20 even though the write builder adds20 to speed. Keep the received speed raw until the export/UI conversion is traced or an official-app setting is compared. Selectors1/2 update another state field0x1b8.

`parseFrameC3`,0x198d04, decodes payload1 high/low nibbles to context0x238/0x23c, payload2/3 to0x240/0x244, payload4 low/high nibbles to0x248/0x24c, payload5 low/high to0x250/0x254, and payload6 low/high to0x258/0x25c. These are motion-control attributes, but field labels require the corresponding value-object/export mapping. They should remain raw in a controller until that mapping is complete.

The sub13 labels are proven by `exportNewCustomFollowSpeedValue`,0x20a570, and `SpecValueCustomFollowSpeedV2::describe`,0x200c34. The value object stores result keys33,34,35,36,37 at offsets8,12,16,20,24 and describes those fields as tilt,roll,pan,mode,custom.

The C3 labels are now traced through `ContextGetGimbalMotionAttribute`,0x15bbd8, `exportMotionAttributesValue`,0x20b3c0, and Java `com/example/bean/LinkPid.java:62-73`. Evidence is in `tools/readback-motionattrs-export.txt`:

| Field | SDK property | Meaning |
|---|---|---|
| payload1 high nibble | p170 | Sensor-control orientation |
| payload1 low nibble | p171 | Tilt sensitivity |
| payload2 | p172 | Roll sensitivity |
| payload3 | p173 | Pan sensitivity |
| payload4 low nibble | p174 | Tilt enabled |
| payload4 high nibble | p175 | Tilt sensor-control speed |
| payload5 low nibble | p176 | Roll enabled |
| payload5 high nibble | p177 | Roll sensor-control speed |
| payload6 low nibble | p178 | Pan enabled |
| payload6 high nibble | p179 | Pan sensor-control speed |
| payload7 | p181 | Unnamed extra property, raw |

This is the SDK's sensor-control settings family. It does not establish acceleration or easing fields for ordinary joystick commands. Units and enabled-value enums still need UI or firmware validation before writes.

## Correction and expanded live query results

The earlier statement that0x56 delegates to0x57 was incorrect. `parseFrame56`,0x196760, calls `parsePayload` through PLT0x23f620, clears context+0x2a, and returns0. It does not call parser57 or decode settings fields. The received0x56 frame `aa55160000560e3207090bffffff2e31000810ffffff38ff` must stay raw. Similar reply length is no evidence of similar fields. The named builder identifies it as follow parameters, but byte roles remain unknown.

The controller investigator reported these additional results, with1.5-second response windows:

| Query | Received payload or result | Interpretation |
|---|---|---|
| 9A selector1 | `016464640000000000000000` | Three accelerometer-offset values0 by traced conversion |
| 9A selector3 | `036464640000000000000000` | Three encoder-offset values0 by traced conversion |
| 9A selector9 | `090100000000000000000000` | Tone raw1 |
| C1 selector3 | `0332000000000000` | Inception speed raw50, time0 |
| 9A selectors7,13,12 | No reply within1.5seconds | Not demonstrated supported on this firmware; do not mark settings zero |
| D2 duration queries | No reply within1.5seconds | Not demonstrated supported |
| C3 motion attributes | No reply within1.5seconds | Not demonstrated supported |

A timeout establishes absence of a reply during that window, not permanent unsupported status. Avoid repeated background retries for these optional settings.

The movement investigator traced0x84 result keys10/11/12 to `exportGimbalMotorTorque`,0x209e90. Thus payload12..14 are the SDK's motor-torque fields, not axis-state fields. Preserve unsigned raw values and unknown units for now. `ContextGetAxisState`,0x15b5b4, instead reads context0x170/0x174/0x178. Torque sign, scale and saturation threshold need more evidence before using them as load percentages.

The gyro-pan drift is present in reported wire values, not introduced by host integration: the0x84 parser directly loads signed BE16/10. The SDK's generic getter uses encoder pan, which supports that as the intended pan reference. Static code does not identify the cause of the changing gyro reading. Firmware sensor drift or different reference semantics remain hypotheses, not a diagnosed calibration fault. Do not reset or recalibrate the gimbal solely on this evidence.

Torque axis ordering is now fully traced: export0x209e90 passes keys10/11/12 as constructor arguments1/2/3; constructor0x209fb8 stores these at object offsets8/12/16; `SpecValueMultiAxialValue<int>::describe`,0x20cf44, labels those offsets tilt/roll/pan. Therefore payload12=tilt torque raw,13=roll,14=pan. The parser uses unsigned byte loads. A raw253 must not be silently reinterpreted as-3 without further evidence.
