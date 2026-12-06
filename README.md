# OpenRig

[Hosted controller](https://openrig-cd7c9.web.app/) · [Mac bridge download and first-time pairing](https://openrig-cd7c9.web.app/#bridge)

OpenRig is a camera tripod with a motorized base, a Bluetooth gimbal and a one-button display. The ESP32 on the rig handles the motors and sensors. The browser controller lets you drive, aim the camera and plan shots.

**[Open the controller](https://openrig-cd7c9.web.app)** in desktop Chrome or Edge. The welcome tour introduces the controls. Open the [Help tab](https://openrig-cd7c9.web.app/#help) for setup walkthroughs, or **Settings → Replay welcome tour** to start again. No hardware or account is needed to explore the planner.

## First connection

1. **For local driving**, open [Mac bridge setup](https://openrig-cd7c9.web.app/#bridge). Download and start the bridge, then use its local page to pair the rig over USB and save Wi-Fi. Each Mac gets its own pairing key.
2. **For cloud control**, use the [hosted USB setup](https://openrig-cd7c9.web.app/#wifi) and an approved Google account. See the [hosting guide](hosting/README.md) for account pairing.
3. Disconnect USB in the app and unplug the cable before switching on motor power. For local driving, choose **OpenRig → Connect Wi-Fi → Allow control** on the hosted site. **Upgrade** checks for firmware updates.

**Posed Path previews motion in the browser.** To drive the physical rig, use **Remote Control → Live base**. Wi-Fi feedback can pause and gimbal discovery can need a retry. See the [measured limits](docs/NETWORK.md) before relying on the rig for a shot.

## Project map

Start with the [OpenRig project overview for contributors and agents](PROJECT-OVERVIEW.md) for the hardware, control paths, and what has been tested on a real rig.

| Location | Contents |
| --- | --- |
| [hosting/](hosting/) | Hosted controller, USB installer, release image and publishing instructions |
| [usb_web/](usb_web/) | Shared planner and remote-control interface |
| [firmware/base_remote/](firmware/base_remote/) | ESP32 firmware for the base, display, sensors and gimbal link |
| [usb_bridge_server.py](usb_bridge_server.py) | Optional Mac bridge for local driving and phone video |
| [tests/](tests/) | Python, JavaScript and native regression tests |
| [research/](research/) | Offline capture analysis and development experiments |
| [docs/](docs/) | Hardware and software notes, including [earlier investigations](docs/history/) |
| [PROTOCOL.md](PROTOCOL.md) | Gimbal protocol and hardware evidence |

## Development checks

From the repository root with the project's Python environment and compiler available:

```sh
.venv/bin/python -m unittest discover -s tests
node --test tests/*.test.mjs
c++ -std=c++17 tests/test_velocity_ramp.cpp -o /tmp/openrig-ramp-test && /tmp/openrig-ramp-test
python3 hosting/prepare.py
```

The final command stages the hosted app in `hosting/public/`. It verifies the release image against the firmware source. None of these commands flashes or moves a rig.
