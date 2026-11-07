"""Loopback recovery service. Remains available when the motion backend is stopped."""
import json
import secrets
import subprocess
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORIGIN = 'http://127.0.0.1:8765'
TOKEN = secrets.token_urlsafe(32)
LOCK = threading.Lock()


def backend_state():
    try:
        with urllib.request.urlopen(ORIGIN + '/api/state', timeout=2) as response:
            return json.load(response)
    except (OSError, ValueError):
        return None


def start_backend():
    if backend_state() is not None:
        return
    (ROOT / 'runs').mkdir(exist_ok=True)
    with (ROOT / 'runs/backend-console.log').open('ab') as log:
        process = subprocess.Popen([str(ROOT / '.venv/bin/python'), str(ROOT / 'controller_server.py')], cwd=ROOT, stdout=log, stderr=log, start_new_session=True)
    for _ in range(40):
        if backend_state() is not None:
            return
        if process.poll() is not None:
            raise RuntimeError('Backend could not start. Open runs/backend-console.log for details; free port 8765 if another app occupies it, then retry Start backend.')
        time.sleep(.25)
    raise RuntimeError('Backend is still starting. Wait a few seconds and retry Start backend.')


def restart_backend():
    state = backend_state()
    if state is not None:
        request = urllib.request.Request(ORIGIN + '/api/system/shutdown', data=b'{}', headers={'Origin': ORIGIN, 'X-Control-Token': state['token'], 'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, timeout=15) as response:
            json.load(response)
        for _ in range(60):
            if backend_state() is None:
                break
            time.sleep(.25)
        else:
            raise RuntimeError('Backend is still shutting down. Stop movement and disconnect the gimbal, then retry Restart backend.')
    start_backend()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def allowed(self):
        return self.headers.get('Host') == '127.0.0.1:8766' and self.headers.get('Origin') == ORIGIN

    def reply(self, code, value):
        body = json.dumps(value).encode()
        self.send_response(code)
        if self.allowed():
            self.send_header('Access-Control-Allow-Origin', ORIGIN)
            self.send_header('Vary', 'Origin')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type, X-Launcher-Token')
            self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Content-Type', 'application/json')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.reply(200 if self.allowed() else 403, {})

    def do_GET(self):
        if not self.allowed() or self.path != '/status':
            return self.reply(403, {'error': 'Open Motion lab to use recovery controls.'})
        self.reply(200, {'token': TOKEN, 'busy': LOCK.locked()})

    def do_POST(self):
        if not self.allowed() or self.headers.get('X-Launcher-Token') != TOKEN:
            return self.reply(403, {'error': 'Reconnect to the launcher and retry.'})
        if self.path not in ('/start', '/restart'):
            return self.reply(404, {'error': 'Unknown recovery action.'})
        if not LOCK.acquire(blocking=False):
            return self.reply(409, {'error': 'Recovery is already running. Wait for backend status to return.'})
        try:
            (restart_backend if self.path == '/restart' else start_backend)()
            self.reply(200, {'ok': True})
        except Exception as exc:
            self.reply(503, {'error': str(exc)})
        finally:
            LOCK.release()


if __name__ == '__main__':
    server = ThreadingHTTPServer(('127.0.0.1', 8766), Handler)
    threading.Thread(target=start_backend, daemon=True).start()
    print('Motion lab launcher ready on 127.0.0.1:8766', flush=True)
    server.serve_forever()
