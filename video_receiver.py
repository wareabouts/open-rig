"""Opt-in encrypted SRT ingest. Latest preview frame stays in RAM, never recorded.

FFmpeg decodes the phone stream to bounded JPEG frames for the loopback browser.
This prototype intentionally has no audio or camera-control API.
"""
import ipaddress
import os
import re
import secrets
import shutil
import subprocess
import threading
import time


def local_addresses():
    addresses = []
    for interface in ('en0', 'en1', 'en2', 'en3'):
        try:
            value = subprocess.run(['/usr/sbin/ipconfig', 'getifaddr', interface], capture_output=True,
                                   text=True, timeout=1).stdout.strip()
            address = ipaddress.ip_address(value)
            if address.version == 4 and not address.is_loopback and str(address) not in addresses:
                addresses.append(str(address))
        except (OSError, ValueError, subprocess.TimeoutExpired):
            continue
    return addresses


def jpeg_frames(stream):
    """Split FFmpeg's MJPEG pipe without retaining more than one bounded frame."""
    pending = bytearray()
    while chunk := stream.read(16384):
        pending.extend(chunk)
        while True:
            start = pending.find(b'\xff\xd8')
            if start < 0:
                pending[:] = pending[-1:]
                break
            if start:
                del pending[:start]
            end = pending.find(b'\xff\xd9', 2)
            if end < 0:
                break
            yield bytes(pending[:end + 2])
            del pending[:end + 2]
        if len(pending) > 2_000_000:
            raise ValueError('Preview frame exceeded its memory limit.')


class VideoReceiver:
    port = 8890

    def __init__(self, secret_path=None):
        self.lock = threading.RLock()
        self.process = None
        self.frame = b''
        self.updated = 0
        self.frames = 0
        self.address = ''
        self.password = secrets.token_hex(12)
        if secret_path is not None:
            secret_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            try:
                fd = os.open(secret_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            except FileExistsError:
                saved = secret_path.read_text().strip()
                if not re.fullmatch(r'[a-f0-9]{24}', saved):
                    raise ValueError('Invalid local video key. Restore .video/receiver-key or remove it and reimport new stream settings.')
                self.password = saved
            else:
                with os.fdopen(fd, 'w') as output:
                    output.write(self.password)
        self.detail = '' 
        self.ffmpeg = shutil.which('ffmpeg') or ('/opt/homebrew/bin/ffmpeg' if os.path.isfile('/opt/homebrew/bin/ffmpeg') else None)
        self.error = ''

    def status(self):
        with self.lock:
            running = self.process is not None and self.process.poll() is None
            age = time.monotonic() - self.updated if self.updated else None
            return {'running': running, 'state': 'live' if running and age is not None and age < 2 else 'waiting' if running else 'off',
                    'age': age, 'frames': self.frames, 'address': self.address, 'port': self.port,
                    'error': self.error, 'detail': self.detail, 'available': bool(self.ffmpeg)}

    def start(self, address):
        if address not in local_addresses():
            raise ValueError('Choose a current Mac network address. Connect Mac and Pixel to the same Wi-Fi, then refresh addresses.')
        if not self.ffmpeg:
            raise ValueError('FFmpeg is missing. Install an FFmpeg build with SRT support on this Mac, then restart the bridge.')
        with self.lock:
            if self.process is not None and self.process.poll() is None:
                if address != self.address:
                    raise ValueError('Stop the receiver before changing its network address.')
                return self.setup()
            self.frame = b''
            self.updated = self.frames = 0
            self.error = self.detail = ''
            self.address = address
            url = f'srt://{address}:{self.port}?mode=listener&passphrase={self.password}&enforced_encryption=1&latency=120000'
            args = [self.ffmpeg, '-hide_banner', '-loglevel', 'error', '-nostdin', '-threads', '2',
                    '-probesize', '1000000', '-analyzeduration', '1000000', '-i', url,
                    '-map', '0:v:0', '-an', '-vf', 'fps=12,scale=960:540:force_original_aspect_ratio=decrease',
                    '-c:v', 'mjpeg', '-threads', '2', '-q:v', '5', '-f', 'image2pipe', 'pipe:1']
            try:
                proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
            except OSError as exc:
                raise ValueError('Could not start FFmpeg. Verify its installation, then retry the receiver.') from exc
            self.process = proc
            threading.Thread(target=self._errors, args=(proc,), daemon=True).start()
            threading.Thread(target=self._read, args=(proc,), daemon=True).start()
        time.sleep(.2)
        if proc.poll() is not None:
            raise ValueError('Receiver could not listen. Stop any other SRT receiver using port 8890, confirm FFmpeg supports SRT, then retry.')
        return self.setup()

    def setup(self):
        return {**self.status(), 'password': self.password,
                'url': f'srt://{self.address}:{self.port}?mode=caller&passphrase={self.password}&pkt_size=1316',
                'xml': self.stream_settings()}

    def stream_settings(self):
        # Blackmagic Streaming XML Format, January 2026. Pixel import needs device validation.
        return f'''<?xml version="1.0" encoding="UTF-8"?>
<streaming><service><name>Open Gimbal Local</name><key>pixel</key>
<servers><server><name>This Mac</name><url>srt://{self.address}:{self.port}</url></server></servers>
<profiles><profile><name>Desk preview</name>
<config resolution="1080p" fps="30" codec="H264"><bitrate>3000000</bitrate><audio-bitrate>128000</audio-bitrate></config>
</profile></profiles><credentials><username>pixel</username><password>{self.password}</password></credentials>
</service></streaming>'''

    def _errors(self, proc):
        # Bound each diagnostic and remove the generated key before exposing it.
        try:
            for raw in iter(lambda: proc.stderr.readline(2048), b''):
                line = raw.decode(errors='replace').replace(self.password, '[redacted]').strip()[:500]
                with self.lock:
                    if self.process is not proc:
                        return
                    self.detail = line
                    if any(word in line.lower() for word in ('badsecret', 'passphrase', 'password', 'unsecure')):
                        self.error = 'SRT authentication failed. Check the phone’s stream Passphrase against the one shown here, then retry streaming.'
        finally:
            proc.stderr.close()

    def _read(self, proc):
        try:
            for frame in jpeg_frames(proc.stdout):
                with self.lock:
                    if self.process is not proc:
                        break
                    self.frame = frame
                    self.error = self.detail = ''
                    self.updated = time.monotonic()
                    self.frames += 1
        except (OSError, ValueError):
            pass
        finally:
            if proc.poll() is None:
                proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            proc.stdout.close()
            with self.lock:
                if self.process is proc:
                    self.error = self.error or 'Stream ended or could not decode. Click Start / retry, then restart the phone stream. Use SRT and H.264; check the destination, stream passphrase and same Wi-Fi.'

    def preview_frame(self):
        with self.lock:
            age = max(0, time.monotonic() - self.updated) if self.updated else 0
            return (self.frame if self.frame and age <= 2 else b'', self.frames, round(age*1000))

    def latest(self):
        with self.lock:
            if not self.frame or time.monotonic() - self.updated > 2:
                return b''
            return self.frame

    def stop(self):
        with self.lock:
            proc, self.process = self.process, None
            self.frame = b''
            self.updated = self.frames = 0
            self.error = self.detail = ''
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
