"""Exercise the same timing boundaries used by the ESP32 worker and cloud owner."""
import pathlib
import subprocess
import tempfile
import unittest


class CloudTimingTests(unittest.TestCase):
    def test_http_duration_failed_reads_and_unique_late_envelopes(self):
        root = pathlib.Path("firmware/base_remote").resolve()
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d)
            (p/"test.cpp").write_text(r"""
#include "CloudTiming.h"
#include "CloudTransportPolicy.h"
#include <cassert>
int main() {
 // Playback of the failure pattern observed on the idle rig. The old policy
 // could spend 4.16 s uploading and another 4.51 s on the next control read.
 CloudTransportPolicy policy;
 assert(policy.timeout(false,false,false)==2400 && policy.timeout(false,true,false)==1200);
 assert(policy.timeout(false,true,true)==1000 && policy.timeout(true,true,true)==4500);
 assert(policy.timeout(true,false,false)==4500);
 policy.afterRead(true);assert(policy.mayWrite(0));
 policy.afterRead(false);assert(!policy.mayWrite(9000));
 policy.afterRead(true);assert(!policy.mayWrite(9016));
 policy.afterRead(true);assert(policy.mayWrite(9032));
 policy.afterWrite(false,0xffffff00u);
 policy.afterRead(true);assert(!policy.mayWrite(12));
 policy.afterRead(true);assert(!policy.mayWrite(43));assert(policy.mayWrite(44));
 policy.afterWrite(false,1300);policy.afterRead(true);policy.afterRead(true);
 assert(!policy.mayWrite(2199)&&policy.mayWrite(2200));policy.afterWrite(true,2210);
 assert(policy.mayWrite(3811));
 // A failed PUT at 1,000 ms, followed by a TLS reconnect and two control reads.
 // v39 would have withheld a ready upload until 2,500 ms.
 policy.afterWrite(false,1000);policy.afterRead(true);assert(!policy.mayWrite(1850));
 policy.afterRead(false);policy.afterRead(true);assert(!policy.mayWrite(1990));
 policy.afterRead(true);assert(policy.mayWrite(2070));
 CloudIoTiming io;
 io.read(0xfffffff0u,0x20u,200);assert(io.get.last==48&&io.gap.last==0);
 io.read(80,1279,-1);assert(io.get.peak==1199&&io.getErrors==1&&io.get.slow==1);
 io.read(1300,1340,200);assert(io.get.last==40&&io.gap.last==1308);
 io.write(500,570,204);io.write(600,730,503);io.write(800,840,200);
 assert(io.put.last==40&&io.put.peak==130&&io.putErrors==1&&io.putCode==200);
 assert(io.reportGap.peak==270&&io.reportGap.last==270); // failed middle PUT did not reset gap.
 io.write(841,900,204);assert(io.reportGap.last==60&&io.reportGap.peak==270);
 CloudIoTiming wrap;wrap.write(9,0xffffffe0u,204);wrap.write(0,0x10,200);assert(wrap.reportGap.last==48);
 CloudEnvelopeTiming env;
 const char* a="aa0123456789abcdef012345";
 const char* b="bb0123456789abcdef012345";
 assert(env.fresh(a,17,1400));assert(!env.fresh(a,17,2100)&&env.late==0);
 assert(!env.fresh(a,20,2030)&&env.late==1&&env.gaps==2&&env.lateAge==2030);
 assert(!env.fresh(a,20,2029)&&env.late==1);
 assert(!env.fresh(a,19,10)&&env.sequence==20);
 assert(env.fresh(a,21,1999));
 assert(!env.fresh(b,1,-1501)&&env.late==2&&env.lateAge==-1501&&env.gaps==2);
 assert(env.fresh(b,2,-1500));
}
""")
            subprocess.run(["clang++","-std=c++17","-I",str(root),str(p/"test.cpp"),"-o",str(p/"test")],check=True)
            subprocess.run([str(p/"test")],check=True)

    def test_http_client_applies_timeout_after_tls_handshake_and_preserves_auth(self):
        root = pathlib.Path("firmware/base_remote").resolve()
        production = (root/"CloudRemote.h").read_text()
        start = production.index("struct Http {")
        client = production[start:production.index("\n};", start) + 3]
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d)
            (p/"test.cpp").write_text(r"""
#include "CloudTransportPolicy.h"
#include <cassert>
#include <cstring>
#include <string>
struct String : std::string {
 using std::string::string;
 void concat(const char* s,int n){append(s,n);}
};
using esp_err_t=int;using esp_http_client_method_t=int;
enum {ESP_OK=0,ESP_FAIL=-1,ESP_ERR_NO_MEM=-2,ESP_ERR_INVALID_SIZE=-3,
      HTTP_EVENT_ON_CONNECTED=4,HTTP_EVENT_DISCONNECTED,HTTP_EVENT_ON_DATA,HTTP_METHOD_GET,HTTP_METHOD_PUT,HTTP_METHOD_POST};
struct Client;using esp_http_client_handle_t=Client*;
struct esp_http_client_event_t{Client* client;void* user_data;int event_id;int data_len=0;const char* data=nullptr;};
struct esp_http_client_config_t {
 const char* url;int crt_bundle_attach,timeout_ms; esp_err_t(*event_handler)(esp_http_client_event_t*);
 void* user_data;bool disable_auto_redirect;int buffer_size_tx;bool keep_alive_enable;
};
struct Client {esp_http_client_config_t cfg;bool opened=false;int timeout;
 void event(int id){esp_http_client_event_t e{this,cfg.user_data,id};cfg.event_handler(&e);}
};
int tlsLayer=0,tlsStack=0,tlsFlags=0,noDelayResult=-2;
int esp_http_client_get_socket(Client*){return 3;}
enum{IPPROTO_TCP=6,TCP_NODELAY=1};
int setsockopt(int fd,int p,int o,const int* v,int n){
 assert(fd==3&&p==6&&o==1&&*v==1&&n==sizeof(int));return 0;
}
int esp_crt_bundle_attach=1,lastTLS,connectBudget,requestBudget,testResult=ESP_OK;
Client* esp_http_client_init(esp_http_client_config_t* c){return new Client{*c,false,c->timeout_ms};}
void esp_http_client_set_timeout_ms(Client* c,int t){c->timeout=t;}
void esp_http_client_cleanup(Client* c){c->event(HTTP_EVENT_DISCONNECTED);delete c;}
void esp_http_client_set_url(Client*,const char*){}
void esp_http_client_set_method(Client*,int){}
void esp_http_client_set_header(Client*,const char*,const char*){}
void esp_http_client_set_post_field(Client*,const char*,size_t){}
int esp_http_client_get_errno(Client*){return 110;}
int esp_http_client_get_and_clear_last_tls_error(Client*,int* detail,int* flags){*detail=123;*flags=7;return 234;}
int esp_http_client_get_status_code(Client*){return 200;}
int esp_http_client_perform(Client* c){
 connectBudget=c->timeout;
 if(!c->opened){c->opened=true;c->event(HTTP_EVENT_ON_CONNECTED);}
 requestBudget=c->timeout;return testResult;
}
""" + client + r"""
int main(){
 Http http;
 assert(http.call("test",HTTP_METHOD_POST,"",true)==200&&connectBudget==4500&&requestBudget==4500&&noDelayResult==0);
 http.close();
 assert(http.call("test",HTTP_METHOD_GET,"")==200&&connectBudget==2400&&requestBudget==1200);
 assert(http.call("test",HTTP_METHOD_PUT,"data")==200&&connectBudget==1000&&requestBudget==1000);
 testResult=42;
 assert(http.call("test",HTTP_METHOD_GET,"")==-1&&connectBudget==1200);
 assert(http.idfError==42&&http.socketErr==110&&lastTLS==123&&tlsLayer==234&&tlsStack==123&&tlsFlags==7&&!http.connected);
 testResult=ESP_OK;
 assert(http.call("test",HTTP_METHOD_GET,"")==200&&connectBudget==2400&&requestBudget==1200);
 http.close();
}
""")
            subprocess.run(["clang++","-std=c++17","-I",str(root),str(p/"test.cpp"),"-o",str(p/"test")],check=True)
            subprocess.run([str(p/"test")],check=True)
