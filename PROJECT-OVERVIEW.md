# OpenRig project overview

OpenRig turns an adjustable tripod into a camera dolly. Two driven wheels move and steer the base. A Bluetooth gimbal aims the camera. The operator can drive with a keyboard or gamepad in the [hosted controller](https://openrig-cd7c9.web.app/), or teach a move using the button and OLED on the rig. The project also has two browser workspaces for experimenting with shots.

## What an operator can do

| Surface | What it controls | What has been tested |
| --- | --- | --- |
| Remote Control | Starts in simulation. After connecting a rig, the operator selects **Live base** to drive and aim the connected head. | Manual driving and gimbal motion have been exercised on hardware. The preview alone does not verify that a command arrived or a wheel moved. See the [local Wi-Fi results](docs/NETWORK.md) for measured gaps. |
| Teach on the rig | The ESP32 records explicit keyframes and can return to the start and play the taught move. A fresh gimbal connection at the start lets Teach include aim. | Physical runs and their faults are documented in the [Teach milestones](docs/APP.md). This is a separate playback implementation from the web planner. |
| Posed Path | Authors base and gimbal keyframes, estimates timing and previews a shot in the browser. | Experimental. A full move from the web planner has not been validated on the physical rig. |
| Shitty Cameraman | Tracks an image patch and previews changes in framing. It can use a demo subject or frames from a phone stream. | Experimental. Real-camera tracking has not been validated. The framing preview sends no motion commands. |

## Follow a command through the system

The [shared browser UI](usb_web/) handles input and draws the preview. The [hosted connection panel](hosting/usb-panel.mjs) routes live commands over the selected connection. For local Wi-Fi, a companion process on the operator’s Mac authenticates to the ESP32. USB pairs that Mac with its rig. For internet control, Firebase handles operator authentication and relays commands and feedback. The cloud path has had intermittent disconnects. For a new owner, start with the [local bridge setup](https://openrig-cd7c9.web.app/#bridge).

The [ESP32 firmware](firmware/base_remote/) owns the stepper drivers, wheel encoders, battery reading, OLED, button and BLE gimbal connection. Phone video takes a separate path from Blackmagic Camera to the [Mac receiver](video_receiver.py). A working stream confirms video reception. It does not establish that the gimbal followed a subject.

## Where to make a change

| Task | Start here |
| --- | --- |
| Change a workspace, its controls or a saved shot | [App architecture and shot schema](docs/APP.md), then [studio.js](usb_web/studio.js). Browser drafts belong to the operator. Preserve them across reloads and workspace changes. |
| Change hosted onboarding, pairing or upgrades | [Hosting guide](hosting/README.md) and [site build](hosting/prepare.py). Edit the source files. The build regenerates the public directory and the downloadable Mac bridge. |
| Diagnose a missed command or stale reading | [Network behavior and measurements](docs/NETWORK.md), [Mac bridge](usb_bridge_server.py), and [firmware](firmware/base_remote/). Distinguish browser input, command delivery, rig feedback and observed movement when reporting a result. |
| Change gimbal commands or tracking | Read the [measured BLE protocol](PROTOCOL.md) before changing hardware behavior. The browser’s [tracking code](usb_web/tracking.mjs) runs independently of those commands. |

## Verify and hand off

1. Follow the [development checks](README.md#development-checks). For a web change, stage the site with `python3 hosting/prepare.py` and exercise the affected flow in a browser. An ordinary visit should open Remote Control in simulation. Help and Upgrade links should still open their requested screens.
2. For a hosted release, use the [publishing instructions](hosting/README.md#publish-a-release) and verify the change on the production URL. Keep pairing keys, credentials, private journals and unreviewed local work out of the public repository.
3. State which checks ran in simulation and which ran on a physical rig. If the change needs hardware validation and no rig is available, record the missing test. The dated notes in [docs/APP.md](docs/APP.md) describe several firmware generations; check the [release manifest](hosting/firmware/release.json) before applying an older observation to the shipped rig.
