#pragma once
#include <Preferences.h>
#include <WiFi.h>
#include <atomic>
#include <esp_http_client.h>
#include <esp_transport_ssl.h>
#include <esp_transport_ws.h>
#include "FirebaseWireState.h"
#include "WsTextUpload.h"
#include <esp_random.h>
#include <esp_crt_bundle.h>
#include <cJSON.h>
#include <lwip/sockets.h>
#include <lwip/tcp.h>
#include <time.h>
#include "CloudInput.h"
#include "CloudTiming.h"
#include "CloudTransportPolicy.h"
#include "StatusJson.h"

// All DNS, TLS and database I/O stays on the worker. The motion loop only
// copies bounded frames. Credentials never enter a board report or journal.
namespace CloudRemote {
static std::atomic<bool> linkDropped(false),localPriority(false);
// Only the authenticated LAN owner can pause TLS. Keep it paused briefly
// through local reconnects to avoid a new handshake competing for Wi-Fi RAM.
static void localSession(bool owned,uint32_t now){
 static uint32_t last=0;
 if(owned)last=now;
 localPriority=owned||(localPriority.load()&&uint32_t(now-last)<3000);
}
static std::atomic<uint32_t> wsJoins(0),wsAcks(0),wsPushes(0),wsStage(0),wsFault(0);
static std::atomic<uint32_t> wsFailureFrame[11]={},wsIgnored(0),wsTxFailure[5]={};
static std::atomic<uint32_t> wsLateAcks(0),wsRecoveredAcks(0),wsMaxRecovered(0),wsExpiredAcks(0),wsTimeoutAge(0);
static std::atomic<int> wsTxRC(0),wsTxErrno(0);
static void captureWsWrite(const WsTextUpload& tx){
 const uint32_t v[]={uint32_t(tx.failure),uint32_t(tx.offset),uint32_t(tx.total),uint32_t(tx.wireSize),millis()-tx.began};
 for(unsigned n=0;n<5;n++)wsTxFailure[n]=v[n];wsTxRC=tx.lastRC;wsTxErrno=tx.lastErrno;
}
static void captureWsFrame(const FirebaseFrameInfo& i){
 const uint32_t v[]={wsJoins.load(),i.stage,i.sub,i.opcode,i.fin,i.length,i.layer,i.action,i.version,i.ack,i.path};
 for(unsigned n=0;n<11;n++)wsFailureFrame[n]=v[n];
}
static const char* db="https://openrig-cd7c9-default-rtdb.firebaseio.com/rigLive/";
static const char* exchange="https://securetoken.googleapis.com/v1/token?key=AIzaSyAQ2vxsLr-md3q-yoyf_4rK6bnsRPcHcYw";
static char unit[37]={},boot[17]={};
static std::atomic<const char*> phase("unpaired");
static std::atomic<bool> live(false);
static QueueHandle_t incoming=nullptr;
static SemaphoreHandle_t reportLock=nullptr;
// Only telemetry lives in RTC slow RAM. Keep byte-addressable heap available for TLS.
static RTC_SLOW_ATTR char latestReport[4160]={};
static uint32_t reportGeneration=0,reportBuiltAt=0; // protected by reportLock
static std::atomic<bool> wantReport(false);
static std::atomic<uint32_t> lastPutSampleAge(0),maxPutSampleAge(0);
static std::atomic<int> noDelayResult(-2);
static constexpr char reportPrefix[]="{\"at\":{\".sv\":\"timestamp\"},\"board\":";
static constexpr size_t prefixLen=sizeof(reportPrefix)-1;
static char* beginDirectReport(){
 if(!live||xSemaphoreTake(reportLock,0)!=pdTRUE)return nullptr;
 memcpy(latestReport,reportPrefix,prefixLen);return latestReport+prefixLen;
}
// The source JSON uses one contiguous group for on-device/USB details.
static void omitLocalDetails(char* json,size_t from,size_t to){
 size_t n=strlen(json);if(from<to&&to<n&&json[from]==','&&json[to]==',')memmove(json+from,json+to,n-to+1);
}
static void finishDirectReport(bool ok,size_t from=0,size_t to=0){
 if(ok){omitLocalDetails(latestReport+prefixLen,from,to);size_t n=strlen(latestReport);latestReport[n++]='}';latestReport[n]=0;
   ++reportGeneration;reportBuiltAt=millis();wantReport=false;}
 else latestReport[0]=0;
 xSemaphoreGive(reportLock);
}
static std::atomic<int> lastHttp(0),lastTLS(0);

static CloudInput input;
static std::atomic<bool> renewRequested{false};
static std::atomic<unsigned> authGeneration{0};
static CloudIoTiming io;
struct TransportFault {std::atomic<int> idf{0},socketErr{0};};
static TransportFault getFault,putFault;
static CloudEnvelopeTiming envelope;
static std::atomic<int> tlsLayer{0},tlsStack{0},tlsFlags{0};
static void appendTiming(StatusJson& j){
 // Last envelope/event examined, plus board uptime of the last owner renewal.
 // Advancing these markers alone does not mean a motion command was accepted.
 const uint32_t ws[]={wsJoins.load(),wsStage.load(),wsAcks.load(),wsPushes.load(),wsFault.load()};j.uints("cloud_ws",ws);
 uint32_t wf[11];for(unsigned n=0;n<11;n++)wf[n]=wsFailureFrame[n].load();j.uints("cloud_ws_frame",wf);j.number("cloud_ws_ignored",wsIgnored.load());
 uint32_t tx[5];for(unsigned n=0;n<5;n++)tx[n]=wsTxFailure[n].load();j.uints("cloud_ws_tx",tx);j.pair("cloud_ws_write_rc",wsTxRC.load(),wsTxErrno.load());
 const uint32_t ack[]={wsLateAcks.load(),wsRecoveredAcks.load(),wsMaxRecovered.load(),wsExpiredAcks.load(),wsTimeoutAge.load()};j.uints("cloud_ws_ack",ack);
 const uint32_t cursor[]={input.seq,input.event,input.seen};j.uints("cloud_rx",cursor);j.pair("cloud_settled_head",input.settledHeadCount,input.lastSettledHead);
 j.pair("cloud_tls_failure",tlsLayer.load(),tlsStack.load());j.number("cloud_cert_flags",tlsFlags.load());
 j.pair("cloud_get_ms",io.get.last.load(),io.get.peak.load());
 j.pair("cloud_put_ms",io.put.last.load(),io.put.peak.load());
 j.pair("cloud_gap_ms",io.gap.last.load(),io.gap.peak.load());
 j.pair("cloud_report_gap_ms",io.reportGap.last.load(),io.reportGap.peak.load());
 j.pair("cloud_upload_age",lastPutSampleAge.load(),maxPutSampleAge.load());j.number("cloud_nodelay",noDelayResult.load());
 j.pair("cloud_io_status",io.getCode.load(),io.putCode.load());
 j.pair("cloud_io_errors",io.getErrors.load(),io.putErrors.load());
 j.pair("cloud_io_idf",getFault.idf.load(),putFault.idf.load());
 j.pair("cloud_io_errno",getFault.socketErr.load(),putFault.socketErr.load());
 j.pair("cloud_late",envelope.late.load(),input.lateEvents);
 j.pair("cloud_late_age",envelope.lateAge.load(),input.lastLateAge);
 j.number("cloud_slow_presence",input.slowPresence);j.number("cloud_seq_gap",envelope.gaps.load());
}
static bool safeText(const String& s,size_t lo,size_t hi,bool token){
 if(s.length()<lo||s.length()>hi)return false;
 for(auto c:s)if(!isalnum((unsigned char)c)&&!(token&&(c=='_'||c=='-'||c=='.')))return false;
 return true;
}
static bool provision(const String& value){
 int pos=value.indexOf(' ');if(pos<0)return false;
 String user=value.substring(0,pos),key=value.substring(pos+1);
 if(!safeText(user,20,36,false)||!safeText(key,40,660,true))return false;
 Preferences p;if(!p.begin("rig-cloud",false))return false;
 bool ok=p.putString("identity",value)==value.length();p.end();return ok;
}
struct Http {
 esp_http_client_handle_t client=nullptr;String body;bool overflow=false,connected=false;
 int requestMs=CloudTransportPolicy::authMs;
 int idfError=0,socketErr=0;
 static esp_err_t data(esp_http_client_event_t* e){
  auto& self=*static_cast<Http*>(e->user_data);
  if(e->event_id==HTTP_EVENT_ON_CONNECTED){
   self.connected=true;esp_http_client_set_timeout_ms(e->client,self.requestMs);
   // Small successive TLS records (HTTP headers and body) should not wait
   // for the peer's delayed ACK before the next segment leaves the ESP32.
   int one=1,fd=esp_http_client_get_socket(e->client);
   noDelayResult=fd<0?-1:setsockopt(fd,IPPROTO_TCP,TCP_NODELAY,&one,sizeof(one));
  }else if(e->event_id==HTTP_EVENT_DISCONNECTED)self.connected=false;
  if(e->event_id==HTTP_EVENT_ON_DATA&&e->data_len>0){
   if(self.body.length()+e->data_len>5000){self.overflow=true;return ESP_FAIL;}
   self.body.concat((const char*)e->data,e->data_len);
  }return ESP_OK;
 }
 void close(){if(client){esp_http_client_cleanup(client);client=nullptr;}connected=false;}
 int call(const String& url,esp_http_client_method_t method,const char* payload,bool form=false){
  body="";overflow=false;idfError=socketErr=0;
  bool writing=method==HTTP_METHOD_PUT;
  requestMs=CloudTransportPolicy::timeout(form,true,writing);
  int timeout=CloudTransportPolicy::timeout(form,connected,writing);
  if(!client){esp_http_client_config_t config={};config.url=url.c_str();config.crt_bundle_attach=esp_crt_bundle_attach;config.timeout_ms=timeout;config.event_handler=data;config.user_data=this;config.disable_auto_redirect=true;config.buffer_size_tx=1792;config.keep_alive_enable=true;client=esp_http_client_init(&config);}
  if(!client){idfError=ESP_ERR_NO_MEM;return -1;}
  esp_http_client_set_url(client,url.c_str());esp_http_client_set_method(client,method);esp_http_client_set_timeout_ms(client,timeout);
  esp_http_client_set_header(client,"Content-Type",form?"application/x-www-form-urlencoded":"application/json");
  esp_http_client_set_post_field(client,payload,strlen(payload));
  auto result=esp_http_client_perform(client);
  if(result!=ESP_OK||overflow){idfError=overflow?ESP_ERR_INVALID_SIZE:result;socketErr=esp_http_client_get_errno(client);int detail=0,flags=0;int layer=esp_http_client_get_and_clear_last_tls_error(client,&detail,&flags);
   if(layer||detail||flags){tlsLayer=layer;tlsStack=detail;tlsFlags=flags;}lastTLS=detail;close();return -1;}lastTLS=0;return esp_http_client_get_status_code(client);
 }
};
static const char* str(cJSON* j,const char* k){auto v=cJSON_GetObjectItemCaseSensitive(j,k);return cJSON_IsString(v)?v->valuestring:"";}
static bool enqueueEnvelope(cJSON* j,bool fenced,uint32_t fence){
   auto seq=cJSON_GetObjectItemCaseSensitive(j,"seq");auto at=cJSON_GetObjectItemCaseSensitive(j,"at");
   const char* id=str(j,"session");const char* events=str(j,"events");
   if(!strcmp(str(j,"boot"),boot)&&strlen(id)==24&&cJSON_IsNumber(seq)&&seq->valuedouble>=1&&seq->valuedouble<=2147483647&&
      cJSON_IsNumber(at)&&at->valuedouble>=0&&at->valuedouble<1.e15&&strlen(events)<=850){
    struct timeval tv;gettimeofday(&tv,nullptr);
    int64_t age=int64_t(tv.tv_sec)*1000+tv.tv_usec/1000-int64_t(at->valuedouble);
    if(envelope.fresh(id,uint32_t(seq->valuedouble),age)){
     CloudFrame f;memcpy(f.session,id,25);strlcpy(f.events,events,sizeof(f.events));f.seq=uint32_t(seq->valuedouble);f.fenced=fenced;f.minTick=fence;
     xQueueOverwrite(incoming,&f);return true;
    }
   }
 return false;
}
#include "CloudWebSocket.h"
static void worker(void*){
 Preferences p;String refresh;{p.begin("rig-cloud",true);String stored=p.getString("identity","");p.end();
 int pos=stored.indexOf(' ');refresh=stored.substring(pos+1);}
 String idToken,base=String(db)+unit+"/";
 Http http;uint32_t refreshed=0,sent=0,fastUntil=0,sentGeneration=0;CloudTransportPolicy scheduling;
 bool clockStarted=false;
 for(;;){
  if(localPriority.load()){http.close();wantReport=false;phase="paused for local Wi-Fi";delay(100);continue;}
  if(WiFi.status()!=WL_CONNECTED){phase="waiting for Wi-Fi";http.close();delay(500);continue;}
  if(!clockStarted){configTime(0,0,"time.google.com","pool.ntp.org");clockStarted=true;}
  if(time(nullptr)<1700000000){phase="syncing clock";delay(500);continue;}
  if(renewRequested.exchange(false)){http.close();idToken="";}
  if(!idToken.length()||millis()-refreshed>3000000){
   phase="authenticating";http.close();
   int code=lastHttp=http.call(exchange,HTTP_METHOD_POST,("grant_type=refresh_token&refresh_token="+refresh).c_str(),true);
   auto j=cJSON_Parse(http.body.c_str());
   idToken=str(j,"id_token");String user=str(j,"user_id"),next=str(j,"refresh_token");cJSON_Delete(j);http.close();{String discard(std::move(http.body));}
   if(code!=200||!idToken.length()||user!=unit){idToken="";phase=code<0?"secure connection failed; retrying":code==400||code==401?"auth failed; pair by USB":"token service unavailable; retrying";delay(5000);continue;}
   if(next.length()&&next!=refresh&&safeText(next,40,660,true)){refresh=next;provision(String(unit)+" "+refresh);}
   ++authGeneration;refreshed=millis();
  }
#if OPENRIG_RTDB_WEBSOCKET
  int fault=websocketSession(idToken,refreshed);
  if(fault!=WsLocal)wsFault=fault;linkDropped=true;wantReport=false;
  if(fault==WsLocal)continue;
  if(fault==WsAuthDenied)idToken="";
  if(fault!=WsRenew){phase="cloud socket interrupted; retrying";delay(400);}
#else
  bool fast=int32_t(fastUntil-millis())>0;
  // Read control first on every pass. Even a failing report upload must
  // not cancel the next poll or impose its retry delay on control reads.
  uint32_t getAt=millis();
  int code=lastHttp=http.call(base+"control.json?auth="+idToken,HTTP_METHOD_GET,"");
  io.read(getAt,millis(),code);scheduling.afterRead(code==200);
  if(code<0){getFault.idf=http.idfError;getFault.socketErr=http.socketErr;}
  if(code!=200){phase="command link offline";http.close();if(code==401)idToken="";}
  else{
   auto j=cJSON_Parse(http.body.c_str());if(enqueueEnvelope(j,false,0)){fastUntil=millis()+CloudInput::idleLeaseMs;fast=true;}
   cJSON_Delete(j);phase="online";
  }
  if(code==200&&scheduling.mayWrite(millis())&&(!sent||millis()-sent>(fast?200u:6000u))){
   // Request a current sample after the GET. The loop consumes its command
   // before building this sample, even while a previous USB report drains.
   wantReport=true;uint32_t requestAt=millis();
   while(wantReport&&millis()-requestAt<12)delay(1);
   if(xSemaphoreTake(reportLock,0)!=pdTRUE){delay(1);continue;}
   if(latestReport[0]&&(!fast||sentGeneration!=reportGeneration)){
    uint32_t generation=reportGeneration,putAt=millis();
    lastPutSampleAge=putAt-reportBuiltAt;if(lastPutSampleAge.load()>maxPutSampleAge.load())maxPutSampleAge=lastPutSampleAge.load();
    int result=lastHttp=http.call(base+"report.json?print=silent&auth="+idToken,HTTP_METHOD_PUT,latestReport);
    xSemaphoreGive(reportLock);io.write(putAt,millis(),result);
    bool retryPut=result!=204&&result!=200;scheduling.afterWrite(!retryPut,millis());
    if(result<0){putFault.idf=http.idfError;putFault.socketErr=http.socketErr;}
    if(retryPut){phase=result==401||result==403?"access denied; check pairing":"report failed; retrying";http.close();if(result==401)idToken="";}
    else{sent=millis();sentGeneration=generation;}
   }else xSemaphoreGive(reportLock);
  }
  delay(code!=200?250:(fast?16:450));
#endif
 }
}
static void begin(){
 snprintf(boot,sizeof(boot),"%08lx%08lx",(unsigned long)esp_random(),(unsigned long)esp_random());
 Preferences p;if(!p.begin("rig-cloud",true))return;String identity=p.getString("identity","");p.end();
 int pos=identity.indexOf(' ');if(pos<0||!safeText(identity.substring(0,pos),20,36,false))return;
 strlcpy(unit,identity.substring(0,pos).c_str(),sizeof(unit));incoming=xQueueCreate(1,sizeof(CloudFrame));reportLock=xSemaphoreCreateMutex();
 if(!incoming||!reportLock||xTaskCreate(worker,"cloud-link",9216,nullptr,1,nullptr)!=pdPASS){phase="not enough memory";return;}live=true;
}
static void publish(const char* json,size_t from=0,size_t to=0){if(live&&xSemaphoreTake(reportLock,0)==pdTRUE){int n=snprintf(latestReport,sizeof(latestReport),"{\"at\":{\".sv\":\"timestamp\"},\"board\":%s}",json);if(n<0||size_t(n)>=sizeof(latestReport))latestReport[0]=0;else{omitLocalDetails(latestReport+prefixLen,from,to);++reportGeneration;reportBuiltAt=millis();wantReport=false;}xSemaphoreGive(reportLock);}}
}
