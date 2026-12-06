# Local-network rig connection

The ESP32 joins the user's existing 2.4 GHz Wi-Fi in station mode. The laptop and Blackmagic phone stay on that network. The controller is hosted at [OpenRig](https://openrig-cd7c9.web.app/). For local Wi-Fi control, its approval panel connects to the paired Mac bridge at `127.0.0.1:8766`. The ESP32 does not serve the planner or relay video. SRT continues directly from the phone to the laptop. Networks with client isolation can block both discovery and connections.

## Operator flow

1. For an existing OpenRig, turn off all external power and use USB only. The hosted **Upgrade** panel shows the current application and preserves the board’s settings.
2. First pair this Mac through its local bridge. Start the bridge, open its local controller at `http://127.0.0.1:8766`, connect the rig by USB and use **Add Wi-Fi network → Save and join**. Wait for the rig to join its 2.4 GHz network.
3. Disconnect the USB session and unplug the cable before switching on motor power. In the hosted controller on the same Mac, use **OpenRig → Connect Wi-Fi**, select the paired rig and click **Allow control**. Wait for fresh rig readings.
4. Open **Remote Control → Live base** for manual operation. See the hosted **Help** tab for cloud pairing, gimbal connection and firmware recovery.

The December 5 bench verification below covers a real paired rig and the hosted connection panel. Testing simultaneous video and battery-powered motion is a separate step.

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

## Local reports and recovery in v52

The port and HMAC handshake are unchanged. After seeing `lan_values_v1` in an authenticated status object, the bridge can send the signed command `LAN_VALUES 1`. The rig then sends one full object defining the field order. Subsequent frames can carry a JSON array containing every current value. A change of field layout triggers a new full object. Values never depend on an earlier sample. The decoder, sequence numbers and layout are scoped to one authenticated socket. Older peers continue using JSON objects.

Starting with v51, a bridge seeing `lan_udp_v1` may bind a local UDP port and request `LAN_UDP <port>` over authenticated TCP. This adds one-way telemetry. A datagram contains `sequence|layout|values|MAC`. The MAC uses the separate `u|` direction prefix, both TCP session nonces and the entire body. The layout identifier is 64-bit FNV-1a over each ASCII field name followed by a zero byte. The receiver checks the peer IP, MAC, current layout and sequence, and uses device uptime to discard older samples from either channel. The board sends to its TCP peer only. There is no UDP command receiver on the rig. No movement goes over UDP.

The bridge acknowledges recent verified datagrams over TCP. While these acknowledgements arrive, the rig limits redundant TCP status to a report approximately every 750 ms in v52. If confirmations stop for 1.8 seconds, it automatically resumes the faster TCP stream and probes UDP approximately once a second. The board reports the negotiated port, datagrams sent, missed sends and last send error in `lan_datagrams`. The Mac journal records accepted TCP and UDP samples, received datagrams and rejected datagrams in `local_frames`. A new layout always travels in a signed full TCP object. A missing datagram never holds up the next one, and losing the command socket still ends the session.

An authenticated local owner pauses Firebase socket traffic. A discovery request, unpaired client or failed handshake cannot interrupt cloud ownership. The rig uses a small preallocated handshake buffer and acquires the full status buffer after authentication. The cloud worker may reconnect three seconds after local ownership ends. Opening a local session never resumes a previous gesture.

The Mac uses rig uptime to estimate how long a sample was delayed in transit. A burst of old TCP data cannot refresh manual control. The bridge journal includes arrival gaps and estimated sample delay for gaps of at least 500 ms. A late release for its matching gesture remains valid. A late start or update is rejected. If the bridge loses the socket, the hosted page releases the session and re-enables **Connect Wi-Fi**. It does not resume motion automatically.

## December 5 demo and bench verification

The Mac authenticated seven times during the demo. Four sessions ended after feedback stopped arriving, two after the rig closed the socket and one with a peer reset. The device stored four status-send timeouts at around 2.5 seconds. The Mac journal showed as little as 908 bytes of free byte-addressable heap. Firebase was still running during local control. The logs also contain encoder gaps. None of the recorded stop reasons identified an encoder as the cause of a network disconnect.

Replaying all 1,744 recorded status objects through the compact encoder preserved every value. The original reports ranged from 3,688 to 3,914 bytes, and their compact equivalents ranged from 1,002 to 1,272 bytes, excluding the signed envelope. On USB-only power, `tools/check-local-bridge.py 190 --check-ble` exercises the production loopback pairing and status endpoints, verifies the rig boot and wheel counters, sends page heartbeats and requests one BLE connection without commanding movement. It releases the test session at exit.


To review a field run, use `python3 tools/score-local-bridge.py JOURNAL`. It separates authenticated sessions so time spent intentionally disconnected does not inflate report gaps. For an isolated bench run with the head powered, use `.venv/bin/python tools/check-local-bridge.py 210 --warm-cloud --require-head`. Adding `--max-gap-ms 500` grades interactive feedback separately from keeping the socket open. To exercise fallback on the bench, run `.venv/bin/python tools/check-local-fallback.py`.

On December 5, 2026, v52 ran on the physical rig with the battery disconnected. Firebase was already online before the Mac authenticated. The local session ran for 210 seconds without disconnecting. The gimbal reported fresh status for the final 193 seconds. Wheel pulse counters did not change, and the board reported zero new failed allocations. The Mac bridge received 1,619 distinct reports. Its 95th-percentile interval was 309 ms. The polling controller saw feedback as old as 2.25 seconds and the bridge recorded three page-heartbeat expirations. This is a connection pass and a failure of the 500 ms interactive target.

In a separate hardware check, closing just the Mac's UDP receiver left the authenticated TCP session intact. The rig resumed regular TCP reporting, with 46 samples in the final five seconds and a median interval of 109 ms. A separate simultaneous ping comparison during the v50 testing lost 46 of 320 replies from the rig and zero of 320 replies from the router. Ping loss alone does not identify the faulty radio or access point. Tests did not exercise battery-powered driving.

On the final Mac bridge, a second stationary run held the connection for 95 seconds. The longest interval between fresh readings was 605 ms, above the 500 ms acceptance limit, and this time the rig did not rediscover the powered gimbal. Closing the UDP receiver in a separate repeat produced 47 TCP samples in five seconds on the same authenticated socket, with a median interval of 107 ms. Since the rig was already close to the access point, repeat the stationary test on a different 2.4 GHz network to isolate the remaining delay.

The local bridge and the website can be updated separately. The same v52 application tested on the rig was promoted to the public USB installer. Future firmware releases follow the [Hosting release procedure](../hosting/README.md#publish-a-release).
