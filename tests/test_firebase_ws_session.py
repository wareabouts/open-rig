"""Replay an RTDB hello/auth/listen/report conversation through the firmware worker."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest


class FirebaseSessionReplay(unittest.TestCase):
    def test_live_push_passes_during_outstanding_report_and_rejects_wrong_path(self):
        root = Path('firmware/base_remote').resolve()
        impl = (root/'CloudWebSocket.h').read_text().split('struct WsReportUpload',1)[1].split('#endif')[0]
        prefix = r'''
#include <map>
#include <string>
#include <cassert>
#include <atomic>
#include <cstdio>
#include "FirebaseWireState.h"
#include "WsTextUpload.h"
using String=std::string;
enum{WsRenew=1,WsWiFi,WsAlloc,WsConnect,WsRead,WsOversize,WsProtocol,WsAuthDenied,WsListenDenied,WsPutDenied,WsWrite,WsTimeout,WsRedirect,WsLocal};
uint32_t now=0;uint32_t millis(){return now;}
std::atomic<bool> localPriority(false),renewRequested(false),wantReport(false);
std::atomic<unsigned> wsJoins(0),wsStage(0),wsAcks(0),wsPushes(0),wsIgnored(0),lastPutSampleAge(0),maxPutSampleAge(0);
std::atomic<unsigned> wsLateAcks(0),wsRecoveredAcks(0),wsMaxRecovered(0),wsExpiredAcks(0),wsTimeoutAge(0);
int reportLock=0,reportBuiltAt=0,lastHttp=0,pdTRUE=1,WL_CONNECTED=1;
struct Wifi{int status(){return WL_CONNECTED;}}WiFi;
int xSemaphoreTake(int,int){return 1;}void xSemaphoreGive(int){}
struct Io{void write(unsigned,unsigned,int){}void read(unsigned,unsigned,int){}}io;
struct CloudInput{static constexpr unsigned idleLeaseMs=8000;};
const char* phase="";const char* unit="myUnit",*latestReport="{\"board\":{}}";
struct cJSON{
 std::map<std::string,cJSON> v;const char* valuestring=nullptr;int valueint=0;double valuedouble=0;int t=0;
 cJSON(){}cJSON(const char* s):valuestring(s),t(1){}cJSON(int n):valueint(n),valuedouble(n),t(2){}
 cJSON(std::initializer_list<std::pair<const std::string,cJSON>> pairs):v(pairs),t(3){}
};
bool cJSON_IsNumber(cJSON* j){return j&&j->t==2;}bool cJSON_IsString(cJSON* j){return j&&j->t==1;}bool cJSON_IsObject(cJSON* j){return j&&j->t==3;}
cJSON* cJSON_GetObjectItemCaseSensitive(cJSON* j,const char* k){if(!j||!j->v.count(k))return nullptr;return &j->v[k];}
const char* str(cJSON* j,const char* k){auto p=cJSON_GetObjectItemCaseSensitive(j,k);return cJSON_IsString(p)?p->valuestring:"";}
void cJSON_Delete(cJSON*){}
struct Envelope{char session[25]={};}envelope;bool secondUploadPending=false,observedInterleave=false;int dispatched=0;bool enqueueEnvelope(cJSON* j,bool fenced,unsigned fence){
 assert(fenced&&fence==220&&j&&(j->valueint==6||j->valueint==8));
 if(j->valueint==8){assert(secondUploadPending);observedInterleave=true;}++dispatched;return true;
}
cJSON* cJSON_Parse(char* text){
 static cJSON frame;int i=atoi(text);
 const char* path=i==7?"rigLive/other/control":"rigLive/myUnit/control";
 if(i==1)frame=cJSON{{"t","c"},{"d",{{"t","h"},{"d",{{"v","5"}}}}}};
 else if(i==2||i==4||i==5)frame=cJSON{{"t","d"},{"d",{{"r",i==2?1:i==4?2:3},{"b",{{"s","ok"}}}}}};
 else frame=cJSON{{"t","d"},{"d",{{"a","d"},{"b",{{"p",path},{"d",i}}}}}};
 return &frame;
}
struct RigWebSocket{
 char rx[8]={};FirebaseFrameInfo info;
 bool buffered(){return false;}
 int open(){return 0;}
 int receive(int){
  static int ix=0;static const int frames[]={1,2,3,4,0,5,0,0,6,0,8,7};
  assert(ix<12);now+=ix==6?900:40;int f=frames[ix++];
  if(!f)return 0;snprintf(rx,sizeof(rx),"%d",f);
  // Frame 5 is the ACK to the first published report.
  if(f==5)now=220;return 1;
 }
 int pump(WsTextUpload& tx){
  static unsigned count=0;if(count++==1){secondUploadPending=true;return 0;}
  secondUploadPending=false;
  for(unsigned i=0;i<3;i++)printf("%s",tx.spans[i]);puts("");tx.active=false;return 1;
 }
 bool message(const char* a,const char* b="",const char* c=""){printf("%s%s%s\n",a,b,c);return true;}
};
'''
        main = r'''
int main(){
 localPriority=true;assert(websocketSession("unit-test-token",0)==WsLocal);localPriority=false;
 assert(websocketSession("unit-test-token",0)==WsProtocol);
 assert(wsStage==4&&wsAcks==1&&wsIgnored==1&&dispatched==2&&wsPushes==2&&observedInterleave);
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d/'t.cpp').write_text(prefix+'struct WsReportUpload'+impl+main)
            subprocess.run(['clang++','-std=c++17','-I',str(root),str(d/'t.cpp'),'-o',str(d/'t')],check=True)
            packets = [json.loads(line)['d'] for line in subprocess.check_output([str(d/'t')]).splitlines()]
            self.assertEqual([p['a'] for p in packets], ['auth','q','p','p'])
            self.assertEqual(packets[1]['b']['p'],'/rigLive/myUnit/control')
            self.assertEqual(packets[-1]['b'],{'p':'/rigLive/myUnit/report','d':{'board':{}}})
