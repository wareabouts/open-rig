# Blackmagic camera automation groundwork

Researched November 8, 2026. This note builds on [the earlier integration investigation](history/BLACKMAGIC-CAMERA-RESEARCH.md). No phone connection, camera-setting change, recording command or certificate-trust change was made during this research.

## What is established

Blackmagic officially added REST remote control to the Android app in version 3.4. This is Android-specific confirmation, not an inference from iOS. [Blackmagic's Android 3.4 announcement](https://www.linkedin.com/posts/blackmagic-design_blackmagic-camera-for-android-34-is-now-activity-7483395743723061248-cY6n), [Blackmagic support news](https://www.blackmagicdesign.com/uk/support).

The Android specifications include model-dependent zoom, lens selection, ISO and shutter controls. Manual focus is described in diopters, with a model/lens-dependent range. Native remote control offers control-and-monitor or monitor-only access with a user-set password. These product features do not prove that each corresponding REST operation works on the Pixel. [Official Android specifications](https://www.blackmagicdesign.com/products/blackmagiccamera/techspecs/W-APP-02).

The published August 2025 REST manual targets hardware cameras. It supplies `/control/api/v1/` and device documentation at `/control/documentation.html`. Candidate resources below must be checked against the phone's own schema before use. [Official REST manual](https://documents.blackmagicdesign.com/DeveloperManuals/RESTAPIforBlackmagicCameras.pdf).

| Candidate resource | Published hardware API semantics |
|---|---|
| `/lens/zoom`, `/lens/zoom/description` | Read/write normalized zoom or focal length; description reports controllability and focal-length bounds. |
| `/lens/focus`, `/lens/focus/description` | Read/write focus; query controllability and distance bounds. |
| `/video/iso`, `/video/supportedISOs` | Current ISO and supported-value list. Writes may be refused in the current state. |
| `/video/shutter`, `/video/shutter/measurement`, `/video/supportedShutters` | Speed/angle mode and supported values. |
| `/transports/0/record`, `/transports/0/stop` | Record readback and POST recording/stop operations. |

Those resources and semantics come from the [official REST manual](https://documents.blackmagicdesign.com/DeveloperManuals/RESTAPIforBlackmagicCameras.pdf), not a successful Pixel test. The manual also documents WebSocket property notifications. It does not settle the phone app's authentication requirements or endpoint parity.

The local project previously verified encrypted SRT video from Alex's Pixel 9 Pro, Blackmagic 3.5.1.0044. Its HTTPS server became reachable at the phone-advertised port 4444 after enabling macOS Local Network permission, but certificate verification failed because the certificate was self-signed. That was reachability evidence only; no camera API read/write was validated. See the [recorded device evidence](history/BLACKMAGIC-CAMERA-RESEARCH.md).

## Recommended integration

The following are Open Rig design recommendations, not claims about implemented phone capabilities.

Keep three separate connections: rig control through ESP32, video through SRT, and camera settings through a local-bridge camera adapter. The camera adapter should expose a capability snapshot, readback state and bounded setting requests. A live picture must not turn on camera-control permissions or imply that requested settings were applied.

The camera capability snapshot should identify the app/device, selected lens and recording format. Each channel needs supported/readable/writable flags, units, allowed values or bounds, auto/manual mode, change restrictions while recording and last verification time. `unknown` is different from `unsupported`. Re-read capabilities after lens, format or app changes. Do not fabricate a zoom ratio from a normalized API value or treat a phone lens change as continuous optical zoom.

Build the adapter with a simulated implementation first. Keep the production implementation disabled until endpoint discovery and one reversible setting/readback/restore test succeed. Never enable a generic arbitrary-URL write proxy. Scope requests to the selected phone, validated schema and an explicit operation allowlist.

For HTTPS, use normal certificate verification or a deliberate device-specific certificate trust/pinning setup. Do not silently disable verification globally. Discover the phone's authentication requirements rather than guessing that its native Remote Camera password is an HTTP Basic credential. Keep that credential separate from the SRT passphrase, and keep both out of shot files and support exports.

## A third Camera timeline

Use a collapsible Camera track with independent key times, sharing the shot playhead with Gimbal and Base. Camera keys must not require a new base or gimbal pose. Capture should sample actual setting readback when connected; simulated settings must retain their source label.

| Channel | Suggested first editing behavior |
|---|---|
| Zoom | Smooth or linear ramp within one verified lens/configuration; clamp to capability bounds. |
| ISO | Hold/step between supported values by default. A ramp requires an explicit quantization policy and visible stepping. |
| Shutter | Hold/step by default; store the measurement mode explicitly. Do not interpolate reciprocal display denominators as exposure time. |
| White balance / tint | Step initially; enable smooth changes only after device behavior is measured. |
| Focus | Optional later channel, with explicit units and manual-focus ownership. |
| Lens, frame rate, codec | Discrete setup events initially, outside continuous curve interpolation. |
| Record | Separate explicit cue with acknowledgement and retry policy; scrubbing must never start/stop a recording. |

Store authored values separately from applied/readback values. An empty Camera track should preserve compatibility with existing shots. Unkeyed channels leave camera state untouched. A saved capability snapshot explains why a shot was authored, but cannot authorize future hardware writes after reconnecting to a different device or lens.

All-track retiming must include Camera when the operator requests scaling the whole shot. Retiming Base or Gimbal alone should leave Camera keys unchanged. Resolve whether automatic motion-limit timing preserves global phase or camera wall-clock cues explicitly; for the initial implementation, scale all shot-time tracks together and report that camera cues moved too.

Preview/scrub should evaluate values and update an illustrative framing overlay only. Live execution needs explicit camera arming, a measured command/readback delay, a single bounded request queue and coalescing of superseded values. Do not send an HTTP request at every rendered frame. On disconnect, retain the authored keys, mark affected channels and stop issuing updates; reconnect must not replay old recording cues or blindly resume a ramp.

## Automatic zoom in Shitty Cameraman

The current patch tracker estimates image position with a fixed-size template. It does not estimate subject extent or distance. Therefore it cannot truthfully implement keep-subject-the-same-size automatic zoom yet.

A useful first automatic-zoom prototype needs a scale-aware region tracker or manual subject-size input, a desired frame occupancy, dead zone, zoom speed/acceleration limits, capability bounds and a confidence threshold. Keep requested zoom visible as a simulation before allowing camera writes. Zoom changes the image being tracked, so the tracker needs scale handling or a controlled reselection step; a fixed patch can lose its subject during zoom.

Use explicit zoom ownership: Manual, Timeline or Subject framing. Only one source may command zoom. Manual intervention should suspend automation. Loss of subject, stale video, stale camera readback or a lens change should stop new zoom requests and hold the last verified setting. Do not automatically zoom out or switch lenses after loss without an explicit operator policy.

Keep this image-space framing loop separate from any future base-distance controller. Bounding-box growth alone does not provide calibrated distance, and a dolly zoom requires lens/FOV and motion calibration that the current rig does not have.

## Next device validation

1. Read the current URL from the Pixel, keep the app open and establish scoped certificate trust. Discover authentication and the device's API schema without writing settings.
2. Read lens identity, recording state, zoom controllability/range, supported ISO/shutter values and focus units. Save a redacted capability fixture for regression tests.
3. Test one reversible setting while idle: read original, apply a bounded supported value, verify readback, restore and verify again. Report refusals beside the affected control with an actionable retry.
4. Measure zoom step response, update rate, limits and tracker stability. Separately test during recording and SRT streaming. Do not promise smooth zoom before this evidence exists.
5. Verify loss/reconnect/manual override behavior, then enable camera timeline execution. Native app recording, streaming and API control are separate acceptance checks.
