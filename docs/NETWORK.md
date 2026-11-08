# Local-network rig connection

The ESP32 joins the user's existing 2.4 GHz Wi-Fi in station mode. The laptop and Blackmagic phone stay on that network. The page is still served by the laptop bridge at `127.0.0.1:8766`; the ESP32 does not serve the planner or relay video. SRT continues directly from the phone to the laptop. Networks with client isolation can block both discovery and connections.

## Operator flow

1. Flash the new bridge firmware over USB. It now requires a larger application partition. The successful build uses Arduino ESP32 3.3.12 and `esp32:esp32:esp32:PartitionScheme=huge_app`. This partition has no OTA update slot. Verify the board has sufficient flash before uploading.
2. Connect USB from the ESP32 chip. Under Connection settings, enter the Wi-Fi name and password and choose Provision over USB. Credentials are not saved in browser storage or journals.
3. Wait for the USB-reported `wifi_connected` and `wifi_ip`. Disconnect the USB transport, then click the ESP32 chip and Refresh / search. Select the paired rig and Connect Wi-Fi.
4. Open Live gimbal controls for manual BLE motion. Planned paths and Shitty Cameraman remain simulations. Discovery or authentication alone never starts motion.

No board was attached during this implementation. Firmware compilation and mock transport checks passed; flashing, provisioning, discovery of a real rig, reconnect and simultaneous Wi-Fi/BLE/video tests remain the bench gate. The existing flashed USB firmware cannot advertise or provision Wi-Fi.

## Transport contract, version 1

`RigNetwork.h` advertises `_open-rig._tcp.local`, port 9050, with a 12-digit `rig_id` and `protocol=1`. macOS discovery uses the system `dns-sd` tool with bounded subprocess lifetimes. Other hosts can use manual private-network addressing. Discovery metadata is untrusted until authentication succeeds.

USB `WIFI <ssid-hex> <password-hex> <key-hex>` provisions credentials and a random 256-bit per-device key. ESP32 Preferences stores them in flash. The laptop stores keys in `.rig/paired.json`, excluded from Git, with file mode 0600. Reprovision over USB to pair a replacement laptop. This is physical-access pairing, not secure-element storage; flash encryption is not configured.

The TCP handshake uses fresh 128-bit client/server nonces. All MACs are hex HMAC-SHA256 using the binary 32-byte key. `session` below means `clientNonce|serverNonce|`.

- Client: `HELLO clientNonce`
- Server: `CHALLENGE serverNonce rigId MAC(hello|session+rigId)`
- Client: `AUTH MAC(auth|session+rigId)`
- Server: `OK MAC(ok|session+rigId)`
- Client command: `sequence|command|MAC(c|session+sequence|command)`
- Server status: `sequence|json|MAC(s|session+sequence|json)`

Each direction starts at sequence 1 and accepts only the next number. Direction prefixes prevent reflecting status as commands. Nonces bind frames to one connection. Auth failure, malformed/replayed frames or connection loss drops the session. These frames have integrity/authentication but are not encrypted; Wi-Fi network security provides link encryption. Do not describe this as TLS. Wi-Fi credentials and pairing keys never cross this TCP protocol.

The firmware accepts one authenticated network owner and refuses it while a recent USB controller heartbeat is active. Network ownership blocks USB movement commands, while USB Stop and status remain available. Existing 400 ms joystick-update and 800 ms heartbeat limits remain in firmware. Network reads have a per-loop budget; writes use nonblocking socket send and disconnect on backpressure. The bridge uses the existing freshness, gesture and browser-lease checks for either transport. These software paths still need physical loss/stopping tests.

## Recovery and limitations

The ESP32 chip reports empty discovery and offers USB provisioning/manual address settings. Allow Codex Local Network access, join the same network, and avoid guest networks that isolate clients. Wrong keys require USB pairing. If another controller owns the rig, disconnect it first. No full-subnet port scan runs.

The bridge stays loopback-only. This implementation does not make the web app available to arbitrary phones on the LAN. Camera passwords, Wi-Fi passwords and rig keys must stay out of captures and support exports.
