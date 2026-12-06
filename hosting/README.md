# OpenRig on Firebase Hosting

Use [OpenRig](https://openrig-cd7c9.web.app/#wifi) in desktop Chrome or Edge for USB setup. OpenRig → Sign in with Google is the entry point for internet control. USB setup, simulation and firmware recovery remain available while signed out.

1. Switch off the rig and any bench supply, then attach USB. Use Upgrade to install cloud-capable firmware (v35 or later).
2. In OpenRig, choose Connect USB. Open Add Wi-Fi network and wait for Wi-Fi joined. The rig saves four networks.
3. Sign in with the approved Google account. If navigation closed USB, connect USB again. Choose Pair USB rig to my account. Wait for the ESP32 to restart and confirm pairing.
4. Disconnect USB in the app, unplug the cable, then power the rig. Choose the rig under Cloud control and click Connect cloud. Wait for confirmation, close the panel, then select Remote Control → Live base. The existing base and gimbal controls use the selected connection. A compatible gimbal still needs to be paired with the ESP32 over BLE.

The rig needs outbound internet access and a synchronized clock. The operator can use another network. High latency can interrupt motion. The firmware checks command age, boot and session identity, and stops an expired manual hold. Losing the cloud session requires an explicit reconnect. The physical stop button still works. Test Stop and release at low speed with someone beside the rig before remote operation. The cloud does not relay video.

The optional Mac bridge works on the LAN and receives local SRT camera video. For a new Mac, use [the bridge download and pairing guide](https://openrig-cd7c9.web.app/#bridge). The ZIP contains the launcher and verified serial library. Python 3.9 or newer is required. In a development checkout you can also run `.venv/bin/python usb_bridge_server.py --port 8766`. Use OpenRig → Local Mac bridge for local control or Phone → Connect receiver for video. Mac operation uses its own USB/LAN pairing. Cloud pairing alone does not grant a Mac the LAN pairing key.

## Developer access and verification

Run `node tools/cloud-dev.mjs` and open the loopback URL it prints. Select the synthetic rig under OpenRig → Connect cloud. This serves the staged website, substitutes an in-memory rig, and denies serial, USB and external connections. The simulator needs no account. Its sign-in substitute is excluded from the production build. Run `node --test tests/cloud-link.test.mjs` for a repeatable two-axis control and Stop test.

Run `python3 tools/check-cloud-access.py` with project developer CLI access to test production rules. It creates two temporary Auth users, registers one synthetic board, checks allowed and denied requests, and removes both identities and fixture data. It never selects a physical rig. Use individual IAM accounts for maintenance. No service-account private key belongs in the browser, firmware or repository.

Google provider configuration is in firebase.json. Verified Google email and provider are checked in the database rules. A registered ESP32 uses a separate device credential stored in its flash. It can read only its own command slot and publish its own telemetry. Removing that unit’s rigRegistry entry revokes access. The support address appears on the Google consent screen and confers no operator privileges. Operators must protect physical access to a paired board.

Shots stay in the browser. Field notes use anonymous Firebase Auth with
owner-only Realtime Database rules. Clearing site data loses access to that
anonymous identity. Project admins can review notes with `python3 bugs.py --cloud`.
Use `--cloud --done ID` after verifying the fix. `python3 bugs.py` reads the
legacy desktop archive. Settings can copy older hosted notes with consent.

## v35 hardware check, December 5, 2026

The production database returned two successive idle reports for each of two USB-powered boots. Boot 171 reported uptime 9.7 and 16.8 seconds. Boot 172 reported 11.2 and 18.2 seconds. Both joined a saved Wi-Fi network. The base stayed disarmed and the gimbal stayed idle. No remote movement or gimbal connection was tested.

v34 ran out of internal RAM during certificate verification. v35 keeps certificate and hostname checks enabled, allocates the local bridge buffer only while a peer is present, and starts the BLE client on an explicit gimbal connection request. The build targets one gimbal connection. Use the checked-in build_opt.h when compiling. The next hardware test is simultaneous cloud and BLE operation under supervision.

To repeat the idle check, switch off external rig power, connect USB, and run `.venv/bin/python tools/check-cloud-rig.py PORT`. It compares the USB boot identifier and the registered rig with current Firebase telemetry and requires the server timestamp to advance. It sends no motion commands.

## Publish a release

Use the reviewed CLI and library versions in the [dependency audit](../research/DEPENDENCY-AUDIT-2026-11-29.md).
Build the base_remote sketch with its existing partitions.csv and remove local
paths from compiled strings. Inspect the application image and staged files
for identifiers or secrets. Test the image on the matching board before
copying those exact bytes to `hosting/firmware/application.bin` and recording
the verified build and SHA-256 in `hosting/firmware/release.json`. Never stage the bootloader, merged flash,
NVS, journals or user drafts.

Publish the installer as part of every firmware release. From `hosting/` run
`firebase deploy --only hosting --project openrig-cd7c9 --non-interactive`.
The Hosting predeploy hook regenerates the website and installer together. It stops
if the firmware source version, embedded build name or pinned digest disagree.
To stage without deploying, run `python3 hosting/prepare.py` from the repository root.
After deployment, check the production `/release.mjs` and compare the SHA-256
of the production `/firmware.bin` to the verified image. Firebase Hosting release
history allows rollback of the site. Firmware installed on a device stays
installed until explicitly replaced.

## Device boundary

The updater requires an existing protocol 3 OpenRig on classic ESP32.
The current firmware retains the original paired gimbal identity.
Use desktop Chrome or Edge. Close other controllers, stop motion, exit Teach,
switch off the rig or remove the battery, and switch off bench power before connecting
USB. Missing battery telemetry alone cannot prove physical isolation.

The updater checks the HTTPS release digest, device identity and partition
table, writes only the application at 0x10000, checks flash MD5 and waits for
matching boot telemetry. Hash checks rely on the hosting origin. They do not
provide signed firmware or secure boot. This is a single application slot.
After interruption, keep power isolated and use Recover interrupted update in
the same browser on the same board. If browser storage was cleared, use the
desktop uploader and the verified build. Never erase all flash.

The [ROM protocol](https://docs.espressif.com/projects/esptool/en/latest/esp32/advanced-topics/serial-protocol.html)
and [Web Serial](https://developer.chrome.com/docs/capabilities/serial)
are implemented without a third-party JavaScript flashing library.

## Cloud feedback checks, December 5, 2026

The v35 battery test recorded over 1,700 stops before either wheel produced a pulse. The board had interpreted USB input as an operator while the cable was unplugged. v36 requires an explicit USB presence message. Boot 177 joined Wi-Fi on USB power and produced two independently verified idle Firebase reports. The subsequent cloud session still expired twice while stationary, without another invalid-USB stop. The read-only traces are under runs/firebase-drive-20261205T201341Z.jsonl and runs/firebase-latency-20261205T202017Z.jsonl. They contain sampled board status rather than every command.

The hosted app now consumes pushed status reports, ignores out-of-order reports from the same boot, and falls back to authenticated reads when the stream breaks. The UI explains why the browser closed a session. A valid report must still be less than half a second old to start or update motion. For a repeat test, leave external power off, keep the connection dialog open in a visible Chrome tab, and select Connect cloud without opening a Web Serial connection. Verify sustained ownership separately from Wi-Fi association or periodic idle reports.

The extended v36 idle trace recorded six session expirations. Eleven of 64 reports sampled while the rig held a session were already at least 500 ms old when they reached Firebase. The oldest was 1.20 s. Wi-Fi remained associated in those reports. Two sampled command reads also reported a transport error before recovering. Keep these separate from a failed Wi-Fi association or a motor fault.

## Reading a browser disconnect

The hosted app records cloud connection attempts under OpenRig → Connection history. Each trace starts before the first report read. It records changes in the displayed drive and connection state, focus and tab visibility, setup dialog, report age, ownership, stop counter, last stop category, heartbeat and network timings. A terminal event records the browser’s reason before it sends BYE. Two read-only snapshots follow a close when the page remains open. Nothing from this recorder can drive or arm the rig.

To inspect the latest attempts from the project, run `python3 tools/connection-history.py --attempts 3`. This uses the existing Firebase CLI login. Times are UTC. The app retains up to 16 attempts per browser and uses 32 rotating slots per rig in Firebase. Each attempt retains its first event and most recent 95 events. Storage and upload are independent of the command path. Unsynced attempts retry when the signed-in page is open and online. Closing a tab can prevent the follow-up samples or final upload until the site is reopened. Access uses the same verified Google operator allowlist as the rig registry. No OAuth tokens, passwords, remote control session IDs or raw control frames are stored in the history.

The v37 USB test on boot 179 held one controller for about 32 seconds, then two shorter sessions. During the monitored runs both wheel pulse counters stayed at zero and the gimbal reported no motion. The last frame of the third attempt was BYE. This trace predates browser history instrumentation, so the reason for that BYE is unknown. Testing the UI revealed that the generic panel-close decorator had replaced the Disconnect cloud label and accessible name. The hosted panel now reserves its close icon for dismissing the panel. The separate Disconnect cloud button releases control.

### Reproducing the three-minute cloud connection check

Use the production Google sign-in and a paired physical rig. Switch off external power, power the ESP32 from USB, and leave the browser's Web Serial connection closed. Run `python3 tools/monitor-cloud-idle.py --build combined-rc-v40` with the existing Firebase project CLI login. In a visible Chrome tab, open the rig connection dialog and choose **Connect cloud**. Leave that dialog open and the motion controls untouched. The monitor only reads the rig's report. Hiding or closing the controller tab can intentionally release the rig.

The check requires 180 continuous seconds on the same ESP32 boot and controller session. It verifies the stop counter and wheel pulse counts never change, the base stays disarmed, no battery is sensed, and the base and gimbal report no movement. A gap over 3.5 seconds in Firebase reports, board uptime samples, or monitor receipt restarts the evidence window. This distinguishes a quiet link from missing evidence. Use `--replay runs/<capture>.jsonl` with the matching build to score a capture and print the timings. This check does not exercise battery-powered driving.

The v37 browser history showed two distinct outcomes. A visible tab reported that the rig timed out, while a separate attempt ended when the tab was hidden. The v38 USB test reproduced a rig timeout with the tab visible. Boot 182 logged `cloud_lease_timeout` at 214,665 ms. Firebase subsequently showed 9,012 ms between successful control reads, a 4,508 ms read timeout and a 4,163 ms telemetry upload. Wi-Fi remained associated and neither wheel produced a pulse. The browser subsequently reported that no fresh status had arrived for eight seconds. v39 reduces how long an established request can block the next operation and gives control reads priority during recovery. The idle lease remains eight seconds. The motion watchdog remains 700 ms.

On v39 the board kept reading commands, but one interval between uploads reached 8,296 ms. The browser trace closed with `feedback_timeout` at a report age of 8,207 ms while the tab was visible and the stop count was zero. v40 separates the two deadlines. The board still releases an idle controller after eight seconds without valid input. A confirmed browser in idle reserve can wait up to 15 seconds for telemetry; movement remains blocked once feedback reaches 500 ms old. Neutral presence drops from about five writes per second to 1.3 in idle reserve, and a delayed telemetry stream triggers at most one recovery GET per 1.5 seconds. The board retries failed uploads sooner after two successful control reads.

On December 5, 2026, v40 boot 188 held one confirmed hosted Chrome controller on USB power. Over a 180.25-second Firebase window, 385 reports showed the same owner, boot, stop count (zero) and wheel pulse counts (both zero). A separate passive USB trace verified 180.75 seconds of ownership across 88 reports. The battery was absent, the base stayed disarmed, and neither the wheels nor the gimbal moved. No movement commands were sent. The first three minutes included six GET failures, six PUT failures, one expired command event, and eight delayed neutral presence messages that the firmware accepted. The largest interval between Firebase reports was 6,773 ms. Routine sampled GET/PUT medians were 80/119 ms. This confirms idle session recovery. It does not qualify the link for moving the rig across a several-second feedback gap.

For two independent records, start the read-only Firebase monitor and a second instance with `--usb-port /dev/cu.usbserial-0001` using the project's Python environment before connecting in Chrome. Opening the serial port may reboot the ESP32. Wait for that same boot to report in Firebase before claiming control. The USB observer sends no commands. Reports are written to the local runs directory with the session identifier hashed.

The same session also passed the stricter Firebase-only check. It delivered 450 reports over 180.02 seconds with a maximum report gap of 2.192 seconds, no change of owner, and zero stops or wheel pulses. In that window the rig logged two failed status uploads and accepted six delayed idle presence messages. No stale commands were applied. Across the whole run the rig held the same controller for at least 314 seconds, then reported **Cloud disconnected** after the operator selected Disconnect cloud.
