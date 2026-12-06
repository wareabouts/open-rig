#pragma once
// Included inside CloudRemote after the shared authenticated envelope validator.
#if OPENRIG_RTDB_WEBSOCKET
enum WsFault {WsRenew=1,WsWiFi,WsAlloc,WsConnect,WsRead,WsOversize,WsProtocol,WsAuthDenied,WsListenDenied,WsPutDenied,WsWrite,WsTimeout,WsRedirect,WsLocal};
struct RigWebSocket{
 static constexpr const char* host="openrig-cd7c9-default-rtdb.firebaseio.com";
 esp_transport_handle_t tls=nullptr,ws=nullptr;
 // Allocate RX only after TLS has obtained its handshake workspace.
 FirebaseFrameInfo info;
 char* rx=nullptr;static constexpr int rxCap=2160;
 ~RigWebSocket(){captureWsFrame(info);if(ws){esp_transport_close(ws);esp_transport_destroy(ws);}if(tls)esp_transport_destroy(tls);free(rx);}
 int open(){
  tls=esp_transport_ssl_init();if(!tls)return WsAlloc;
  esp_transport_ssl_crt_bundle_attach(tls,esp_crt_bundle_attach);
  ws=esp_transport_ws_init(tls);if(!ws)return WsAlloc;
  esp_transport_ws_config_t cfg={};cfg.ws_path="/.ws?v=5&ns=openrig-cd7c9-default-rtdb";
  if(esp_transport_ws_set_config(ws,&cfg)!=ESP_OK)return WsAlloc;
  if(esp_transport_connect(ws,host,443,2400)<0){
   lastHttp=esp_transport_ws_get_upgrade_request_status(ws);return WsConnect;
  }
  int one=1,fd=esp_transport_get_socket(tls);
  noDelayResult=fd<0?-1:setsockopt(fd,IPPROTO_TCP,TCP_NODELAY,&one,sizeof(one));
  rx=(char*)malloc(rxCap+1);return rx?0:WsAlloc;
 }
 // Only setup/authentication messages complete synchronously. Reports use
 // pump() once per worker turn so incoming commands take priority.
 int pump(WsTextUpload& tx){
  int result=tx.step(millis(),[&](){return esp_transport_poll_write(tls,0);},
   [&](const char* frame,int len,int ms){errno=0;int rc=esp_transport_write(tls,frame,len,ms);tx.lastErrno=errno;return rc;},
   [](uint8_t* mask){esp_fill_random(mask,4);});
  if(result<0)captureWsWrite(tx);return result;
 }
 bool message(const char* a,const char* b="",const char* c=""){
  WsTextUpload tx;tx.begin(a,b,c,millis());
  for(;;){int result=pump(tx);if(result)return result>0;delay(1);}
 }
 // Read one bounded control/ack JSON frame. The SDK emits single messages for
 // this subscription size. An unsupported frame ends the session without motion.
 bool buffered(){return esp_transport_poll_read(ws,0)>0;}
 int receive(int waitMs=12){
  int ready=esp_transport_poll_read(ws,waitMs);if(ready<=0)return ready<0?-WsRead:0;
  int n=esp_transport_read(ws,rx,rxCap,180);if(n<=0)return n<0?-WsRead:0;
  int total=esp_transport_ws_get_read_payload_len(ws);
  info.sub=0;info.layer=info.action=info.version=info.ack=info.path=0;
  info.opcode=esp_transport_ws_get_read_opcode(ws);info.fin=esp_transport_ws_get_fin_flag(ws);
  info.length=total<0?0:uint32_t(total)>65535?65535:total;
  if(total<1||total>rxCap||n>total){info.sub=1;return -WsOversize;}
  if(info.opcode!=WS_TRANSPORT_OPCODES_TEXT||!info.fin){info.sub=2;return -WsProtocol;}
  uint32_t began=millis();
  while(n<total){uint32_t age=millis()-began;if(age>=180)return -WsRead;
   int more=esp_transport_read(ws,rx+n,total-n,180-age);if(more<=0)return -WsRead;n+=more;}
  rx[n]=0;return n;
 }
};
// Own the existing RTC snapshot until all outgoing fragments have been sent.
struct WsReportUpload{
 WsTextUpload tx;char prefix[160];bool locked=false;
 void start(const char* path,uint32_t id,uint32_t now){
  locked=true;snprintf(prefix,sizeof(prefix),"{\"t\":\"d\",\"d\":{\"r\":%lu,\"a\":\"p\",\"b\":{\"p\":\"%s\",\"d\":",(unsigned long)id,path);
  tx.begin(prefix,latestReport,"}}}",now);
 }
 void release(){if(locked){locked=false;xSemaphoreGive(reportLock);}}
 ~WsReportUpload(){release();}
};
struct WsJson {cJSON* j;explicit WsJson(char* text):j(cJSON_Parse(text)){}~WsJson(){cJSON_Delete(j);}};
static int websocketSession(const String& token,uint32_t refreshed){
 RigWebSocket sock;++wsJoins;wsStage=0;phase="connecting cloud socket";
 int error=sock.open();if(error)return error;
 FirebaseWireState state;state.start=millis();char control[72],report[72];
 snprintf(control,sizeof(control),"/rigLive/%s/control",unit);snprintf(report,sizeof(report),"/rigLive/%s/report",unit);
 uint32_t lastPush=0,snapshotAt=0;bool snapshotWanted=false,havePush=false,claimRefresh=false;WsReportUpload upload;
 uint32_t lateId=0,lastMotion=0;bool haveMotion=false;unsigned burst=0;
 for(;;){
  if(localPriority.load())return WsLocal;
  if(WiFi.status()!=WL_CONNECTED)return WsWiFi;
  if(renewRequested.load()||millis()-refreshed>3000000)return WsRenew;
  sock.info.stage=state.stage;int n=sock.receive(upload.locked?1:12);if(n<0){io.read(millis(),millis(),-1);return -n;}
  if(n&&strcmp(sock.rx,"0")){
   WsJson doc(sock.rx);cJSON* frame=doc.j;auto d=cJSON_GetObjectItemCaseSensitive(frame,"d");
   if(!cJSON_IsObject(d)){sock.info.sub=doc.j?4:3;return WsProtocol;}
   if(!strcmp(str(frame,"t"),"c")){
    sock.info.layer=1;const char* op=str(d,"t");sock.info.action=!strcmp(op,"h")?1:!strcmp(op,"r")?2:!strcmp(op,"o")?3:9;
    if(!strcmp(op,"r"))return WsRedirect;
    if(!strcmp(op,"h")){
     auto hello=cJSON_GetObjectItemCaseSensitive(d,"d");
     auto v=cJSON_GetObjectItemCaseSensitive(hello,"v");sock.info.version=cJSON_IsString(v)?1:cJSON_IsNumber(v)?2:3;
     if(!(cJSON_IsString(v)&&!strcmp(v->valuestring,"5")||cJSON_IsNumber(v)&&v->valuedouble==5)||!state.hello()){sock.info.sub=5;return WsProtocol;}
     // The hello shard hint is never used as a credential destination.
     if(!sock.message("{\"t\":\"d\",\"d\":{\"r\":1,\"a\":\"auth\",\"b\":{\"cred\":\"",token.c_str(),"\"}}}"))return WsWrite;
    }else if(strcmp(op,"o")){sock.info.sub=6;return WsProtocol;}
   }else if(!strcmp(str(frame,"t"),"d")){
    sock.info.layer=2;auto r=cJSON_GetObjectItemCaseSensitive(d,"r"), b=cJSON_GetObjectItemCaseSensitive(d,"b");
    if(cJSON_IsNumber(r)){
     uint32_t id=r->valueint;sock.info.ack=id==1?1:id==2?2:id==state.pending?3:4;bool ok=!strcmp(str(b,"s"),"ok");
     if(!ok)return state.stage==FirebaseWireState::Auth?WsAuthDenied:state.stage==FirebaseWireState::Listen?WsListenDenied:WsPutDenied;
     bool put=state.pending&&id==state.pending;
     if(!state.ack(id,true,millis())){sock.info.sub=7;return WsProtocol;}
     if(id==1){
      if(!sock.message("{\"t\":\"d\",\"d\":{\"r\":2,\"a\":\"q\",\"b\":{\"p\":\"",control,"\",\"h\":\"\"}}}"))return WsWrite;
     }else if(put){if(millis()-state.sent>FirebaseWireState::ackSoft){
       if(lateId!=id)++wsLateAcks;++wsRecoveredAcks;uint32_t lag=millis()-state.sent;if(lag>wsMaxRecovered.load())wsMaxRecovered=lag;
      }++wsAcks;lastHttp=200;io.write(state.sent,millis(),200);phase="online";}
    }else{
     const char* action=str(d,"a");sock.info.action=!strcmp(action,"d")?1:!strcmp(action,"m")?2:!strcmp(action,"ac")?3:
       !strcmp(action,"c")?4:!strcmp(action,"sd")?5:!strcmp(action,"apc")?6:9;
     sock.info.path=FirebaseFrameInfo::samePath(str(b,"p"),control);
     if(!strcmp(action,"ac"))return WsAuthDenied;
     if(!strcmp(action,"c"))return WsListenDenied;
     // The hosted controller replaces exactly one complete control slot.
     if(!strcmp(action,"apc"))return WsAuthDenied;
     if(!strcmp(action,"sd")){++wsIgnored;continue;}
     if(strcmp(action,"d")&&strcmp(action,"m")){sock.info.sub=8;return WsProtocol;}
     // Firebase may deliver the initial listen data before the q reply.
     // Reject the entire initial snapshot regardless of its shape.
     if(!state.accepts()){++wsIgnored;continue;}
     if(strcmp(action,"d")||sock.info.path<1||sock.info.path>2){sock.info.sub=9;return WsProtocol;}
     auto slot=cJSON_GetObjectItemCaseSensitive(b,"d");
     bool changedOwner=!havePush||millis()-lastPush>CloudInput::idleLeaseMs||strcmp(envelope.session,str(slot,"session"));
     if(state.accepts()&&enqueueEnvelope(slot,true,state.fence)){
      if(changedOwner)claimRefresh=true;
      // The snapshot's repeated recent rows can only increase report frequency.
      // They never alter the event dispatcher's per-event age and sequence checks.
      const char* rows=str(slot,"events");
      if(strstr(rows,",J ")||strstr(rows,",JSTART ")||strstr(rows,",JEND ")||strstr(rows,",JSTOP")||
         strstr(rows,",PAN_")||strstr(rows,",B ")||strstr(rows,",BSTART ")||strstr(rows,",BEND ")||
         strstr(rows,",BRELEASE ")||strstr(rows,",STOP")){lastMotion=millis();haveMotion=true;}
      lastPush=millis();havePush=true;++wsPushes;io.read(lastPush,lastPush,200);
     }
    }
   }else{sock.info.sub=10;return WsProtocol;}
  }
  wsStage=state.stage;
  // Drain a bounded burst before judging the ACK or emitting another fragment.
  // The SDK poll includes both buffered WS upgrade bytes and decrypted TLS bytes.
  if(n>0&&burst<4&&sock.buffered()){++burst;continue;}burst=0;
  uint32_t now=millis();
  if(state.ackLate(now)&&lateId!=state.pending){lateId=state.pending;++wsLateAcks;}
  if(state.expired(now,havePush&&now-lastPush<=800)){
   if(state.pending){++wsExpiredAcks;wsTimeoutAge=now-state.sent;io.write(state.sent,now,-1);}
   return WsTimeout;
  }
  // Keep the status path live. Only one report can be awaiting acknowledgment.
  bool active=havePush&&millis()-lastPush<=CloudInput::idleLeaseMs;
  if(state.canSend()&&(claimRefresh||state.stage==FirebaseWireState::FirstReport||millis()-state.sent>=(active?(haveMotion&&now-lastMotion<2200?150u:250u):6000u))){
   if(!snapshotWanted){snapshotAt=millis();wantReport=true;snapshotWanted=true;}
   if((!wantReport||millis()-snapshotAt>=16)&&xSemaphoreTake(reportLock,0)==pdTRUE){
    if(latestReport[0]){
     uint32_t sent=millis(),id=state.report(sent);
     lastPutSampleAge=sent-reportBuiltAt;if(lastPutSampleAge.load()>maxPutSampleAge.load())maxPutSampleAge=lastPutSampleAge.load();
     upload.start(report,id,sent);snapshotWanted=claimRefresh=false;
    }else xSemaphoreGive(reportLock);
   }
  }
  if(upload.locked){
   int result=sock.pump(upload.tx);
   if(result<0){io.write(state.sent,millis(),-1);return WsWrite;}
   if(result>0)upload.release();
  }
 }
}
#endif
