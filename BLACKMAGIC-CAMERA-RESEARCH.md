# Blackmagic Camera integration research

Research date: November 7, 2026. No camera connection, stream, application launch, settings reset, or hardware control was performed. This note separates published support from an integration that still needs testing on the actual phone.

## Answer

Yes, there is a credible supported route to showing the iPhone's Blackmagic Camera image in Open Gimbal and adding our aiming controls over it. Camera settings and video should use separate connections. The native Mac Blackmagic app is useful as a reference controller, but it need not be part of the proposed web integration.

Blackmagic's current product page explicitly describes remote monitoring/control on a MacBook Pro, camera multiview and recording control over the same network. It also describes custom live-stream destinations. This is a real advertised workflow, not merely an assumption that an iPhone app might run on a Mac. [Blackmagic Camera product page](https://www.blackmagicdesign.com/products/blackmagiccamera)

The iOS App Store history lists custom RTMP and SRT servers in version 3.2 and Blackmagic Camera REST API control in version 3.4. Version 3.4.1 adds SRT latency configuration. The current listing labels the app Designed for iPad but explicitly allows Apple Silicon Macs with macOS 15 or later. It also records a previous macOS 26 launch-crash fix in 3.1.1; that is historical evidence, not a fix for Alex's different crash. [Official App Store listing and release history](https://apps.apple.com/us/app/blackmagic-camera/id6449580241?platform=mac)

## Separate control from preview

| Need | Proposed connection | Evidence and remaining test |
|---|---|---|
| Record state and supported camera settings | Local bridge to the phone's REST API, with status readback | REST support is advertised; actual endpoints, authentication and capabilities must be discovered on the phone. |
| Live image | Phone publishes SRT or RTMP to a local media receiver; receiver serves WebRTC to the browser | Published custom-stream support makes this plausible. Must measure codec compatibility, latency and recording behavior together. |
| Base/gimbal movement | Existing ESP32 transport and safeguards | Video is a monitor, not the motor timing clock. Base execution remains unavailable in today's app. |
| On-screen aiming controls | Open Gimbal HTML controls above a video element | Our implementation work; no Blackmagic overlay API is required. |

The official developer PDF provides the REST base path `/control/api/v1/` and describes obtaining a device's API documentation from `/control/documentation.html`. Its August 2025 supported-device list names physical cameras, not the newer phone app. Do not infer that every hardware-camera endpoint works on an iPhone. Discovery and capability checks are essential. The manual describes recording, lens, exposure, monitoring settings and stream control; a stream-control endpoint is not itself a browser video feed. [REST API for Blackmagic Cameras](https://documents.blackmagicdesign.com/DeveloperManuals/RESTAPIforBlackmagicCameras.pdf?_v=1754550010000)

There is direct implementer evidence for the phone API: an open Bitfocus module change reports testing Blackmagic Camera App 3.4 over HTTPS port 4444, discovering 16 OpenAPI specifications, 131 endpoints and a WebSocket endpoint. The author reports iOS/Android app support and a self-signed certificate. This is first-hand implementation evidence, not an official guarantee or an Open Gimbal hardware test. Use the address and connection details shown by the actual phone, not a blindly assumed port. Do not copy the change's certificate-bypass option as a default; prefer a device-specific trust/pinning flow in our local bridge. [Bitfocus implementation and test report](https://github.com/bitfocus/companion-module-bmd-cameras/pull/7)

## Recommended video prototype

Proposed local architecture:

```text
Blackmagic Camera on iPhone
  ├── SRT / RTMP video ──> local media receiver ──> WebRTC ──> Open Gimbal video
  └── camera REST API <──> local control bridge <───────────> camera settings UI
ESP32                  <──> existing motion bridge <───────> joystick / path controls
```

MediaMTX is one candidate receiver. Its own documentation supports ingest over SRT/RTMP and reading the same stream over another protocol. Protocol conversion does not establish that the chosen phone video/audio codecs will play in the browser; that must be checked. [MediaMTX protocol support](https://mediamtx.org/docs/features/publish-and-read)

MediaMTX documents browser playback through WebRTC and HLS, including embedding and a JavaScript reader for a `<video>` element. Its documentation describes HLS as higher latency than WebRTC. A direct video element fits our overlay controls better than an iframe because we can manage sizing, aspect ratio and frame-status UI. We have not measured end-to-end delay here. [MediaMTX browser playback](https://mediamtx.org/docs/read/web-browsers)

This approach does not require reverse-engineering the app-to-app multiview preview protocol. It uses the separately supported live-stream output. No documented direct browser preview URL or WebRTC endpoint for the phone's native multiview was established in this research.

A short acceptance test should precede a full integration:

1. Use the actual iPhone on the same trusted LAN as the Mac. Read its Blackmagic version and remote/API settings; verify the app's local-network permission. Record its advertised connection details without logging passwords.
2. Read API capabilities and recording state. Change one reversible supported setting, read it back, and restore it. Keep unsupported controls hidden with a clear explanation.
3. Publish a modest-resolution stream to a local receiver and view it in the in-app browser. Prefer a browser-compatible H.264 configuration if the phone offers it. Measure glass-to-glass delay with a visible clock rather than promising a latency number.
4. Record locally at the intended production codec/resolution while streaming. Check the resulting file, dropped frames, thermal behavior, audio, orientation, lens changes and reconnect behavior. Simultaneous high-quality recording and streaming is not yet validated for this setup.
5. Add the monitor behind existing controls. Show live/disconnected status and frame age; stale video must not look live. Keep Stop reachable, with existing release/watchdog behavior independent of the stream.

A desk on the same LAN is the first target. Internet operation introduces routing, authentication and latency work; it should not be conflated with local remote control. Keep the existing motor bridge loopback-bound. A future video receiver needs deliberately scoped LAN ingress rather than exposing the whole control app.

## Mac crash report

Evidence from the supplied report:

- BlackmagicCam version `3.5.30`, build `3.5.300023`, ARM-64 native.
- macOS `27.0.1`, hardware identifier `Mac15,6`.
- Launch at 09:20:54.832, crash at 09:20:58.228, approximately 3.4 seconds later.
- Main-thread `EXC_BREAKPOINT / SIGTRAP`.
- Top frames: Swift `_assertionFailure`, SwiftUI `EnvironmentObject.error()`, then `EnvironmentObject.projectedValue.getter`, followed by BlackmagicCam and SwiftUI view updates.
- The application path is on a mounted volume. The stack also uses the macOS iOS-support UI frameworks.

Interpretation: the strongest clue is a SwiftUI environment-object assertion while building/updating the app's interface. Apple documents that an EnvironmentObject must be supplied by an ancestor view. The stack is therefore consistent with a missing required app-state object, or a launch/restore path that fails to supply one. The exact missing object and trigger cannot be identified without Blackmagic symbols or additional app diagnostic text. This is an inference, not a proven source-level diagnosis. [Apple EnvironmentObject documentation](https://developer.apple.com/documentation/swiftui/environmentobject)

The report does not establish a Bluetooth problem, an ESP32 problem, a video codec failure, or insufficient Mac architecture support. A mounted-volume path alone does not prove the cause either. The app is officially offered for Apple Silicon Macs, so simply calling all Mac use unsupported would be incorrect.

Practical recovery path:

- Confirm the copy being launched is the App Store-installed application, and compare its displayed version against the App Store. Do not assume `3.5.30` is older than `3.5.3`; internal and marketed version formatting may differ.
- If a mounted installer/copy is being launched, use the normal installed application and reproduce once. This checks installation provenance; it is not a claimed fix for the assertion.
- Preserve media, presets and app data. Do not delete the app container or reset settings merely to see whether it helps.
- If the installed build repeats this launch assertion, provide Blackmagic support with the app/build, macOS version and the top crash frames. They need to resolve the UI-state defect; this research found no confirmed workaround for this exact build/OS combination. No report has been sent.
- Meanwhile, use a working iPhone/iPad native controller if available, or proceed with the phone-to-local-server prototype. The proposed web architecture does not depend on the crashing Mac application.

## Android / Pixel 9 Pro follow-up — 2026-11-07

The current test phone is a **Google Pixel 9 Pro**, not an iPhone. Blackmagic lists the Pixel 9 family, except Fold, and Android 13 or later as supported. Its Android specifications document remote-controller pairing, a user-set remote password, and control/monitor versus monitor-only access. Those settings describe the native app-to-app controller feature; they do not establish a browser video endpoint. [Official Android specifications](https://www.blackmagicdesign.com/products/blackmagiccamera/techspecs/W-APP-02)

Blackmagic's own Android 3.2 announcement explicitly adds custom streaming destinations and **SRT**, including delivery to third-party SRT systems. This supports implementing a local SRT receiver independently of the native remote controller. The announcement also adds H.265 for compatible services; that does not guarantee browser decoding. Prefer H.264 for the initial receiver test where offered. [Blackmagic Android 3.2 announcement](https://www.linkedin.com/posts/blackmagic-design_today-we-announced-blackmagic-camera-for-activity-7399350925397786624-NeTb)

The Google Play page checked on this date lists Android 3.5.1, updated October 29, 2026. Verify the version installed on the actual phone; do not infer Android features or version numbers from the iOS release. [Official Google Play listing](https://play.google.com/store/apps/details?id=com.blackmagicdesign.android.blackmagiccam)

### Setup boundary and first test

- Keep **Remote Camera password** separate from the receiver's streaming configuration. There is no established basis for entering that password into an SRT receiver to obtain the native preview. Do not store or log it for the video prototype.
- Use the phone's live-stream/custom-destination settings to publish to the Mac receiver's **LAN address**, not `127.0.0.1`. Both devices need a network that permits client-to-client traffic. The app should display the actual destination and receiver state.
- Select SRT when the installed app exposes it, then use the server/port/stream settings supplied by our receiver. The official Android announcement verifies this capability but not the precise current menu path, field names, or URL parser behavior. Confirm those on the phone rather than asserting that an iOS screenshot applies.
- Start with a modest H.264 resolution and frame rate, confirm incoming video in the receiver, then confirm browser playback. Measure delay, disconnect recovery, and simultaneous local recording on the Pixel before calling it validated.
- If custom streaming options are missing, preserve camera settings and report the installed version and available stream choices. Updating or correcting the selected settings area is preferable to resetting the app.

Documentation caveat: the combined official specifications page currently contains a Live Stream Settings block under **iOS** but omits that block under **Android**, despite the explicit Android 3.2 release announcement. Its Android remote-controller block also contains an iPhone label. Therefore the specs page is useful for support and feature categories, but not a verified Android streaming click-through guide. RTMP menu availability on this particular phone remains unverified; SRT has direct Android-specific confirmation.

No publicly documented direct browser URL for the native password-paired remote preview was established. The earlier phone REST implementation evidence concerns camera control and does not by itself supply a browser-playable live stream. The supported custom-output route remains the practical first integration: **Pixel → SRT receiver → browser-compatible video → Open Gimbal overlay**. Phone publishing and end-to-end playback still require a live device test; research alone does not mark either as working.

### Implemented receiver prototype

For the first local test, the app uses installed FFmpeg directly instead of adding MediaMTX/WebRTC. An encrypted SRT listener decodes into an in-memory JPEG preview capped at 960 × 540 and 12 fps, served through the existing loopback bridge. This provides a browser-compatible video test without audio; WebRTC remains an option if latency, fidelity or audio requirements justify it. A generated H.264 SRT source has been displayed in the in-app browser. Actual Pixel output and simultaneous recording are still unverified.

User reports Android **3.5.1.0044**, Live Stream → Import Stream Settings, and Enable HTTP server advertising `https://192.168.50.65:4444`. Two direct connections from the Mac timed out before a TLS handshake, including after the user checked the network. This does not establish that certificates or a missing browser UI are the cause.

The generated import uses the service/server/profile/credentials structure in [Blackmagic Streaming XML File Format, January 2026](https://documents.blackmagicdesign.com/DeveloperManuals/StreamingXMLFileFormat.pdf?_v=1770192010000). That specification lists hardware products, so app import still needs device validation. The listener uses FFmpeg's documented SRT listener, passphrase and enforced-encryption options. [FFmpeg SRT protocol](https://ffmpeg.org/ffmpeg-protocols.html#srt)

The user subsequently confirmed that the generated XML imported successfully on the Pixel and that streaming was started. The receiver still reported zero decoded frames. The Mac had no resolved ARP neighbor for the previously supplied phone address, while FFmpeg was listening on the intended Mac address and the macOS application firewall reported incoming FFmpeg connections permitted. Current phone address confirmation is needed before attributing failure to SRT settings.

The updated screenshot showed the phone at `192.168.50.108`, not `.65`. User confirmed Codex had been disabled in macOS Privacy & Security → Local Network and enabled it. Receiver diagnostics captured an SRT rejection, `1011 - Password required or unexpected`; user confirmed the Pixel Live Stream Passphrase field was blank after XML import. The setup instructions now explicitly require entering the generated SRT passphrase on Android rather than assuming credentials import. No encryption downgrade was applied.

After the Local Network permission change, HTTPS at `.108:4444` responded immediately with a self-signed-certificate verification error. This confirms the reachability issue was resolved. No TLS bypass or trust-store change was made; that API is not needed for SRT ingest.

**Device test succeeded:** after enabling Codex Local Network access and manually filling the Pixel’s SRT Passphrase, the user reported Connected. The browser monitor showed Receiving with a decoded 960 × 540 image and stale=false; visual inspection confirmed the live phone camera scene, not the synthetic pattern. This validates Pixel 9 Pro / Blackmagic 3.5.1.0044 → encrypted SRT → FFmpeg → in-app browser video. Latency, audio and simultaneous recording are not validated. The receiver was left running for the user.
