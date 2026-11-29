import unittest
import socket
from unittest.mock import patch
from rig_network import RigSocket, mac, provision

KEY='ab'*32
IDENTITY='aabbccddeeff'
class Peer:
    def __init__(self):self.pending=b'';self.sent=[];self.closed=False;self.server='cd'*16
    def setsockopt(self,*args):self.options=args
    def settimeout(self,_):pass
    def close(self):self.closed=True
    def sendall(self,data):
        text=data.decode().strip();self.sent.append(text)
        if text.startswith('HELLO '):
            self.client=text[6:];self.session=self.client+'|'+self.server+'|'
            self.pending=('CHALLENGE '+self.server+' '+IDENTITY+' '+mac(KEY,'hello|'+self.session+IDENTITY)+'\n').encode()
        elif text.startswith('AUTH '):
            assert text=='AUTH '+mac(KEY,'auth|'+self.session+IDENTITY)
            self.pending=('OK '+mac(KEY,'ok|'+self.session+IDENTITY)+'\n').encode()
    def recv(self,_):
        data,self.pending=self.pending,b'';return data
    def frame(self,seq,payload):
        body=str(seq)+'|'+payload;self.pending=(body+'|'+mac(KEY,'s|'+self.session+body)+'\n').encode()
class NetworkTests(unittest.TestCase):
    def connect(self):
        peer=Peer()
        with patch('rig_network.paired',return_value={IDENTITY:KEY}),patch('rig_network.socket.gethostbyname',return_value='192.168.1.20'),patch('rig_network.socket.create_connection',return_value=peer):
            connection=RigSocket('rig.local',IDENTITY)
        return connection,peer
    def test_authenticated_commands_and_feedback(self):
        c,p=self.connect();self.assertEqual(p.options,(socket.IPPROTO_TCP,socket.TCP_NODELAY,1));c.write(b'STOP\n');body='1|STOP'
        self.assertEqual(p.sent[-1],body+'|'+mac(KEY,'c|'+p.session+body))
        p.frame(1,'{"protocol":3,"gimbal":"connected"}');self.assertIn(b'"protocol":3',c.read(1024))
        p.frame(1,'replay')
        with self.assertRaises(OSError):c.read(1024)
    def test_modified_feedback_rejected(self):
        c,p=self.connect();p.frame(1,'status');p.pending=p.pending.replace(b'status',b'forged')
        with self.assertRaises(OSError):c.read(1024)
    def test_wrong_key_and_external_address_rejected(self):
        with patch('rig_network.paired',return_value={IDENTITY:'ef'*32}),patch('rig_network.socket.gethostbyname',return_value='192.168.1.20'),patch('rig_network.socket.create_connection',return_value=Peer()):
            with self.assertRaises(ValueError):RigSocket('rig.local',IDENTITY)
        with patch('rig_network.paired',return_value={IDENTITY:KEY}),patch('rig_network.socket.gethostbyname',return_value='8.8.8.8'):
            with self.assertRaises(ValueError):RigSocket('public.example',IDENTITY)
    def test_pairing_required(self):
        with patch('rig_network.paired',return_value={}):
            with self.assertRaises(ValueError):RigSocket('rig.local',IDENTITY)
    def test_provision_validation_before_serial(self):
        with self.assertRaises(ValueError):provision(None,'ssid','')
        with self.assertRaises(ValueError):provision(None,'x'*33,'password')
