"""Loopback-only web controller. BLE runs on the main asyncio thread."""
import asyncio
import json
import secrets
import signal
import threading
import time
from urllib.parse import urlsplit, parse_qs
from cube_tags import specification, layout, package
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from controller_backend import Controller
from vision import Vision
from native_capture import NativeCapture, cameras
from usb_exposure import USBExposure
from axis_probe import start_probe
from range_survey import start_survey
from speed_probe import start_speed

HOST, PORT = '127.0.0.1', 8765
ROOT = Path(__file__).parent / 'web'

async def main():
    controller = Controller()
    vision = Vision()
    usb_exposure = USBExposure()
    vision_lock = threading.RLock()
    loop = asyncio.get_running_loop()
    def publish_native(result):
        def apply():
            result_copy=dict(result)
            result_copy['control_at_processing_end']=dict(pan=controller.live_value,tilt=controller.live_tilt,phase=controller.phase)
            controller.tracking_observation=dict(time=loop.time()-max(0,(time.time()*1000-result.get('capture_epoch_ms',time.time()*1000))/1000),pose=result_copy)
            if result.get('sequence') is not None:controller.journal.add('vision_track',**result_copy)
        loop.call_soon_threadsafe(apply)
    native=NativeCapture(vision,vision_lock,publish_native)
    def vision_request(action,data):
        if data.get('native') is True and action in ('sample','adopt','reuse_profile'):
            data={**data,**native.frame_data()}
        with vision_lock:return vision.request(action,data)
    done = asyncio.Event()
    token = secrets.token_urlsafe(32)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def reply(self, code, value, content_type='application/json'):
            data = json.dumps(value).encode() if content_type == 'application/json' else value
            self.send_response(code)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self' http://127.0.0.1:8766; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)
        def allowed(self):
            return self.headers.get('Host') == f'{HOST}:{PORT}'
        def do_GET(self):
            if not self.allowed():
                return self.reply(403, {'error':'Use http://127.0.0.1:8765'})
            request = urlsplit(self.path)
            if request.path.startswith('/api/native/'):
                try:
                    if request.path=='/api/native/cameras':return self.reply(200,{'cameras':cameras()})
                    if request.path=='/api/native/status':return self.reply(200,native.snapshot(int(parse_qs(request.query).get('after',['0'])[0]),parse_qs(request.query).get('session',[None])[0]))
                    if request.path=='/api/native/frame':
                        query=parse_qs(request.query)
                        packet=native.preview_packet(int(query.get('after',['0'])[0]),query.get('session',[None])[0])
                        return self.reply(200 if packet else 204,packet or b'','application/octet-stream')
                    if request.path=='/api/native/preview':
                        jpg=native.preview(int(parse_qs(request.query).get('sequence',['0'])[0]),parse_qs(request.query).get('session',[None])[0])
                        return self.reply(200,jpg,'image/jpeg') if jpg else self.reply(404,{'error':'Preview expired; request the newest frame.'})
                    return self.reply(404,{'error':'Unknown native endpoint'})
                except Exception as exc:return self.reply(400,{'error':str(exc)})
            if request.path in ('/api/cube/preview', '/api/cube/download'):
                try:
                    if len(request.query) > 512:
                        raise ValueError('Too many parameters. Reset the generator inputs.')
                    params = {k: v[-1] for k, v in parse_qs(request.query).items()}
                    if request.path.endswith('/preview'):
                        return self.reply(200, layout(specification(params)))
                    doc, archive = package(params)
                    return self.reply(200, archive, 'application/zip')
                except (ValueError, TypeError) as exc:
                    return self.reply(400, {'error': str(exc)})
            if self.path == '/api/state':
                async def snapshot():
                    return dict(controller.snapshot(), token=token)
                return self.reply(200, asyncio.run_coroutine_threadsafe(snapshot(), loop).result(5))
            if self.path == '/targets.pdf':
                return self.reply(200, (ROOT.parent/'output/pdf/gimbal-tracking-targets.pdf').read_bytes(), 'application/pdf')
            paths = {'/recovery.js':'recovery.js', '/cube-tags':'cube-tags.html', '/cube-tags.js':'cube-tags.js', '/cube-tags.css':'cube-tags.css', '/':'index.html', '/app.js':'app.js', '/camera-exposure.js':'camera-exposure.js', '/native-camera.js':'native-camera.js', '/overlay-hold.js':'overlay-hold.js', '/frame-clock.js':'frame-clock.js', '/tracking.js':'tracking.js', '/positioning.js':'positioning.js', '/axis-controls.js':'axis-controls.js', '/timeline.js':'timeline.js', '/style.css':'style.css'}
            if self.path not in paths:
                return self.reply(404, {'error':'Not found'})
            name = paths[self.path]
            mime = {'html':'text/html; charset=utf-8','js':'text/javascript','css':'text/css'}[name.split('.')[-1]]
            self.reply(200, (ROOT/name).read_bytes(), mime)
        def do_POST(self):
            if not self.allowed() or self.headers.get('Origin') != f'http://{HOST}:{PORT}' or self.headers.get('X-Control-Token') != token:
                return self.reply(403, {'error':'Reload this local controller page to reconnect securely.'})
            try:
                length = int(self.headers.get('Content-Length', 0))
                if not 0 <= length <= (2100000 if self.path.startswith('/api/vision/') else 2048):
                    raise ValueError('Request too large')
                data = json.loads(self.rfile.read(length) or b'{}')
                if not isinstance(data, dict):
                    raise ValueError('Expected a command object')
                async def dispatch():
                    if self.path == '/api/system/shutdown':
                        await controller.stop()
                        await controller.disconnect()
                        await asyncio.to_thread(native.stop)
                        loop.call_later(.5, done.set)
                        return {'ok': True}
                    if self.path.startswith('/api/native/'):
                        return await asyncio.to_thread(native.request,self.path.rsplit('/',1)[1],data)
                    if self.path.startswith('/api/camera/exposure/'):
                        return await asyncio.to_thread(usb_exposure.request,self.path.rsplit('/',1)[1],data)
                    if self.path.startswith('/api/vision/'):
                        action = self.path.rsplit('/',1)[1]
                        import time
                        received_ms = time.time()*1000
                        result = await asyncio.to_thread(vision_request, action, data)
                        result['control_at_processing_end'] = dict(pan=controller.live_value,tilt=controller.live_tilt,phase=controller.phase)
                        result['received_epoch_ms'] = received_ms
                        result['processed_epoch_ms'] = time.time()*1000
                        controller.journal.add('vision_'+action, **result)
                        if action == 'track':
                            controller.tracking_observation = dict(time=loop.time(), pose=result)
                        elif action in ('target','reference','select','solve','adopt','reuse_profile'):
                            controller.tracking_observation = dict(time=loop.time(), pose={'valid':False,'message':'Waiting for a fresh pose after target/reference change.'})
                        return result
                    if self.path == '/api/connect': await controller.connect()
                    elif self.path == '/api/disconnect': await controller.disconnect()
                    elif self.path == '/api/move': await controller.move(data)
                    elif self.path == '/api/live/start': await controller.start_live(data)
                    elif self.path == '/api/live/update': await controller.update_live(data)
                    elif self.path == '/api/pan/read': await controller.read_pan()
                    elif self.path == '/api/axis/speed': await start_speed(controller.positioner,data)
                    elif self.path == '/api/axis/survey': await start_survey(controller.positioner,data)
                    elif self.path == '/api/orientation/probe':
                        from orientation_switch import start_switch
                        await start_switch(controller.positioner)
                    elif self.path == '/api/axis/start': await start_probe(controller.positioner,data)
                    elif self.path == '/api/position/start': await controller.positioner.start(data)
                    elif self.path == '/api/position/heartbeat': await controller.positioner.heartbeat(data)
                    elif self.path == '/api/position-probe': await controller.probe_position(data)
                    elif self.path == '/api/diagnostics': await controller.read_diagnostics()
                    elif self.path == '/api/stop': await controller.stop()
                    else: raise ValueError('Unknown command')
                    return controller.snapshot()
                result = asyncio.run_coroutine_threadsafe(dispatch(), loop).result(50)
                self.reply(200, result)
            except Exception as exc:
                loop.call_soon_threadsafe(controller.log, 'error', f'Command rejected or failed: {exc}')
                self.reply(400, {'error':str(exc)})
    server = ThreadingHTTPServer((HOST,PORT),Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, done.set)
    print(f'Open http://{HOST}:{PORT}\nEvidence: {controller.journal.path}', flush=True)
    try:
        await done.wait()
    finally:
        await asyncio.to_thread(native.stop)
        await controller.disconnect()
        server.shutdown()

if __name__ == '__main__':
    asyncio.run(main())
