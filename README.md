# 🎛 Open Gimbal

Local camera-rig control: a web planner, USB-connected ESP32, and Hohem iSteady X3 SE. Two-wheel tripod integration is in progress.

Start with `Start USB Control.command`, then open http://127.0.0.1:8766/ in the in-app browser.

- **Remote Control:** simulated driving/aiming, Set Home and Return Home. The live USB/BLE gimbal joystick opens separately in this tab.
- **Posed Path:** capture poses and edit time/value keyframes with Bézier handles.
- **Sequenced Route:** build relative forward/turn steps in a separate draft.
- **Shared 3D preview:** orbit/top views, grid in ft/m, 80 mm wheels and a placeholder tripod.
- **Wi-Fi/base playback:** planned; not enabled as live hardware features.
- **Feedback:** Note in the app; `python3 bugs.py` reads saved reports.

See the [decision log](docs/DECISIONS.md), [tiered development roadmap](docs/ROADMAP.md), [features, architecture and development plan](docs/APP.md), [USB setup](USB-CONTROL.md), and [BLE protocol evidence](PROTOCOL.md).

## Version control

This folder uses a local Git repository. The baseline includes application and firmware source, tests, bundled UI assets, and development/protocol documentation. Record subsequent changes as focused commits after the relevant checks pass.

Local credentials, `.video/`, feedback storage, environments, recordings, generated previews/results, downloaded tools and vendor files are excluded by `.gitignore`. They remain on disk but are not recoverable from Git. No remote backup is configured by the local repository setup.
