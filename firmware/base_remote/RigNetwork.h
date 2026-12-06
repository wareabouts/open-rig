#pragma once
#include <WiFi.h>
#include <memory>
#include <new>
#include "StationBook.h"
#include <atomic>
#include <ESPmDNS.h>
#include <Preferences.h>
#include <mbedtls/md.h>
#include <esp_system.h>
#include <lwip/sockets.h>
#include "PendingNetworkWrite.h"
#include "SignedReport.h"
#include "LocalStatusValues.h"
#include "LatestLocalStatus.h"
// Version 1 wire contract is documented in docs/NETWORK.md.
class RigNetwork {
 WiFiServer server{9050};WiFiClient peer;Preferences prefs;
 // Telemetry may recover from a short TCP stall; motor leases remain independent.
 SizedNetworkWrite<160> handshake{2500};
 uint32_t admittedAt=0,allocationAttempt=0;
 using LocalFrame=SizedNetworkWrite<4096+80>; // maximum StatusJson plus sequence and HMAC
 std::unique_ptr<LocalFrame> outgoing;uint32_t pastBlocked=0,pastAge=0;String key,cn,sn,input;uint32_t rx=0,tx=0,opened=0;bool authenticated=false,advertised=false,lost=false;
 mbedtls_md_context_t signing;bool signingReady=false;uint8_t signingKey[32];
 bool prepareSigning(){
  if(!hex(key,64))return false;
  for(int i=0;i<32;i++){char pair[3]={key[i*2],key[i*2+1],0};signingKey[i]=strtoul(pair,nullptr,16);}
  if(!signingReady){mbedtls_md_init(&signing);signingReady=mbedtls_md_setup(&signing,mbedtls_md_info_from_type(MBEDTLS_MD_SHA256),1)==0;}
  return signingReady;
 }
 bool signParts(const char* const* parts,const size_t* sizes,size_t count,char* hexOut){
  uint8_t digest[32];if(!signingReady)return false;
  int result=mbedtls_md_hmac_starts(&signing,signingKey,sizeof(signingKey));
  for(size_t i=0;i<count&&!result;i++)result=mbedtls_md_hmac_update(&signing,(const uint8_t*)parts[i],sizes[i]);
  if(!result)result=mbedtls_md_hmac_finish(&signing,digest);
  if(result){signingErrors++;return false;}
  for(int i=0;i<32;i++)sprintf(hexOut+i*2,"%02x",digest[i]);return true;
 }
 String sign(const String &text){char digest[65];const char* parts[]={text.c_str()};size_t sizes[]={text.length()};return signParts(parts,sizes,1,digest)?String(digest):String("");}
 bool equal(const String &a,const String &b){if(a.length()!=64||a.length()!=b.length())return false;uint8_t difference=0;for(size_t i=0;i<a.length();i++)difference|=a[i]^b[i];return difference==0;}
 String session(){return cn+"|"+sn+"|";}
 bool hex(const String &s,size_t count){if(s.length()!=count)return false;for(char c:s)if(!isxdigit(c))return false;return true;}
 template<class Frame> bool flushFrame(Frame& frame){
  if(frame.flush([&](const char* p,size_t n){return ::send(peer.fd(),p,n,MSG_DONTWAIT);},millis()))return true;
  char error[80];snprintf(error,sizeof(error),"Send errno %d age %lu bytes %u",frame.lastError,(unsigned long)(millis()-frame.started),unsigned(frame.size-frame.offset));
  drop(error);return false;
 }
 void flush(){
  if(handshake.pending()&&!flushFrame(handshake))return;
  if(outgoing)flushFrame(*outgoing);
 }
 void send(const String &s){
  if(!handshake.queue(s.c_str(),s.length(),millis())){drop("Handshake frame overflow");return;}
  flush();
 }
 void drop(const char* reason="Peer disconnected"){lastDrop=reason;dropCount++;handshake.clear();latest.close();if(outgoing){pastBlocked+=outgoing->blockedWrites;pastAge=max(pastAge,outgoing->maxFrameAge);outgoing.reset();}lost=lost||authenticated;authenticated=false;peer.stop();input="";}
 public:
 uint32_t sendBlockedWrites()const{return pastBlocked+(outgoing?outgoing->blockedWrites:0);}
 uint32_t sendMaxFrameAge()const{return outgoing?max(pastAge,outgoing->maxFrameAge):pastAge;}
 String id,lastDrop="none";uint32_t dropCount=0,signingErrors=0;
 String savedName,stationMac;
 uint32_t joinAt=0;
 bool joinWindow=false,wasConnected=false;
 uint32_t remaining(uint32_t now){
  if(connected()){visible=1;wasConnected=true;joinWindow=false;return 0;}
  if(wasConnected){visible=-1;wasConnected=false;joinWindow=true;joinAt=now;}
  if(now-joinAt>=20000)joinWindow=false;
  return joinWindow?20000-(now-joinAt):0;
 }
 StationBook book;
 // -1 means unknown. Never report a failed scan as an absent network.
 int visible=-1;
 bool scanning=false;
 void pollScan(){
  if(!scanning)return;
  int found=WiFi.scanComplete();
  if(found==WIFI_SCAN_RUNNING&&millis()-joinAt<6000)return;
  if(found>=0){
   visible=0;
   for(int i=0;i<found;i++)if(WiFi.SSID(i)==savedName){visible=1;break;}
  }
  WiFi.scanDelete();scanning=false;
  // Still try a hidden SSID. Keep a single countdown across scan and join.
  uint32_t started=joinAt;
  startStation(book.entries[0].name,book.entries[0].pass);
  joinAt=started;
 }
 bool store(const StationBook& next){
  if(prefs.putBytes("networks1",&next,sizeof(next))!=sizeof(next)){
   setupState="save_failed";return false;
  }
  book=next;return true;
 }
 void select(unsigned i){
  if(i>=book.count)return;
  StationBook next=book;next.use(i);
  if(i&&!store(next))return;
  retry();
 }
 void retry(){
  if(!book.count)return;
  ++setupAttempt;
  restart();
 }
 void restart(){
  if(authenticated||peer.connected())drop("Wi-Fi restart");
  if(advertised){MDNS.end();server.end();advertised=false;}
  scanning=joinWindow=wasConnected=false;visible=-1;
  WiFi.setAutoReconnect(false);
  if(!WiFi.STA.end()){setupState="start_failed";return;}
  savedName=book.entries[0].name;
  stationReason.store(0);
  if(WiFi.STA.begin()&&WiFi.scanNetworks(true,true,false,180)==WIFI_SCAN_RUNNING){
   setupState="searching";scanning=joinWindow=true;joinAt=millis();
  }else startStation(book.entries[0].name,book.entries[0].pass);
 }
 uint32_t setupAttempt=0;
 std::atomic<uint8_t> stationReason{0};
 const char* setupState="unconfigured";
 void startStation(const String& ssid,const String& password){
  savedName=ssid;joinWindow=false;stationReason.store(0);
  if(!WiFi.STA.begin()){setupState="start_failed";return;}
  stationMac=WiFi.macAddress();WiFi.setSleep(false);
  WiFi.setHostname(("open-rig-"+id).c_str());
  WiFi.setAutoReconnect(true);
  if(ssid.length())setupState=WiFi.STA.connect(ssid.c_str(),password.c_str())?"joining":"start_failed";
  joinWindow=ssid.length()&&!strcmp(setupState,"joining");joinAt=millis();
 }
 void begin(){
  char name[13];snprintf(name,sizeof(name),"%012llx",ESP.getEfuseMac());id=name;
  prefs.begin("open-rig",false);if(prefs.getBytesLength("networks1")==sizeof(book))
   prefs.getBytes("networks1",&book,sizeof(book));
  if(!book.valid()){
   book={};
   book.add(prefs.getString("ssid","").c_str(),prefs.getString("password","").c_str(),prefs.getString("key","").c_str());
  }
  key=book.key;prepareSigning();
  WiFi.onEvent([this](arduino_event_id_t,arduino_event_info_t info){
   auto reason=info.wifi_sta_disconnected.reason;
   if(reason!=36||!stationReason.load())stationReason.store(reason);
  },ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
  startStation(book.entries[0].name,book.entries[0].pass);
 }
 bool connected(){return WiFi.status()==WL_CONNECTED;}
 bool owned(){return authenticated&&peer.connected();}
 bool takeLost(){bool result=lost;lost=false;return result;}
 const char* address(){static char value[16];value[0]=0;if(connected()){auto ip=WiFi.localIP();snprintf(value,sizeof(value),"%u.%u.%u.%u",ip[0],ip[1],ip[2],ip[3]);}return value;}
 void addFromSite(const String& fields,bool busy){
  String siteKey=key;
  if(!hex(siteKey,64)){char fresh[65];for(int i=0;i<8;i++)snprintf(fresh+8*i,9,"%08lx",(unsigned long)esp_random());siteKey=fresh;}
  // No pairing secret travels back to the site. Accept exactly two hex fields.
  if(fields.indexOf(' ')!=fields.lastIndexOf(' ')){++setupAttempt;setupState="invalid";return;}
  provision("WIFI "+fields+" "+siteKey,busy);
 }
 void provision(const String& text,bool busy){
  ++setupAttempt;
  if(busy){setupState="busy";return;}
  setupState="invalid";
  int a=text.indexOf(' ',5),b=text.indexOf(' ',a+1);
  if(a<0||b<0)return;
  String sh=text.substring(5,a),ph=text.substring(a+1,b),k=text.substring(b+1);
  if(sh.length()<2||sh.length()>64||sh.length()%2||ph.length()<16||ph.length()>126||
     ph.length()%2||!hex(sh,sh.length())||!hex(ph,ph.length())||!hex(k,64))return;
  String ssid,password;
  for(size_t i=0;i<sh.length();i+=2)ssid+=(char)strtoul(sh.substring(i,i+2).c_str(),nullptr,16);
  for(size_t i=0;i<ph.length();i+=2)password+=(char)strtoul(ph.substring(i,i+2).c_str(),nullptr,16);
  StationBook next=book;
  if(strlen(ssid.c_str())!=sh.length()/2||strlen(password.c_str())!=ph.length()/2||
     !next.add(ssid.c_str(),password.c_str(),k.c_str())||!store(next))return;
  key=k;
  if(!prepareSigning()){setupState="start_failed";return;}
  restart();
 }
 LatestLocalStatus latest;
 bool valuesMode=false,layoutKnown=false;uint64_t layoutId=0;uint32_t lastStatus=0;
 void report(const char *json){
  if(!owned()||handshake.pending())return;
  uint32_t now=millis();
  // Authenticate first, so a fragmented cloud TLS heap cannot preclude the
  // handshake that yields it. A lost/malicious pre-auth peer cannot pause TLS.
  if(!outgoing){
   if(uint32_t(now-admittedAt)>2200){drop("Local status memory unavailable after authentication");return;}
   if(allocationAttempt&&uint32_t(now-allocationAttempt)<100)return;
   allocationAttempt=now;outgoing.reset(new(std::nothrow) LocalFrame(2500));
   if(!outgoing)return;
  }
  latest.send(json,now,[&](const char* body,size_t n,char* digest){
   const char* parts[]={"u|",cn.c_str(),"|",sn.c_str(),"|",body};size_t sizes[]={2,cn.length(),1,sn.length(),1,n};return signParts(parts,sizes,6,digest);
  });
  if(outgoing->pending())return;
  if(lastStatus&&uint32_t(now-lastStatus)<latest.schedule.tcpInterval(now,valuesMode))return;
  char* data=outgoing->data;size_t capacity=sizeof(outgoing->data);
  int len=snprintf(data,capacity,"%lu|",(unsigned long)(tx+1));
  uint64_t layout;bool packed=false;
  if(valuesMode&&localValues(json,data+len,capacity-len,layout)){
   packed=layoutKnown&&layout==layoutId;layoutKnown=true;layoutId=layout;
  }else layoutKnown=false;
  if(!packed)len+=snprintf(data+len,capacity-len,"%s",json);
  else len+=strlen(data+len);
  size_t n=finishSignedReport(data,capacity,len,[&](const char* body,size_t length,char* digest){
   const char* parts[]={"s|",cn.c_str(),"|",sn.c_str(),"|",body};size_t sizes[]={2,cn.length(),1,sn.length(),1,length};return signParts(parts,sizes,6,digest);
  });
  if(!n){drop("Status frame allocation or signing failed");return;}
  lastStatus=now;tx++;outgoing->size=n;outgoing->offset=0;outgoing->started=millis();outgoing->lastError=0;flush();
 }
 // Caller retains the independent heartbeat/joystick watchdogs. Read budget is bounded.
 String poll(bool usbBusy){
  pollScan();
  if(peer.connected())flush();
  if(connected()&&!advertised){String host="open-rig-"+id;if(MDNS.begin(host.c_str())){MDNS.addService("open-rig","tcp",9050);MDNS.addServiceTxt("open-rig","tcp","rig_id",id);MDNS.addServiceTxt("open-rig","tcp","protocol","1");server.begin();advertised=true;}}
  if(!connected()&&advertised){MDNS.end();server.end();advertised=false;drop("Wi-Fi link lost");}
  if(authenticated&&!peer.connected())drop();
  if(!peer.connected()){WiFiClient next=server.accept();if(next){handshake.clear();outgoing.reset();peer=next;peer.setNoDelay(true);peer.setTimeout(10);opened=millis();authenticated=false;cn="";sn="";input="";rx=tx=0;lastStatus=0;valuesMode=layoutKnown=false;}}
  if(peer.connected()&&!authenticated&&millis()-opened>3000)drop("Authentication timed out");
  for(unsigned budget=0;budget<256&&peer.available();budget++){
   char c=peer.read();if(c!='\n'){if(input.length()>=768){drop("Incoming frame too long");break;}input+=c;continue;}
   String line=input;input="";
   if(!authenticated){
    if(line.startsWith("HELLO ")&&hex(line.substring(6),32)&&key.length()==64&&signingReady&&!usbBusy){cn=line.substring(6);char nonce[33];for(int i=0;i<4;i++)sprintf(nonce+i*8,"%08lx",(unsigned long)esp_random());sn=nonce;send("CHALLENGE "+sn+" "+id+" "+sign("hello|"+session()+id)+"\n");}
    else if(cn.length()&&line.startsWith("AUTH ")&&equal(line.substring(5),sign("auth|"+session()+id))&&!usbBusy){admittedAt=millis();allocationAttempt=0;authenticated=true;send("OK "+sign("ok|"+session()+id)+"\n");}
    else drop();
    continue;
   }
   int first=line.indexOf('|'),last=line.lastIndexOf('|');if(first<=0||last<=first){drop("Malformed command frame");break;}String count=line.substring(0,first);bool numeric=true;for(char n:count)if(n<'0'||n>'9')numeric=false;uint32_t sequence=strtoul(count.c_str(),nullptr,10);
   if(!numeric||count.length()>10||sequence!=rx+1||!equal(line.substring(last+1),sign("c|"+session()+line.substring(0,last)))){drop("Invalid command sequence or signature");break;}rx=sequence;String command=line.substring(first+1,last);
   if(command=="LAN_VALUES 1"){valuesMode=true;layoutKnown=false;continue;}
   if(command=="LAN_UDP_ACK"){latest.ack(millis());continue;}
   if(command.startsWith("LAN_UDP ")){
    String digits=command.substring(8);long port=digits.toInt();
    if(valuesMode&&port>=1024&&port<=65535&&String(port)==digits)latest.open(uint32_t(peer.remoteIP()),uint16_t(port));
    continue;
   }
   return command;
  }
  return "";
 }
};
