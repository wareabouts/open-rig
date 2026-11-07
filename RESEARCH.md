# Bluetooth capture setup research

Checked 2026-10-26. This records documentation research, not a successful capture or a verified Hohem protocol.

## Local inspection

The coordinating agent inspected macOS 27.0.1 on arm64. `/Applications/Hohem Joy.app` wraps an iPhoneOS bundle, `com.hohem.HohemJoy`, version 2.0.6 build 2. Its main executable has `LC_ENCRYPTION_INFO_64` with `cryptid 1`, indicating an encrypted executable. This makes the installed iOS binary a less convenient first source than an Android APK for static analysis.

Homebrew, Python 3 and Node are available. Android Studio includes a bundled JetBrains Runtime, so the handoff's claim that no Java runtime is installed is outdated. `xcode-select` points to CommandLineTools. `adb`, `jadx`, `wireshark`, `tshark` and `frida` were absent from PATH, and PacketLogger was absent from standard Applications locations. A process listing was denied by the sandbox and `system_profiler` did not expose a Bluetooth controller, so the user's live connection report was not independently confirmed. No commands were sent to the device.

## Start with the existing Mac connection

The useful next artifact is a capture of Hohem Joy sending a known command. Decompiling the entire app is not a prerequisite.

1. Download Apple's Additional Tools for Xcode and extract PacketLogger. Apple still identifies this package as its distribution channel. See [Apple Bluetooth developer tools](https://developer.apple.com/bluetooth/).
2. Consult the **Bluetooth for macOS** profile and instructions on [Apple's profiles and logs page](https://developer.apple.com/feedback-assistant/profiles-and-logs/?name=bluetooth). The instructions PDF redirects to Apple ID sign-in, so this research could not inspect the current steps. Do not assume that the iOS profile is the right Mac profile.
3. Test whether PacketLogger captures ATT characteristic writes and notifications for the existing Mac-to-gimbal connection. Record ten seconds idle, one app action, then ten seconds idle. A useful capture must contain the bytes, not just connection events or advertising reports.
4. Once capture works, start before reconnecting Hohem Joy so the trace includes initialization, service discovery where available, subscriptions, and any handshake. Record each action and its time. Start with a status query or mode change, then short low-speed movements including release/stop. Separate actions by idle time and repeat them.
5. Save the raw trace with an action timeline, app version, firmware version, and starting mode. Extract the target service/characteristic UUIDs, write type, payload bytes, notification bytes, and timing. Capture clockwise/counterclockwise or positive/negative pairs before inferring numeric fields.

Apple's [PacketLogger demonstration](https://developer.apple.com/videos/play/wwdc2019/901/) documents protocol decoding, filtering, raw-byte inspection and export. Its live iOS capture instructions are historical and do not prove that a particular current macOS build will expose local HCI payloads. A capture smoke test is required. PacketLogger is a host-side diagnostic path, not a claim that an ordinary Mac Bluetooth adapter can passively sniff arbitrary nearby connections.

If logging requires a Bluetooth restart, schedule it after preserving the current working app state. No profile, software installation, reconnect or motor command was performed for this research.

## Android fallback

If the Mac capture is empty or omits characteristic values, use the owner's Android phone running Hohem Joy, a USB data cable, and Android platform-tools on the Mac.

Enable Developer options, USB debugging and full Bluetooth HCI snoop logging on the phone. Restart Bluetooth after enabling snooping, reconnect Hohem Joy, and perform the same short action sequence. Android documents HCI capture, the usual `/data/misc/bluetooth/logs` location, and the distinction between full logging and the privacy-filtered always-on buffer. See [AOSP Bluetooth debugging](https://source.android.com/docs/core/connect/bluetooth/verifying_debugging).

Use `adb devices` to verify the authorized phone, then `adb bugreport` after reproduction. Inspect the resulting archive for the full snoop file and open it in Wireshark. Do not depend on direct `adb pull` access to protected `/data` on a retail phone. If only the text bug report is available, AOSP documents `btsnooz.py`, but the reduced always-on buffer may omit the payload needed for this project. [Google documents the bug-report collection flow](https://developers.google.com/nearby/fast-pair/materials-and-technical-notes).

APK extraction and JADX are useful next if captures leave handshake, framing or checksum questions unresolved. They are not required for the first packet capture. An external radio sniffer is also a later fallback, not an initial purchase.

## Corrections to HANDOFF.md assumptions

- Bluetooth encryption and an application-level signed or encrypted payload are separate questions. The handoff's blanket claim that consumer gimbals do not encrypt or sign traffic has no supporting evidence. Bluetooth LE supports link encryption in the controller. Host HCI capture normally exposes the host's ATT data before radio encryption, but it does not remove application-level encryption. This follows from the [Bluetooth HCI architecture](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Core_v6.3/out/en/host-controller-interface/host-controller-interface-functional-specification.html) and [LE link-layer specification](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Core-61/out/en/low-energy-controller/link-layer-specification.html).
- Panorama does not establish absolute-angle commands or angle telemetry. A preset could run entirely inside firmware or use timed velocity commands. Both capabilities need direct evidence.
- Discovering GATT characteristics with Bleak is separate from capturing another app's writes. For replay, close/disconnect the vendor app first and use one active controller until connection behavior is understood. Do not assume the gimbal accepts simultaneous controllers.
- Motor commands are not categorically safe. Test only identified commands, with short motion, known stop behavior, clear travel and a correctly mounted load. Avoid firmware update, calibration, reset and unknown writes during initial exploration.
- Hohem's own [X3 series support article](https://hohemtech.zendesk.com/hc/en-001/articles/36382711392669-All-about-iSteady-X3-series) states the X3 SE uses Hohem Joy for tracking and lists a tilt range of -35 to +45 degrees. Its lock mode still follows tilt outside that range. Do not interpret lock mode as a mechanically locked platform or force its axes by hand to collect motion data.

## Replacement app platform

Chrome documents BLE GATT read/write and notification support on macOS, Android, ChromeOS and Windows. HTTPS or a secure local development context and a user gesture are needed for device selection. See [Chrome Web Bluetooth documentation](https://developer.chrome.com/docs/capabilities/bluetooth).

The [Web Bluetooth implementation status](https://github.com/whatwg/bluetooth/blob/main/implementation-status.md) describes Linux as partial and unsupported behind an experimental flag. Safari has no native Web Bluetooth implementation. A native CoreBluetooth app or wrapper is a practical iOS route. A Mac BLE bridge can support a nearby web client, but that requires the Mac to remain present and does not turn an ordinary standalone iPhone web page into a BLE controller.

Recommended sequence: prove a capture, document one command and its stop behavior, reproduce it through a small local BLE client, then build the joystick UI. Record/replay and phone-camera tracking should follow evidence about telemetry and motion command semantics.
