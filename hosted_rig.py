"""Local, explicitly approved use of one Wi-Fi socket by the hosted client."""
import secrets
import time


class SiteRig:
    def __init__(self, bridge):
        self.bridge = bridge
        self.port = self.lease = None

    def pair(self, payload):
        b = self.bridge
        with b.lock:
            b.connect_wifi(payload.get('host'), payload.get('id'))
            self.port, self.lease = b.port, secrets.token_urlsafe(24)
            return {'lease': self.lease}

    def request(self, payload):
        b = self.bridge
        with b.lock:
            if (not self.port or b.port is not self.port or b.transport != 'wifi'
                    or payload.get('lease') != self.lease):
                if self.lease and payload.get('lease') == self.lease and b.port is None and b.error:
                    raise ValueError(b.error)
                raise ValueError('Wi-Fi session ended. Choose Connect Wi-Fi and select the rig again.')
            path = payload.get('path')
            if path == 'disconnect':
                self.port = self.lease = None
                b.disconnect()
                return {}
            if path == '/api/state':
                return dict(transport='wifi', usb=b.usb, board=b.board.copy(),
                            board_age=time.monotonic()-b.updated if b.updated else None, error=b.error)
            body = payload.get('body', {})
            age = time.time()*1000 - payload.get('at', 0)
            if not isinstance(body, dict):
                raise ValueError('Invalid control.')
            if not -10 <= age <= 250 and body.get('action' if path == '/api/action' else 'kind') not in ('stop', 'end'):
                raise ValueError('Control expired. Release and try again.')
            if path == '/api/action' and body.get('action') in ('stop','heartbeat','connect_gimbal','disconnect_gimbal'):
                b.action(body['action'])
            elif path in ('/api/joystick','/api/base') and body.get('kind') in ('start','end','stop','update'):
                (b.joystick if path == '/api/joystick' else b.base_remote.action)(body)
            else:
                raise ValueError('This action is unavailable over Wi-Fi.')
            return {}
