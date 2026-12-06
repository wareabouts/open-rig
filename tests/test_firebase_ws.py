import json
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path('firmware/base_remote').resolve()


class FirebaseWireTests(unittest.TestCase):
    def test_gates_fences_and_real_transport_framing(self):
        socket = (ROOT/'CloudWebSocket.h').read_text()
        methods = socket[socket.index(' int pump('):socket.index('\n};\n// Own the existing RTC')]
        src = r'''
#include "CloudInput.h"
#include "WsTextUpload.h"
#include "FirebaseWireState.h"
#include <cassert>
#include <cstdint>
#include <cstring>
#include <string>
#include <vector>
uint32_t now=100;uint32_t millis(){return now;}
enum {WsRead=5,WsOversize,WsProtocol};
enum ws_transport_opcodes_t {WS_TRANSPORT_OPCODES_CONT=0,WS_TRANSPORT_OPCODES_TEXT=1,WS_TRANSPORT_OPCODES_FIN=128};
std::string outbound,inbound;std::vector<int> ops;size_t offset=0;bool truncate=false,fin=true;
int esp_transport_poll_read(int,int){return offset<inbound.size()?1:0;}
int esp_transport_read(int,char* b,int size,int){int n=std::min({size,3,(int)(inbound.size()-offset)});memcpy(b,inbound.data()+offset,n);offset+=n;return n;}
int esp_transport_ws_get_read_payload_len(int){return inbound.size();}
int esp_transport_ws_get_read_opcode(int){return 1;}
bool esp_transport_ws_get_fin_flag(int){return fin;}
bool ready=true;int masks=0,reportedFailures=0;
void captureWsWrite(const WsTextUpload& tx){assert(tx.failure);++reportedFailures;}
void delay(int n){now+=n;}
int esp_transport_poll_write(int,int){return ready;}
void esp_fill_random(uint8_t* mask,int len){assert(len==4);memset(mask,++masks,4);}
int esp_transport_write(int,const char* buf,int n,int timeout){
 assert(n<=1288&&timeout>0&&timeout<=120);const auto* b=(const uint8_t*)buf;
 ops.push_back(b[0]);assert(b[1]&128);int size=b[1]&127,p=2;
 if(size==126){size=256*b[p]+b[p+1];p+=2;}
 assert(n==p+4+size);for(int i=0;i<size;i++)outbound+=char(b[p+4+i]^b[p+(i&3)]);
 return truncate?n-1:n;
}
struct Sock{FirebaseFrameInfo info;int ws=1,tls=2;static constexpr int rxCap=2160;char rx[rxCap+1];
''' + methods + r'''
};
int main(){
 assert(FirebaseFrameInfo::samePath("/rig/me/control","/rig/me/control")==1);
 assert(FirebaseFrameInfo::samePath("rig/me/control","/rig/me/control")==2);
 assert(FirebaseFrameInfo::samePath("/rig/me/control/x","/rig/me/control")==4);
 FirebaseWireState state;state.start=50;
 assert(!state.accepts()&&!state.canSend()&&!state.ack(2,true,100));
 assert(state.hello()&&!state.canSend()&&!state.hello());
 assert(!state.ack(1,false,100));assert(state.ack(1,true,100)&&!state.accepts());
 assert(state.ack(2,true,105)&&!state.accepts()&&state.canSend());
 assert(state.report(108)==3&&!state.canSend()&&!state.accepts());
 assert(!state.ack(99,true,109));assert(state.ack(3,true,111)&&state.accepts()&&state.fence==111);
 assert(state.report(120)==4&&state.accepts()&&!state.canSend()); // receive pushes while report ACK outstanding
 assert(!state.ackLate(2620)&&state.ackLate(2621)&&!state.expired(2621));
 assert(!state.canSend()&&!state.expired(2828,true)&&state.ack(4,true,2828)); // observed RTDB delivery after 2708 ms
 assert(state.report(3000)==5&&!state.expired(7500)&&state.expired(7501));
 assert(!state.expired(11000,true)&&state.expired(11001,true));
 FirebaseWireState handshake;handshake.start=0xfffffff0;assert(!handshake.expired(5984,true)&&handshake.expired(5985,true));
 CloudInput in;CloudFrame f;strcpy(f.session,"123456789012345678901234");
 f.seq=1;f.fenced=true;f.minTick=111;
 strcpy(f.events,"1,90,SESSION|2,99,JSTART 5 0 0 20|3,110,PAN_LEFT|4,112,SESSION|5,113,HEARTBEAT");
 std::vector<std::string> dispatched;in.consume(f,120,false,[&](const char*c){dispatched.emplace_back(c);});
 assert(in.owns&&dispatched==std::vector<std::string>{"HEARTBEAT"});
 Sock s;const std::string b(3150,'b');
 assert(s.message("{\"b\":\"",b.c_str(),"\"}"));
 assert(ops==std::vector<int>({1,0,128}));puts(outbound.c_str());
 // An already emitted prefix cannot be replayed when a later TLS write is partial.
 WsTextUpload tx;tx.begin(b.c_str(),"","",now);ready=false;assert(s.pump(tx)==0&&!tx.offset);
 ready=true;assert(s.pump(tx)==0&&tx.offset==1280);truncate=true;assert(s.pump(tx)==-1&&tx.failure==3);
 auto calls=ops.size();assert(s.pump(tx)==-1&&ops.size()==calls);
 truncate=false;ready=false;tx.begin("wait","","",now);now+=1199;assert(!s.pump(tx));++now;
 assert(s.pump(tx)==-1&&tx.failure==1&&ops.size()==calls);ready=true;
inbound="1234567890";assert(s.receive()==10&&!strcmp(s.rx,"1234567890"));
 inbound=std::string(2161,'x');offset=0;assert(s.receive()==-WsOversize);
 inbound="abc";offset=0;fin=false;assert(s.receive()==-WsProtocol);
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            d = pathlib.Path(tmp)
            (d/'t.cpp').write_text('#include <algorithm>\n'+src)
            subprocess.run(['clang++','-std=c++17','-I',str(ROOT),str(d/'t.cpp'),'-o',str(d/'t')],check=True)
            self.assertEqual(json.loads(subprocess.check_output([str(d/'t')]))['b'],'b'*3150)
