import json
import unittest
from rig_network import LocalStatusDecoder, mac

class DatagramTests(unittest.TestCase):
    def test_udp_requires_signed_session_layout_and_new_sequence(self):
        from rig_network import LocalDatagrams
        schema=LocalStatusDecoder();schema.decode('{"protocol":3,"lan_values_v1":true,"uptime_ms":10}')
        key='a1'*32;session='a|b|';d=LocalDatagrams(key,session,schema)
        body=f'2|{schema.layout}|[3,true,120]'
        def frame(body,prefix='u|'):
            return (body+'|'+mac(key,prefix+session+body)).encode()
        self.assertIsNone(d.receive(frame(body,'s|')))
        self.assertIsNone(d.receive(frame(body.replace(schema.layout,'0'*16))))
        self.assertEqual(json.loads(d.receive(frame(body)))['uptime_ms'],120)
        self.assertIsNone(d.receive(frame(body)))
        self.assertIsNone(d.receive(frame('1'+body[1:])))
        self.assertIsNone(d.receive(b'invalid'))
        self.assertIsNone(d.receive(b'x'*2000))

    def test_delayed_tcp_or_udp_does_not_rewind_a_newer_sample(self):
        from rig_network import RigSocket,LocalSampleClock
        s=RigSocket.__new__(RigSocket)
        s.feedback_clock=LocalSampleClock();s.udp=object();s.last_tick=None;s.udp_samples=s.tcp_samples=0;s.last_udp=s.udp_ack_at=0.
        packet=lambda tick: json.dumps(dict(uptime_ms=tick))
        self.assertTrue(s.accept_sample(packet(2**32-10)))
        self.assertTrue(s.accept_sample(packet(10),True))
        self.assertFalse(s.accept_sample(packet(2**32-5)))
        self.assertFalse(s.accept_sample(packet(10),True))
        self.assertTrue(s.ack_due(s.last_udp))
        self.assertFalse(s.ack_due(s.last_udp+.3))
        self.assertFalse(s.ack_due(s.last_udp+2)) # no new UDP, TCP must recover
        self.assertTrue(s.accept_sample(packet(2500)))

    def test_tcp_and_udp_share_state_but_never_sequence_numbers(self):
        from unittest.mock import Mock,patch
        from tests.test_rig_network import NetworkTests,KEY
        from rig_network import LocalDatagrams
        s,tcp=NetworkTests().connect()
        udp=Mock();s.udp=udp
        s.datagrams=LocalDatagrams(s.key,s.session,s.decoder)
        tcp.frame(1,'{"protocol":3,"lan_values_v1":true,"uptime_ms":50}')
        with patch('rig_network.select.select',return_value=([tcp],[],[])):
            self.assertEqual(json.loads(s.read(1024))['uptime_ms'],50)
        def datagram(seq,tick,source):
            body=f'{seq}|{s.decoder.layout}|[3,true,{tick}]'
            udp.recvfrom.side_effect=[((body+'|'+mac(KEY,'u|'+s.session+body)).encode(),(source,12345)),BlockingIOError()]
            with patch('rig_network.select.select',return_value=([udp],[],[])):
                return s.read(1024)
        self.assertFalse(datagram(2,250,'192.168.1.11'))
        self.assertEqual(json.loads(datagram(2,250,s.remote_address))['uptime_ms'],250)
        self.assertFalse(datagram(1,150,s.remote_address))
        tcp.frame(2,'[3,true,150]') # delayed redundant TCP status
        with patch('rig_network.select.select',return_value=([tcp],[],[])):
            self.assertFalse(s.read(1024))
            tcp.frame(3,'[3,true,450]') # UDP is unavailable
            self.assertEqual(json.loads(s.read(1024))['uptime_ms'],450)
        self.assertEqual((s.tcp_samples,s.udp_samples),(2,1))
        udp.recvfrom.side_effect=OSError("UDP unavailable")
        with patch('rig_network.select.select',return_value=([udp],[],[])):
            self.assertFalse(s.read(1024))
        self.assertIsNone(s.udp);self.assertFalse(tcp.closed)
        tcp.frame(4,'[3,true,400]')
        self.assertFalse(s.read(1024)) # delayed TCP cannot rewind after UDP closes
        tcp.frame(5,'[3,true,650]')
        self.assertEqual(json.loads(s.read(1024))['uptime_ms'],650)

    def test_blocked_udp_probes_back_off_without_slowing_tcp(self):
        from pathlib import Path
        import tempfile,subprocess
        header=Path('firmware/base_remote/LocalReportSchedule.h').resolve()
        code=f'#include "{header}"\n'+r'''
#include <cassert>
int main(){
 LocalReportSchedule schedule;
 assert(schedule.tcpInterval(0,false)==200);
 schedule.begin(0xffffff80u);
 assert(schedule.udpInterval(10)==90&&schedule.tcpInterval(10,true)==300);
 assert(schedule.udpInterval(1100)==900&&schedule.tcpInterval(1100,true)==90);
 schedule.acknowledge(1200);
 assert(schedule.udpInterval(2200)==90&&schedule.tcpInterval(2200,true)==750);
 assert(schedule.udpInterval(3100)==900&&schedule.tcpInterval(3100,true)==90);
}
'''
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'check.cpp').write_text(code)
            subprocess.run(['clang++','-std=c++17',str(p/'check.cpp'),'-o',str(p/'check')],check=True)
            subprocess.run([str(p/'check')],check=True)

    def test_delayed_datagram_does_not_renew_fast_path(self):
        from rig_network import LocalSampleClock,RigSocket
        from unittest.mock import patch
        s=RigSocket.__new__(RigSocket)
        s.udp=object();s.feedback_clock=LocalSampleClock()
        s.last_tick=None;s.last_udp=s.udp_ack_at=0.;s.udp_samples=s.tcp_samples=0
        with patch('rig_network.time.monotonic',side_effect=[10.,11.5,11.51]):
            s.accept_sample('{"uptime_ms":1000}')
            s.accept_sample('{"uptime_ms":1100}',True)
            self.assertFalse(s.ack_due(11.5))
            s.accept_sample('{"uptime_ms":2510}',True)
            self.assertTrue(s.ack_due(11.51))
