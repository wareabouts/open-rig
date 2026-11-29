#pragma once
#include <WiFi.h>
#include <ESPmDNS.h>
#include <Preferences.h>
#include <mbedtls/md.h>
#include <esp_system.h>
#include <lwip/sockets.h>
#include "PendingNetworkWrite.h"
// Version 1 wire contract is documented in docs/NETWORK.md.
class RigNetwork {
 WiFiServer server{9050};WiFiClient peer;Preferences prefs;
 PendingNetworkWrite outgoing;String key,cn,sn,input;uint32_t rx=0,tx=0,opened=0;bool authenticated=false,advertised=false,lost=false;
 String sign(const String &text){uint8_t bytes[32],out[32];for(int i=0;i<32;i++)bytes[i]=strtoul(key.substring(i*2,i*2+2).c_str(),nullptr,16);mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256),bytes,32,(const uint8_t*)text.c_str(),text.length(),out);char hex[65];for(int i=0;i<32;i++)sprintf(hex+i*2,"%02x",out[i]);return String(hex);}
 bool equal(const String &a,const String &b){if(a.length()!=b.length())return false;uint8_t difference=0;for(size_t i=0;i<a.length();i++)difference|=a[i]^b[i];return difference==0;}
 String session(){return cn+"|"+sn+"|";}
 bool hex(const String &s,size_t count){if(s.length()!=count)return false;for(char c:s)if(!isxdigit(c))return false;return true;}
 void flush(){if(!outgoing.flush([&](const char* p,size_t n){return ::send(peer.fd(),p,n,MSG_DONTWAIT);},millis()))drop((String("Send errno ")+outgoing.lastError+" age "+(millis()-outgoing.started)+" bytes "+(outgoing.size-outgoing.offset)).c_str());}
 void send(const String &s){if(!outgoing.queue(s.c_str(),s.length(),millis())){drop("Outgoing frame overflow");return;}flush();}
 void drop(const char* reason="Peer disconnected"){lastDrop=reason;dropCount++;outgoing.clear();lost=lost||authenticated;authenticated=false;peer.stop();input="";}
 public:
 String id,lastDrop="none";uint32_t dropCount=0;
 void begin(){char name[13];snprintf(name,sizeof(name),"%012llx",ESP.getEfuseMac());id=name;prefs.begin("open-rig",false);key=prefs.getString("key","");String ssid=prefs.getString("ssid","");WiFi.mode(WIFI_STA);WiFi.setSleep(false);WiFi.setHostname(("open-rig-"+id).c_str());WiFi.setAutoReconnect(true);if(ssid.length())WiFi.begin(ssid.c_str(),prefs.getString("password","").c_str());}
 bool connected(){return WiFi.status()==WL_CONNECTED;}
 bool owned(){return authenticated&&peer.connected();}
 bool takeLost(){bool result=lost;lost=false;return result;}
 String address(){return connected()?WiFi.localIP().toString():"";}
 bool provision(const char *line){String text(line);int a=text.indexOf(' ',5),b=text.indexOf(' ',a+1);if(a<0||b<0)return false;String sh=text.substring(5,a),ph=text.substring(a+1,b),k=text.substring(b+1);if(sh.length()<2||sh.length()>64||sh.length()%2||ph.length()<16||ph.length()>126||ph.length()%2||!hex(sh,sh.length())||!hex(ph,ph.length())||!hex(k,64))return false;String ssid,password;for(size_t i=0;i<sh.length();i+=2)ssid+=(char)strtoul(sh.substring(i,i+2).c_str(),nullptr,16);for(size_t i=0;i<ph.length();i+=2)password+=(char)strtoul(ph.substring(i,i+2).c_str(),nullptr,16);drop();key=k;prefs.putString("ssid",ssid);prefs.putString("password",password);prefs.putString("key",key);WiFi.begin(ssid.c_str(),password.c_str());return true;}
 void report(const char *json){if(!owned()||outgoing.pending())return;String body=String(++tx)+"|"+json;send(body+"|"+sign("s|"+session()+body)+"\n");}
 // Caller retains the independent heartbeat/joystick watchdogs. Read budget is bounded.
 String poll(bool usbBusy){
  if(peer.connected())flush();
  if(connected()&&!advertised){String host="open-rig-"+id;if(MDNS.begin(host.c_str())){MDNS.addService("open-rig","tcp",9050);MDNS.addServiceTxt("open-rig","tcp","rig_id",id);MDNS.addServiceTxt("open-rig","tcp","protocol","1");server.begin();advertised=true;}}
  if(!connected()&&advertised){MDNS.end();server.end();advertised=false;drop("Wi-Fi link lost");}
  if(authenticated&&!peer.connected())drop();
  if(!peer.connected()){WiFiClient next=server.accept();if(next){peer=next;peer.setNoDelay(true);peer.setTimeout(10);opened=millis();authenticated=false;cn="";sn="";input="";rx=tx=0;}}
  if(peer.connected()&&!authenticated&&millis()-opened>3000)drop("Authentication timed out");
  for(unsigned budget=0;budget<256&&peer.available();budget++){
   char c=peer.read();if(c!='\n'){if(input.length()>=768){drop("Incoming frame too long");break;}input+=c;continue;}
   String line=input;input="";
   if(!authenticated){
    if(line.startsWith("HELLO ")&&hex(line.substring(6),32)&&key.length()==64&&!usbBusy){cn=line.substring(6);char nonce[33];for(int i=0;i<4;i++)sprintf(nonce+i*8,"%08lx",(unsigned long)esp_random());sn=nonce;send("CHALLENGE "+sn+" "+id+" "+sign("hello|"+session()+id)+"\n");}
    else if(cn.length()&&line.startsWith("AUTH ")&&equal(line.substring(5),sign("auth|"+session()+id))&&!usbBusy){authenticated=true;send("OK "+sign("ok|"+session()+id)+"\n");}
    else drop();
    continue;
   }
   int first=line.indexOf('|'),last=line.lastIndexOf('|');if(first<=0||last<=first){drop("Malformed command frame");break;}String count=line.substring(0,first);bool numeric=true;for(char n:count)if(n<'0'||n>'9')numeric=false;uint32_t sequence=strtoul(count.c_str(),nullptr,10);
   if(!numeric||count.length()>10||sequence!=rx+1||!equal(line.substring(last+1),sign("c|"+session()+line.substring(0,last)))){drop("Invalid command sequence or signature");break;}rx=sequence;return line.substring(first+1,last);
  }
  return "";
 }
};
