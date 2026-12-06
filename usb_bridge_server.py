"""Loopback web UI -> USB -> ESP32. This process never opens Bluetooth."""
import argparse
import atexit
from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from bridge_paths import DATA
import secrets
import re
import threading
import time
from urllib.parse import urlsplit

from base_remote import BaseRemote
from measurements import MeasurementService
from rig_network import LocalSampleClock
from rig_network import RigSocket, discover, provision
from feedback_store import read_notes, save_note
from video_receiver import VideoReceiver, local_addresses

import serial
from serial.tools import list_ports

ROOT = Path(__file__).resolve().parent
MAX_JOYSTICK_SPEED = 480


def usb_ports():
    return [{"path": p.device, "label": p.description or p.device}
            for p in list_ports.comports() if p.vid is not None]


class Bridge:
    def __init__(self):
        self.lock = threading.RLock()
        self.discovery_lock = threading.Lock()
        self.discovered_ports = []
        self.next_discovery = 0.0
        self.base_remote = BaseRemote(self)
        self.measurements = MeasurementService(DATA / ".measurements" / "library.json")
        self.transport = "usb"
        self.port = None
        self.port_path = ""
        self.usb = "disconnected"
        self.error = ""
        self.board = {}
        self.updated = 0.0
        self.browser_seen = 0.0
        self.last_move = 0.0
        self.hold = None
        self.release_until = 0.0
        self.closed_holds = deque(maxlen=256)
        self.events = deque(maxlen=60)
        self.stop_event = threading.Event()
        self.journal = DATA / "runs" / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-usb-web.jsonl")
        self.journal.parent.mkdir(exist_ok=True)
        threading.Thread(target=self._watchdog, daemon=True).start()

    def event(self, message):
        row = {"time": datetime.now().strftime("%H:%M:%S"), "message": message}
        self.events.appendleft(row)
        self.record({"event": message})

    def record(self, data):
        with self.journal.open("a") as f:
            f.write(json.dumps({"time": datetime.now(timezone.utc).isoformat(), **data}) + "\n")

    def snapshot(self):
        # Device discovery can block in the OS. Snapshot motor and heartbeat
        # state after discovery, keeping the control lock available throughout.
        with self.discovery_lock:
            if time.monotonic() >= self.next_discovery:
                self.discovered_ports = usb_ports()
                self.next_discovery = time.monotonic() + 1
            ports = list(self.discovered_ports)
        with self.lock:
            age = time.monotonic() - self.updated if self.updated else None
            return {"transport": self.transport, "usb": self.usb, "port": self.port_path, "error": self.error,
                    "board": self.board.copy(), "board_age": age,
                    "events": list(self.events), "ports": ports, "journal": str(self.journal)}

    def _write(self, command):
        if self.port is None:
            raise ValueError("ESP32 is disconnected. Open the ESP32 status chip and connect a rig.")
        try:
            self.port.write((command + "\n").encode("ascii"))
        except (serial.SerialException, serial.SerialTimeoutException, OSError) as exc:
            self._lost(str(exc))
            raise ValueError("Rig communication failed. Open the ESP32 chip and reconnect the selected transport.") from exc

    def _lost(self, detail):
        self.base_remote.hold = None
        self.measurements.disconnect()
        if self.hold:
            self.closed_holds.append(self.hold['gesture'])
            self.hold = None
        old, self.port = self.port, None
        if old:
            old.close()
        self.usb = "error"
        self.board = {}
        self.error = ("Wi-Fi connection lost. Check that the rig and laptop are on the same network, then reconnect from the ESP32 chip." if self.transport == "wifi" else "USB connection lost. Reconnect the ESP32 cable, then connect from the ESP32 chip.") + " If the gimbal keeps moving, power it off."
        if self.transport == "wifi":
            self.error = f"Local Wi-Fi stopped reporting ({detail}). Release the controls, check the Wi-Fi icon on the rig, then choose OpenRig → Connect Wi-Fi."
        self.event(f"{self.transport.upper()} connection lost: {detail}")

    def connect(self, path):
        with self.lock:
            if self.port:
                raise ValueError("ESP32 is already connected. Disconnect USB before choosing another port.")
            if path not in {p["path"] for p in usb_ports()}:
                raise ValueError("That USB port is no longer available. Refresh ports and choose the ESP32.")
            try:
                port = serial.Serial(port=None, baudrate=115200, timeout=0.2, write_timeout=0.2, exclusive=True)
                port.dtr = False
                port.rts = False
                port.port = path
                port.open()
                port.reset_input_buffer()
            except (OSError, serial.SerialException) as exc:
                self.usb = "error"
                self.error = "Cannot open USB. Close Arduino Serial Monitor or other serial tools, then retry Connect ESP32."
                raise ValueError(self.error) from exc
            self.transport = "usb"
            self.port = port
            self.port_path = path
            self.usb = "connecting"
            self.error = ""
            self.board = {}
            self.updated = 0
            self.browser_seen = 0
            self.event("USB opened; checking ESP32 firmware.")
            threading.Thread(target=self._read, args=(port,), daemon=True).start()
            self._write("HELLO")

    def connect_wifi(self, host, identity):
        with self.lock:
            if self.port:
                raise ValueError("Disconnect the current rig before changing transport.")
            try:
                port = RigSocket(host, identity)
            except (OSError, ValueError) as exc:
                raise ValueError("Wi-Fi connection failed. Check the rig address, USB pairing, same network and Local Network permission. " + str(exc)) from exc
            self.transport = "wifi"
            self.port = port
            self.port_path = host
            self.usb = "connecting"
            self.error = ""
            self.board = {}
            self.updated = self.browser_seen = 0
            self.event("Authenticated Wi-Fi connection; checking firmware status.")
            threading.Thread(target=self._read, args=(port,), daemon=True).start()
            self._write("HELLO")

    def _read(self, port):
        sample_clock = LocalSampleClock()
        previous_arrival = None
        values_requested = False
        started = time.monotonic()
        pending = b""
        try:
            while True:
                with self.lock:
                    if self.port is not port:
                        return
                data = port.read(1024)
                pending += data
                if len(pending) > 8192:
                    pending = pending[-4096:]
                while b"\n" in pending:
                    line, pending = pending.split(b"\n", 1)
                    # Boot ROM output can precede the first JSON record.
                    telemetry_start = line.find(b'{"telemetry":')
                    if telemetry_start >= 0:
                        with self.lock:
                            if self.port is not port:return
                            try:
                                frame=json.loads(line[telemetry_start:])
                                ack=self.measurements.ingest(frame)
                                if ack:self._write('TEACH_RESULT '+str(ack['event'])+(' SAVED' if ack['saved'] else 'REJECTED'))
                                self.record({'telemetry':frame})
                            except (ValueError,TypeError,KeyError):
                                self.measurements.sessions['hardware'].invalidate('Invalid telemetry. Check firmware and reconnect.')
                        continue
                    start = line.find(b'{"protocol":')
                    if start < 0:
                        continue
                    try:
                        message = json.loads(line[start:])
                    except (ValueError, UnicodeError):
                        continue
                    if not isinstance(message, dict) or message.get("protocol") not in (1, 2, 3) or "gimbal" not in message:
                        continue
                    with self.lock:
                        if self.port is not port:
                            return
                        if self.transport == 'wifi' and not values_requested and message.get('lan_values_v1') is True:
                            self._write('LAN_VALUES 1')
                            values_requested = True
                            if message.get('lan_udp_v1') is True:
                                dest = port.udp_port()
                                if dest:self._write(f'LAN_UDP {dest}')
                        if self.transport == 'wifi' and values_requested and port.ack_due(time.monotonic()):
                            self._write('LAN_UDP_ACK')
                        previous = self.board
                        if self.usb != "connected":
                            self.event("ESP32 connected over " + self.transport + ".")
                        self.usb = "connected"
                        self.error = ""
                        self.board = message
                        arrived = time.monotonic()
                        self.updated = sample_clock.sample(message["uptime_ms"], arrived) if self.transport == "wifi" and "uptime_ms" in message else arrived
                        row = {"state": message}
                        if self.transport == "wifi" and previous_arrival is not None:
                            gap = round((arrived-previous_arrival)*1000)
                            queue_age = round((arrived-self.updated)*1000)
                            if max(gap,queue_age) >= 500:
                                row["local_timing"] = {"arrival_gap_ms": gap, "sample_delay_ms": queue_age,
                                    "page_heartbeat_age_ms": round((arrived-self.browser_seen)*1000) if self.browser_seen else None}
                        if self.transport == "wifi" and values_requested:
                            row["local_frames"] = [port.tcp_samples, port.udp_samples, port.udp_received, port.udp_rejected]
                        previous_arrival = arrived
                        self.record(row)
                        if previous.get("gimbal") != message["gimbal"]:
                            self.event("Gimbal: " + message["gimbal"] + ".")
                        if message.get("moving") and not previous.get("moving"):
                            self.event("Motion started.")
                        if previous.get("moving") and not message.get("moving"):
                            self.event("Motion ended; sending stop requests.")
                        if message.get("error") and message.get("error") != previous.get("error"):
                            self.event(message["error"])
                with self.lock:
                    if self.port is not port:
                        return
                    if self.usb == "connecting" and time.monotonic() - started > 6:
                        self._lost("No bridge firmware handshake. Flash firmware/gimbal_usb_bridge and reconnect.")
                        self.error = "ESP32 did not identify as the USB bridge. Reset it and reconnect. If this repeats, flash the gimbal_usb_bridge firmware."
                        return
        except (serial.SerialException, OSError, TypeError) as exc:
            with self.lock:
                if self.port is port:
                    self._lost(str(exc))

    def end_hold(self, gesture=None, smooth=False):
        if gesture and gesture not in self.closed_holds:
            self.closed_holds.append(gesture)
        if self.hold and (gesture is None or gesture == self.hold['gesture']):
            self.closed_holds.append(self.hold['gesture'])
            wire_id = self.hold['id']
            self.hold = None
            self.release_until = time.monotonic()+.4
            if self.port:
                self._write(f'JEND {wire_id}' if smooth else ('JSTOP' if self.board.get('firmware')=='base-remote-v1' else 'STOP'))

    def joystick(self, data):
        with self.lock:
            gesture = data.get('gesture')
            if not isinstance(gesture, str) or not re.fullmatch(r'[a-zA-Z0-9-]{1,64}', gesture):
                raise ValueError('Invalid joystick gesture. Release and try again.')
            kind = data.get('kind')
            if kind == 'stop':
                self.end_hold()
                if self.port:self._write('JSTOP' if self.board.get('firmware')=='base-remote-v1' else 'STOP')
                return
            if kind == 'end':
                self.end_hold(gesture, smooth=data.get('smooth') is True)
                return
            now = time.monotonic()
            if self.usb != 'connected' or self.board.get('protocol') != 3:
                raise ValueError('Connect the ESP32 with joystick firmware first.')
            if (self.board.get('gimbal') != 'connected' or not self.board.get('gimbal_status_fresh', self.board.get('status_fresh'))
                    or now-self.updated > 1.5 or now-self.browser_seen > 1):
                self.end_hold()
                raise ValueError('Joystick paused: connection or status is stale. Release and reconnect if needed.')
            if gesture in self.closed_holds:
                raise ValueError('This hold has ended. Release and press the joystick again.')
            if kind == 'start' and self.board.get('teach_active'):
                raise ValueError('On-rig teaching owns motion. Use Stop to cancel first.')
            if kind == 'start':
                if now < self.release_until or self.hold or self.board.get('gimbal_moving', self.board.get('moving')) or self.board.get('gimbal_stopping', self.board.get('stopping')):
                    raise ValueError('Wait for motion to stop, then press the joystick again.')
                accel, decel, limit = data.get('acceleration_ms',600), data.get('deceleration_ms',800), data.get('max_speed',20)
                if any(type(v) is not int or not 0 <= v <= 3000 for v in (accel,decel)) or type(limit) is not int or not 1 <= limit <= MAX_JOYSTICK_SPEED:
                    raise ValueError('Ramp times must be 0–3 seconds and speed 1–480. Release and try again.')
                wire_id = secrets.randbelow(2**31-1)+1
                self.hold = {'gesture':gesture, 'id':wire_id, 'sequence':0, 'updated':now, 'limit':limit}
                self._write('HEARTBEAT')
                self._write(f'JSTART {wire_id} {accel} {decel} {limit}')
                self.event('Joystick hold started.')
                return
            if kind != 'update' or not self.hold or self.hold['gesture'] != gesture:
                raise ValueError('Joystick hold is no longer active. Release and press again.')
            if now-self.hold['updated'] > .4:
                self.end_hold()
                raise ValueError('Joystick updates timed out. Release and press again.')
            seq, pan, tilt = data.get('sequence'), data.get('pan'), data.get('tilt')
            if type(seq) is not int or seq <= self.hold['sequence']:
                raise ValueError('Out-of-order joystick update ignored.')
            if any(type(v) is not int or abs(v)>MAX_JOYSTICK_SPEED for v in (pan,tilt)) or pan*pan+tilt*tilt>self.hold['limit']**2:
                self.end_hold()
                raise ValueError('Joystick speed exceeds the test limit. Release and try again.')
            self.hold['sequence']=seq
            self.hold['updated']=now
            self._write(f"J {self.hold['id']} {seq} {pan} {tilt}")

    def action(self, action):
        with self.lock:
            if self.usb != "connected":
                raise ValueError("Connect the ESP32 over USB first.")
            if action == "heartbeat":
                self.browser_seen = time.monotonic()
                return
            commands = {"connect_gimbal": "CONNECT", "disconnect_gimbal": "DISCONNECT",
                        "stop": "STOP", "pan_left": "PAN_LEFT", "pan_right": "PAN_RIGHT"}
            if action not in commands:
                raise ValueError("Unknown action. Reload the page.")
            if action.startswith("pan_") and self.board.get("teach_active"):
                raise ValueError("On-rig teaching owns motion. Use Stop to cancel first.")
            if action.startswith("pan_"):
                now = time.monotonic()
                if (self.board.get("gimbal") != "connected" or not self.board.get("gimbal_status_fresh", self.board.get("status_fresh"))
                        or now - self.updated > 1.5 or now - self.browser_seen > 1
                        or self.board.get("gimbal_moving", self.board.get("moving")) or self.board.get("gimbal_stopping", self.board.get("stopping")) or now - self.last_move < 1):
                    raise ValueError("Pan is unavailable. Wait for fresh status and the current move to finish, then try again.")
                self.last_move = now
                self._write("HEARTBEAT")
            if action in ('stop', 'disconnect_gimbal'):
                self.base_remote.end()
                self.end_hold()
            self._write(commands[action])
            self.event({"pan_left": "Requested a 0.5-second pan left.", "pan_right": "Requested a 0.5-second pan right.",
                        "stop": "Stop requested.", "connect_gimbal": "Looking for SX3S-B4R2WR.",
                        "disconnect_gimbal": "Disconnect requested; stopping first."}[action])

    def _watchdog(self):
        lease_active = False
        while not self.stop_event.wait(0.2):
            with self.measurements.lock:
                self.measurements.update_demo()
            with self.lock:
                if self.usb != "connected":
                    lease_active = False
                    continue
                try:
                    self.base_remote.watchdog()
                    if self.hold and time.monotonic()-self.hold['updated'] > .4:
                        self.end_hold()
                        self.event('Joystick updates expired; release and press again.')
                    if time.monotonic() - self.browser_seen < 1:
                        self._write("HEARTBEAT")
                        lease_active = True
                    elif lease_active:
                        if not self.board.get("teach_active"):
                            self._write("STOP")
                        lease_active = False
                        self.event("Page heartbeat expired; on-rig teaching retained." if self.board.get("teach_active") else "Page heartbeat expired; stop requested.")
                    if time.monotonic() - self.updated > 3:
                        self._write("STOP")
                        self._lost("ESP32 state updates stopped.")
                except ValueError:
                    pass

    def disconnect(self):
        self.measurements.disconnect()
        with self.lock:
            self.base_remote.end()
            self.end_hold()
            if self.port:
                try:
                    self._write("STOP")
                    self._write("DISCONNECT")
                except ValueError:
                    pass
                if self.port:
                    self.port.close()
                    self.port = None
            self.usb = "disconnected"
            self.board = {}
            self.error = ""
            self.event("USB disconnected; requested gimbal stop and disconnect.")

    def close(self):
        self.stop_event.set()
        self.disconnect()


def make_handler(bridge, token, port_number, video=None):
    from hosted_rig import SiteRig
    site = SiteRig(bridge)
    expected = f"127.0.0.1:{port_number}"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def respond(self, status, body, kind="application/json", headers=None):
            content = json.dumps(body).encode() if kind == "application/json" else body
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for name, value in (headers or {}).items():
                self.send_header(name,str(value))
            self.end_headers()
            self.wfile.write(content)

        def allowed(self):
            return self.headers.get("Host") == expected

        def do_GET(self):
            if not self.allowed():
                return self.respond(403, {"error": "Open the control page using its 127.0.0.1 address."})
            path = urlsplit(self.path).path
            if path.startswith("/api/video"):
                if self.headers.get("X-Session-Token") != token:
                    return self.respond(403, {"error": "Reload the page to renew the video session."})
                if video is None:
                    return self.respond(503, {"error": "Restart the bridge to enable the video receiver."})
                if path == "/api/video":
                    return self.respond(200, video.status())
                if path == "/api/video/addresses":
                    return self.respond(200, {"addresses": local_addresses()})
                if path == "/api/video/frame":
                    frame, number, age_ms = video.preview_frame()
                    return self.respond(200 if frame else 204, frame, "image/jpeg", {"X-Frame-Number":number,"X-Frame-Age-Ms":age_ms})
                return self.respond(404, {"error": "Unknown video request."})
            if path == "/api/measurements/raw-library":
                if self.headers.get("X-Session-Token") != token:return self.respond(403,{"error":"Renew the session and retry."})
                file=bridge.measurements.path
                return self.respond(200,{"raw":file.read_text() if file and file.exists() else "{}"})
            if path == "/api/measurements":
                if self.headers.get("X-Session-Token") != token:return self.respond(403,{"error":"Renew the session and retry."})
                return self.respond(200,bridge.measurements.snapshot())
            if path == "/api/rigs":
                if self.headers.get("X-Session-Token") != token:
                    return self.respond(403, {"error":"Renew the connection session and retry."})
                return self.respond(200, discover())
            if path == "/api/state":
                return self.respond(200, bridge.snapshot())
            if path == "/api/session":
                return self.respond(200, {"token": token})
            if path == "/api/feedback":
                return self.respond(200, read_notes())
            if path in ("/receiver.html", "/wifi-client.html"):
                return self.respond(200, (ROOT / "usb_web" / path[1:]).read_bytes(),
                                    "text/html; charset=utf-8", {"Content-Security-Policy":
                                    "default-src 'self'; style-src 'unsafe-inline'; frame-ancestors https://openrig-cd7c9.web.app; base-uri 'none'"})
            assets = {"/": ("index.html", "text/html; charset=utf-8"),
                      "/app.js": ("app.js", "text/javascript; charset=utf-8"),
                      "/style.css": ("style.css", "text/css; charset=utf-8")}
            for name in ("studio.js", "icons.js", "feedback.js", "field-notes.mjs", "receiver.mjs", "wifi-client.mjs", "sequence.mjs", "curves.mjs", "route-view.js", "graph-editor.js", "motion.mjs", "rig-controls.js", "ui-tools.js", "camera-monitor.js", "workspace-store.mjs", "telemetry.mjs", "tracking.mjs", "cameraman.js", "connections.js", "teaching.js", "camera-track.mjs", "camera-track-editor.js", "base-live.js", "rc-input.mjs", "powera-usb.mjs", "device-ui.js", "live-gimbal.js", "held-pan-check.mjs", "gimbal-preview.mjs", "preferences.mjs"):
                assets["/" + name] = (name, "text/javascript; charset=utf-8")
            for name in ("studio.css", "tokens.css"):
                assets["/" + name] = (name, "text/css; charset=utf-8")
            assets["/live.html"] = ("live.html", "text/html; charset=utf-8")
            assets["/assets/gabarito.ttf"] = ("assets/gabarito.ttf", "font/ttf")
            if path == "/docs/APP.md":
                return self.respond(200, (ROOT / "docs" / "APP.md").read_bytes(), "text/plain; charset=utf-8")
            if path not in assets:
                return self.respond(404, {"error": "Not found"})
            file, kind = assets[path]
            source = ROOT / "usb_web" / file
            if not source.is_file():
                return self.respond(404, {"error": "This asset is unavailable in this checkout."})
            self.respond(200, source.read_bytes(), kind)

        def do_POST(self):
            if (not self.allowed() or self.headers.get("Origin") not in (None, "http://" + expected)
                    or self.headers.get("X-Session-Token") != token):
                return self.respond(403, {"error": "Session expired. Reload this page to reconnect."})
            try:
                count = int(self.headers.get("Content-Length", "0"))
                if not 0 < count <= (24576 if self.path == "/api/feedback" else 1024):
                    raise ValueError("Invalid request size.")
                payload = json.loads(self.rfile.read(count))
                if not isinstance(payload, dict):
                    raise ValueError("Invalid request.")
                if self.path == "/api/site-pair":
                    return self.respond(200, site.pair(payload))
                if self.path == "/api/site-rig":
                    return self.respond(200, site.request(payload))
                if self.path.startswith("/api/video/"):
                    if video is None:
                        raise ValueError("Restart the bridge to enable the video receiver.")
                    if self.path == "/api/video/start":
                        return self.respond(200, video.start(payload.get("address", "")))
                    if self.path == "/api/video/stop":
                        video.stop()
                        return self.respond(200, video.status())
                    raise ValueError("Unknown video action.")
                if self.path == "/api/feedback":
                    save_note(payload)
                elif self.path == "/api/measurements":
                    return self.respond(200,bridge.measurements.action(payload))
                elif self.path == "/api/provision_wifi":
                    return self.respond(200, provision(bridge,payload.get("ssid"),payload.get("password")))
                elif self.path == "/api/connect_wifi":
                    bridge.connect_wifi(payload.get("host"),payload.get("id"))
                elif self.path == "/api/connect_usb":
                    bridge.connect(payload.get("port", ""))
                elif self.path == "/api/disconnect_usb":
                    bridge.disconnect()
                elif self.path == "/api/base":
                    bridge.base_remote.action(payload)
                elif self.path == "/api/joystick":
                    bridge.joystick(payload)
                elif self.path == "/api/action":
                    bridge.action(payload.get("action", ""))
                else:
                    return self.respond(404, {"error": "Unknown action."})
                self.respond(200, {"ok": True})
            except (ValueError, TypeError) as exc:
                self.respond(409, {"error": str(exc)})
    return Handler


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    bridge = Bridge()
    atexit.register(bridge.close)
    video = VideoReceiver(secret_path=DATA / ".video" / "receiver-key")
    atexit.register(video.stop)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(bridge, secrets.token_urlsafe(32), args.port, video))
    print(f"Open Gimbal USB: http://127.0.0.1:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        video.stop()
        server.server_close()
