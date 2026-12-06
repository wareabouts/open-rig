"""Local DNS-SD discovery and authenticated, replay-protected rig transport.
Pairing keys are provisioned over USB, never sent over the LAN or journaled.
"""
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
from bridge_paths import DATA
import re
import secrets
import select
import socket
import subprocess
import time

KEYS = DATA / '.rig' / 'paired.json'

def mac(key, text):
    return hmac.new(bytes.fromhex(key), text.encode(), hashlib.sha256).hexdigest()

def discover():
    if not Path('/usr/bin/dns-sd').exists():
        return {'rigs': [], 'detail': 'Automatic discovery requires macOS Bonjour. Enter the rig IP in Settings.'}
    def run(args, timeout):
        p = subprocess.Popen(['/usr/bin/dns-sd', *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        try:
            out, _ = p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            p.terminate()
            try:
                out, _ = p.communicate(timeout=1)
            except subprocess.TimeoutExpired:
                p.kill(); out, _ = p.communicate()
        return out.decode(errors='replace')
    listing = run(['-B', '_open-rig._tcp', 'local.'], 2)
    names = list(dict.fromkeys(re.findall(r'\b_open-rig\._tcp\.\s+(.+)', listing)))[:8]
    rigs = []
    for name in names:
        detail = run(['-L', name.strip(), '_open-rig._tcp', 'local.'], .5)
        found = re.search(r'can be reached at ([\w.-]+):(\d+)', detail)
        identity = re.search(r'rig_id=([a-f0-9]{12})', detail)
        if found and identity and int(found[2]) == 9050:
            rigs.append({'name':name.strip(), 'host':found[1], 'port':9050, 'id':identity[1], 'paired':identity[1] in paired()})
    return {'rigs':rigs,'detail':'Choose a paired rig. If none appears, provision it over USB in Settings and allow Local Network access for Codex.'}

def paired():
    try:
        return json.loads(KEYS.read_text())
    except FileNotFoundError:
        return {}

def save_pair(rig_id, key):
    KEYS.parent.mkdir(mode=0o700, exist_ok=True)
    data = paired(); data[rig_id] = key
    tmp = KEYS.with_suffix('.tmp')
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as f:
        json.dump(data, f)
    tmp.replace(KEYS)

def provision(bridge, ssid, password):
    if not isinstance(ssid,str) or not 1 <= len(ssid.encode()) <= 32:
        raise ValueError('Enter a Wi-Fi network name of 1–32 bytes.')
    if not isinstance(password,str) or not 8 <= len(password.encode()) <= 63:
        raise ValueError('Use a password-protected Wi-Fi network with an 8–63 byte password.')
    with bridge.lock:
        identity = bridge.board.get('rig_id','')
        if bridge.usb != 'connected' or bridge.transport != 'usb' or not re.fullmatch('[a-f0-9]{12}',identity):
            raise ValueError('Connect USB with the Wi-Fi bridge firmware first. Current firmware must report a rig ID.')
        if bridge.board.get('moving') or bridge.board.get('armed') or bridge.hold:
            raise ValueError('Stop motion before changing network settings.')
        key = paired().get(identity) or secrets.token_hex(32)
        # Persist before sending so a page/process failure cannot orphan the device key.
        save_pair(identity,key)
        bridge._write('WIFI '+ssid.encode().hex()+' '+password.encode().hex()+' '+key)
    return {'ok':True,'detail':'Credentials sent over USB. Wait for wifi_connected in rig status, then disconnect USB and scan. The key stays on this Mac.'}

class LocalSampleClock:
    """Estimate sampling time using the least observed transport delay in this session."""
    def __init__(self):
        self.last = self.epoch = self.offset = None

    def sample(self, tick, arrived):
        if type(tick) is not int or not 0 <= tick < 2**32:
            raise OSError('Invalid rig clock. Reconnect Wi-Fi.')
        if self.last is None:
            self.epoch = tick
        else:
            delta = (tick-self.last) % 2**32
            if delta >= 2**31:
                raise OSError('Rig clock restarted. Release controls and reconnect.')
            self.epoch += delta
        self.last = tick
        shift = arrived-self.epoch/1000
        self.offset = shift if self.offset is None else min(self.offset,shift)
        return min(arrived,self.offset+self.epoch/1000)


class LocalStatusDecoder:
    """Every values frame carries the entire sample, in the last signed object's order."""
    def __init__(self):
        self.keys = ()
        self.layout = None

    def decode(self, payload):
        if payload.startswith('['):
            values = json.loads(payload)
            if not self.keys or len(values) != len(self.keys):
                raise OSError('Local status layout changed. Release controls and reconnect Wi-Fi.')
            return json.dumps(dict(zip(self.keys, values)), separators=(',', ':'))
        if payload.startswith('{'):
            full = json.loads(payload)
            keys = tuple(full) if full.get('lan_values_v1') is True else ()
            if keys != self.keys:
                self.keys = keys
                fingerprint = 14695981039346656037
                for byte in b''.join(key.encode('ascii')+b'\0' for key in keys):
                    fingerprint = ((fingerprint ^ byte)*1099511628211) & (2**64-1)
                self.layout = f'{fingerprint:016x}' if keys else None
        return payload


class LocalDatagrams:
    def __init__(self, key, session, decoder):
        self.key, self.session, self.decoder = key, session, decoder
        self.seq = 0

    def receive(self, packet):
        if not 1 <= len(packet) <= 1440:
            return None
        try:
            text = packet.decode('ascii')
            body, signed = text.rsplit('|', 1)
            seq, layout, values = body.split('|', 2)
            if layout != self.decoder.layout or not seq.isdecimal() or len(seq)>10 or not values.startswith('['):
                return None
            if not self.seq < int(seq) <= 0xffffffff or not hmac.compare_digest(signed, mac(self.key,'u|'+self.session+body)):
                return None
            payload = self.decoder.decode(values)
            self.seq = int(seq)
            return payload
        except (ValueError, UnicodeError, OSError):
            return None


class RigSocket:
    def __init__(self,host,rig_id,port=9050):
        keys=paired()
        if rig_id not in keys:
            raise ValueError('Pair this rig over USB in Settings before Wi-Fi control.')
        if not isinstance(host,str) or not re.fullmatch(r'[A-Za-z0-9.-]{1,253}',host) or port!=9050:
            raise ValueError('Enter the local rig hostname or IPv4 address. Rig port is 9050.')
        address=socket.gethostbyname(host)
        ip=ipaddress.ip_address(address)
        if not any(ip in ipaddress.ip_network(cidr) for cidr in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
            raise ValueError('Choose a rig on your private local network.')
        self.sock=socket.create_connection((address,port),timeout=2)
        self.sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
        self.udp=None;self.datagrams=None;self.remote_address=address
        self.udp_received=self.udp_rejected=0
        self.feedback_clock=LocalSampleClock();self.last_tick=None;self.last_udp=self.udp_ack_at=0.;self.udp_samples=self.tcp_samples=0
        self.decoder=LocalStatusDecoder();self.pending=b'';self.key=keys[rig_id];self.tx=0;self.rx=0;self.client=secrets.token_hex(16)
        try:
            self.sock.sendall(('HELLO '+self.client+'\n').encode())
            fields=self.line().decode().split(' ')
            if len(fields)!=4 or fields[0]!='CHALLENGE' or fields[2]!=rig_id or not re.fullmatch('[a-f0-9]{32}',fields[1]):
                raise ValueError('Rig identity handshake failed. Re-pair over USB.')
            self.server=fields[1];self.session=self.client+'|'+self.server+'|'
            if not hmac.compare_digest(fields[3],mac(self.key,'hello|'+self.session+rig_id)):
                raise ValueError('Rig authentication failed. Re-pair over USB.')
            self.sock.sendall(('AUTH '+mac(self.key,'auth|'+self.session+rig_id)+'\n').encode())
            if self.line().decode()!='OK '+mac(self.key,'ok|'+self.session+rig_id):
                raise ValueError('Rig is busy or authentication failed. Disconnect the other controller and retry.')
            self.sock.settimeout(.2)
        except Exception:
            self.close();raise
    def line(self):
        while b'\n' not in self.pending:
            chunk=self.sock.recv(2048)
            if not chunk:raise OSError('Rig connection closed.')
            self.pending+=chunk
            if len(self.pending)>8192:raise OSError('Oversized rig frame.')
        line,self.pending=self.pending.split(b'\n',1)
        return line
    def write(self,data):
        for command in data.decode('ascii').splitlines():
            self.tx+=1;body=str(self.tx)+'|'+command
            self.sock.sendall((body+'|'+mac(self.key,'c|'+self.session+body)+'\n').encode())
    def udp_port(self):
        if self.udp is None:
            sock=None
            try:
                sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
                sock.bind((self.sock.getsockname()[0],0))
                sock.setblocking(False)
            except OSError:
                if sock: sock.close()
                return None
            self.udp=sock
            self.datagrams=LocalDatagrams(self.key,self.session,self.decoder)
        return self.udp.getsockname()[1]

    def accept_sample(self,payload,udp=False):
        if self.udp is not None or self.last_tick is not None:
            tick=json.loads(payload).get('uptime_ms')
            if type(tick) is not int or not 0<=tick<2**32:
                raise OSError('Missing local sample clock. Reconnect Wi-Fi.')
            delta=(tick-self.last_tick)%2**32 if self.last_tick is not None else 1
            if delta>=2**31:return b''
            now=time.monotonic()
            sampled=self.feedback_clock.sample(tick,now)
            if udp and now-sampled<.5:self.last_udp=now
            if delta==0:return b''
            self.last_tick=tick
        if udp:self.udp_samples+=1
        else:self.tcp_samples+=1
        return (payload+'\n').encode()

    def ack_due(self,now):
        if self.last_udp and now-self.last_udp<.6 and now-self.udp_ack_at>=.7:
            self.udp_ack_at=now
            return True
        return False

    def tcp_sample(self):
        line=self.line().decode('ascii')
        body,digest=line.rsplit('|',1)
        seq,payload=body.split('|',1)
        if not seq.isdecimal() or int(seq)!=self.rx+1 or not hmac.compare_digest(digest,mac(self.key,'s|'+self.session+body)):
            raise OSError('Invalid or replayed rig feedback.')
        self.rx=int(seq)
        return self.accept_sample(self.decoder.decode(payload))

    def read(self,_):
        try:
            if self.udp is None:return self.tcp_sample()
            # Service both channels even when a TCP frame is already buffered.
            # Drain a bounded UDP burst so an old datagram cannot occupy an
            # entire UI update while a newer physical reading is already here.
            ready,_,_=select.select([self.sock,self.udp],[],[],0 if b'\n' in self.pending else .2)
            if self.sock in ready and b'\n' not in self.pending:
                chunk=self.sock.recv(2048)
                if not chunk:raise OSError('Rig connection closed.')
                self.pending+=chunk
                if len(self.pending)>8192:raise OSError('Oversized rig frame.')
            sample=self.tcp_sample() if b'\n' in self.pending else b''
            if self.udp in ready:
                newest=None
                for _ in range(16):
                    try:data,source=self.udp.recvfrom(1441)
                    except BlockingIOError:break
                    except OSError:
                        # An optional feedback socket error cannot revoke TCP control.
                        self.udp.close();self.udp=None;self.last_udp=0.;break
                    if source[0]!=self.remote_address:continue
                    self.udp_received+=1
                    payload=self.datagrams.receive(data)
                    if payload is None:
                        self.udp_rejected+=1
                    else:newest=payload
                if newest is not None:sample=self.accept_sample(newest,True) or sample
            return sample
        except socket.timeout:
            return b''
        except (ValueError,UnicodeError) as exc:
            raise OSError('Malformed rig feedback.') from exc

    def close(self):
        if self.udp is not None:self.udp.close()
        self.sock.close()
