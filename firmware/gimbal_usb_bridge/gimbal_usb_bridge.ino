#include <Arduino.h>
#include <BLEDevice.h>
#include <esp_gattc_api.h>
#include <atomic>
#include "VelocityRamp.h"
#include "RigNetwork.h"
#include "Measurements.h"
static RigMeasurements measurements;
static uint32_t lastAngleQuery=0;
static uint8_t angleQuery[]={0xaa,0x55,6,0,0,0x84,0x8a,0xff};
static RigNetwork network;
static uint32_t usbHeartbeat=0;

// USB protocol v2: expiring pan/tilt holds plus legacy bounded pan pulses.
enum Phase { IDLE, SCANNING, CONNECTING, READY, ERROR_STATE };
static std::atomic<int> phase(IDLE);
static std::atomic<bool> workerBusy(false), cancelConnect(false);
static std::atomic<uint32_t> lastStatus(0), replies(0);
static std::atomic<unsigned> mode(0);
static std::atomic<const char *> errorText("");
static BLEClient *client;
static BLERemoteCharacteristic *writer = nullptr;
static uint8_t rx[1024];
static size_t used = 0;
static uint8_t query[] = {0xaa,0x55,6,0,0,0x57,0x5d,0xff};
static bool moving = false, disconnectPending = false, releasing = false;
static VelocityRamp ramp;
static constexpr int MAX_JOYSTICK_SPEED = 480;
static int16_t speed = 0, tiltSpeed = 0;
static uint32_t holdId = 0, holdSequence = 0, holdUpdate = 0;
static uint32_t began = 0, lastSend = 0, heartbeat = 0, lastQuery = 0, lastReport = 0;
static unsigned stopsLeft = 0;
static char command[384];
static size_t commandLength = 0;
static bool overflow = false;

static void discard(size_t n) { memmove(rx, rx+n, used-n); used -= n; }
static void notify(BLERemoteCharacteristic *, uint8_t *data, size_t size, bool) {
  for (size_t i=0; i<size; ++i) {
    if (used == sizeof(rx)) discard(1);
    rx[used++] = data[i];
    while (used >= 2) {
      if (rx[0]!=0xaa || rx[1]!=0x55) { discard(1); continue; }
      if (used<4) break;
      size_t n = (size_t(rx[3])<<8) + rx[2] + 2;
      if (n<8 || n>sizeof(rx)) { discard(1); continue; }
      if (used<n) break;
      uint8_t sum=0;
      for(size_t j=2;j<n-2;++j) sum+=rx[j];
      if(rx[n-1]!=0xff || rx[n-2]!=sum) { discard(1); continue; }
      if(n==24 && rx[4]==0 && rx[5]==0x57) {
        mode.store(rx[20]); lastStatus.store(millis()); replies.fetch_add(1);
      }
      if(n>=20 && rx[4]==0 && rx[5]==0x84)measurements.gimbal(rx+6);
      discard(n);
    }
  }
}

static bool submit(uint8_t *data, size_t n) {
  if (!writer || !client->isConnected()) return false;
  return esp_ble_gattc_write_char(client->getGattcIf(), client->getConnId(),
    writer->getHandle(), n, data, ESP_GATT_WRITE_TYPE_NO_RSP, ESP_GATT_AUTH_REQ_NONE)==ESP_OK;
}
static bool pan(int16_t value, int16_t tilt = 0) {
  uint16_t bits=static_cast<uint16_t>(value), tiltBits=static_cast<uint16_t>(tilt);
  uint8_t packet[]={0xaa,0x55,12,0,0,0x67,uint8_t(bits>>8),uint8_t(bits),uint8_t(tiltBits>>8),uint8_t(tiltBits),0,0,0,0xff};
  for(size_t j=2;j<12;++j) packet[12]+=packet[j];
  return submit(packet,sizeof(packet));
}
static void stopMotion() { moving=false; releasing=false; ramp.reset(); speed=0; tiltSpeed=0; holdId=0; stopsLeft=5; lastSend=millis()-60; }
static bool freshStatus() { return lastStatus.load()!=0 && millis()-lastStatus.load()<6000; }

static void report() {
  const char *names[]={"disconnected","scanning","connecting","connected","error"};
  int current=phase.load();
  const char *name=disconnectPending ? "disconnecting" : names[current];
  bool fresh=current==READY && freshStatus();
  char output[768];
  snprintf(output,sizeof(output),"{\"protocol\":3,\"gimbal\":\"%s\",\"moving\":%s,\"stopping\":%s,\"status_fresh\":%s,\"status_age_ms\":%lu,\"status_count\":%lu,\"mode_code\":%u,\"error\":\"%s\",\"uptime_ms\":%lu,\"output_pan\":%d,\"output_tilt\":%d,\"releasing\":%s,\"rig_id\":\"%s\",\"wifi_connected\":%s,\"wifi_ip\":\"%s\"}",
    name,moving?"true":"false",(stopsLeft || releasing)?"true":"false",fresh?"true":"false",
    (unsigned long)(lastStatus.load()?millis()-lastStatus.load():0),
    (unsigned long)replies.load(),mode.load(),errorText.load(),(unsigned long)millis(),int(ramp.pan),int(ramp.tilt),releasing?"true":"false",network.id.c_str(),network.connected()?"true":"false",network.address().c_str());
  Serial.println(output);network.report(output);
}

// Discovery may block in the BLE library. Keep it off the command/motion loop.
static void connectionTask(void *) {
  const char *failure="Gimbal not found. Keep Hohem Joy closed and disconnect it from the Mac, then retry Connect gimbal.";
  BLEScan *scan=BLEDevice::getScan();
  scan->setActiveScan(true);
  BLEScanResults *results=scan->start(10,false);
  bool ok=false;
  if(results && !cancelConnect.load()) for(uint32_t i=0;i<results->getCount();++i) {
    BLEAdvertisedDevice device=results->getDevice(i);
    String address=device.getAddress().toString();
    if(!address.equalsIgnoreCase("e3:25:26:04:4a:0d") && device.getName()!="SX3S-B4R2WR") continue;
    phase.store(CONNECTING);
    failure="Bluetooth connection failed. Power-cycle the gimbal and retry Connect gimbal.";
    if(!client->connect(device.getAddress(),device.getAddressType(),15000)) break;
    if(cancelConnect.load()) break;
    failure="Expected gimbal control service is missing. Disconnect and verify SX3S-B4R2WR is powered on.";
    auto *service=client->getService(BLEUUID(uint16_t(0xffe0)));
    writer=service?service->getCharacteristic(BLEUUID(uint16_t(0xffe1))):nullptr;
    auto *reader=service?service->getCharacteristic(BLEUUID(uint16_t(0xffe2))):nullptr;
    if(!writer || !reader || !writer->canWrite() || !writer->canWriteNoResponse() || !reader->canNotify()) break;
    if(cancelConnect.load()) break;
    used=0;
    reader->registerForNotify(notify);
    delay(200);
    uint32_t before=replies.load();
    failure="No valid status reply. Disconnect, power-cycle the gimbal and retry Connect gimbal.";
    if(!writer->writeValue(query,sizeof(query),true)) break;
    uint32_t started=millis();
    while(replies.load()==before && client->isConnected() && !cancelConnect.load() && millis()-started<8000) delay(20);
    ok=replies.load()!=before && client->isConnected() && !cancelConnect.load();
    break;
  }
  scan->clearResults();
  if(ok) { errorText.store(""); phase.store(READY); }
  else {
    if(client->isConnected()) client->disconnect();
    writer=nullptr;
    errorText.store(cancelConnect.load()?"":failure);
    phase.store(cancelConnect.load()?IDLE:ERROR_STATE);
  }
  workerBusy.store(false);
  vTaskDelete(nullptr);
}

static void handle(const char *text, bool wireless=false) {
  if(!wireless && !strncmp(text,"WIFI ",5)){if(moving||holdId)errorText.store("Stop motion before provisioning Wi-Fi.");else if(!network.provision(text))errorText.store("Invalid Wi-Fi settings. Retry provisioning from Settings.");report();return;}
  if(wireless && !strncmp(text,"WIFI",4))return;
  if(!wireless && network.owned() && strcmp(text,"STOP") && strcmp(text,"HELLO") && strcmp(text,"STATUS"))return;
  if(!wireless && !strcmp(text,"HEARTBEAT"))usbHeartbeat=millis();
  if(!strcmp(text,"HEARTBEAT")) { heartbeat=millis(); return; }
  if(!strcmp(text,"STOP")) { if(phase.load()==READY && !workerBusy.load()) stopMotion(); report(); return; }
  if(!strcmp(text,"HELLO") || !strcmp(text,"STATUS")) { report(); return; }
  if(!strcmp(text,"DISCONNECT")) {
    cancelConnect.store(true); disconnectPending=true;
    if(phase.load()==READY && !workerBusy.load()) stopMotion();
    report(); return;
  }
  if(!strcmp(text,"CONNECT")) {
    if(workerBusy.load() || phase.load()==READY || disconnectPending) return;
    cancelConnect.store(false); errorText.store(""); lastStatus.store(0);
    phase.store(SCANNING); workerBusy.store(true);
    if(xTaskCreate(connectionTask,"gimbal-connect",8192,nullptr,1,nullptr)!=pdPASS) {
      workerBusy.store(false); phase.store(ERROR_STATE); errorText.store("Could not start Bluetooth. Reset the ESP32 and reconnect USB.");
    }
    report(); return;
  }
  unsigned long captureEvent=0;char result[12],tail;
  if(sscanf(text,"TEACH_RESULT %lu %11s %c",&captureEvent,result,&tail)==2){if(!strcmp(result,"SAVED")||!strcmp(result,"REJECTED"))measurements.acknowledge(captureEvent,!strcmp(result,"SAVED"));return;}
  unsigned long id=0, sequence=0;
  int panValue=0, tiltValue=0, accelMs=0, decelMs=0, maxSpeed=0;
  char extra;
  if(sscanf(text,"JSTART %lu %d %d %d %c", &id, &accelMs, &decelMs, &maxSpeed, &extra)==4) {
    if(id && accelMs>=0 && accelMs<=3000 && decelMs>=0 && decelMs<=3000 && maxSpeed>=1 && maxSpeed<=MAX_JOYSTICK_SPEED && phase.load()==READY && !workerBusy.load() && !disconnectPending && freshStatus() && heartbeat && millis()-heartbeat<800 && !moving && !stopsLeft && !holdId) {
      ramp.reset(); ramp.accelerationMs=accelMs; ramp.decelerationMs=decelMs; ramp.limit=maxSpeed; releasing=false;
      holdId=id; holdSequence=0; holdUpdate=millis(); tiltSpeed=0; speed=0;
      errorText.store("");
    } else errorText.store("Joystick blocked. Release, wait for fresh status, and try again.");
    report(); return;
  }
  if(sscanf(text,"JEND %lu %c", &id, &extra)==1) {
    if(holdId && id==holdId) {
      holdId=0; speed=tiltSpeed=0;
      if(ramp.stopped() || !ramp.decelerationMs) stopMotion();
      else { releasing=true; moving=true; }
    }
    report(); return;
  }
  if(sscanf(text,"J %lu %lu %d %d %c", &id, &sequence, &panValue, &tiltValue, &extra)==4) {
    if(!holdId || id!=holdId || sequence<=holdSequence) return;
    if(millis()-holdUpdate>400 || !freshStatus() || disconnectPending || panValue < -MAX_JOYSTICK_SPEED || panValue > MAX_JOYSTICK_SPEED || tiltValue < -MAX_JOYSTICK_SPEED || tiltValue > MAX_JOYSTICK_SPEED || panValue*panValue+tiltValue*tiltValue>ramp.limit*ramp.limit) {
      stopMotion(); errorText.store("Joystick updates expired or were invalid. Release and press again."); return;
    }
    holdSequence=sequence; holdUpdate=millis(); speed=panValue; tiltSpeed=tiltValue;
    moving=true; return;
  }
  if(!strcmp(text,"PAN_LEFT") || !strcmp(text,"PAN_RIGHT")) {
    if(phase.load()!=READY || workerBusy.load() || disconnectPending || !freshStatus() || !heartbeat || millis()-heartbeat>800 || moving || stopsLeft || holdId) {
      errorText.store("Move blocked. Wait for fresh gimbal status and an idle connection, then press a pan button again.");
    } else if(!pan(0)) {
      errorText.store("Initial stop could not be sent. Reconnect the gimbal before retrying.");
    } else {
      speed=!strcmp(text,"PAN_LEFT")?-20:20;
      errorText.store(""); moving=true; began=millis(); lastSend=millis();
    }
    report(); return;
  }
  errorText.store("Unknown USB command. Reload the control page."); report();
}

void setup() {
  for(uint8_t pin:{27,23}) { digitalWrite(pin,HIGH); pinMode(pin,OUTPUT); digitalWrite(pin,HIGH); }
  pinMode(25,OUTPUT); digitalWrite(25,LOW); pinMode(0,INPUT_PULLUP);
  Serial.begin(115200);
  network.begin();measurements.begin();
  BLEDevice::init("Open Gimbal USB bridge");
  client=BLEDevice::createClient();
  report();
}
void loop() {
  // Serial has a bounded per-iteration budget so floods cannot delay a stop.
  for(unsigned budget=0; budget<128 && Serial.available(); ++budget) {
    char c=Serial.read();
    if(c=='\n' || c=='\r') {
      if(!overflow && commandLength) { command[commandLength]=0; handle(command); }
      commandLength=0; overflow=false;
    } else if(commandLength<sizeof(command)-1) command[commandLength++]=c;
    else overflow=true;
  }
  String netCommand=network.poll(moving||holdId||(usbHeartbeat&&millis()-usbHeartbeat<1200));
  if(network.takeLost()){stopMotion();heartbeat=0;}
  if(netCommand.length())handle(netCommand.c_str(),true);
  uint32_t now=millis();
  if(!workerBusy.load()) {
    if(phase.load()==READY && !client->isConnected()) {
      moving=false; releasing=false; ramp.reset(); holdId=0; stopsLeft=0; phase.store(ERROR_STATE); lastStatus.store(0);
      errorText.store("Bluetooth disconnected. If motion persists, power off the gimbal. Retry Connect gimbal when ready.");
    }
    if((moving || holdId) && ((!holdId && !releasing && now-began>=500) || (holdId && now-holdUpdate>400) || now-heartbeat>800 || !freshStatus() || digitalRead(0)==LOW)) stopMotion();
    if(phase.load()==READY && now-lastSend>=60) {
      if(stopsLeft) {
        if(!pan(0)) errorText.store("Stop delivery failed. Power off the gimbal if it is still moving, then reconnect.");
        --stopsLeft; lastSend=now;
      } else if(moving) {
        if(holdId || releasing) ramp.step(speed,tiltSpeed, min(uint32_t(60),now-lastSend));
        else { ramp.pan=speed; ramp.tilt=tiltSpeed; }
        if(!pan(int16_t(ramp.pan),int16_t(ramp.tilt))) { errorText.store("Motion write failed. Stop requested; reconnect before retrying."); stopMotion(); }
        else { lastSend=now; if(releasing && ramp.stopped()) stopMotion(); }
      }
    }
    if(disconnectPending && !stopsLeft) {
      if(client->isConnected()) client->disconnect();
      writer=nullptr; phase.store(IDLE); lastStatus.store(0); disconnectPending=false; errorText.store("");
    }
    if(phase.load()==READY && !stopsLeft && now-lastQuery>=2000) {
      submit(query,sizeof(query)); lastQuery=now;
    }
  }
  if(!workerBusy.load() && phase.load()==READY && !stopsLeft && now-lastAngleQuery>=150){submit(angleQuery,sizeof(angleQuery));lastAngleQuery=now;}
  if(measurements.poll()){String frame=measurements.frame(network.id,phase.load()==READY);Serial.println(frame);network.report(frame.c_str());}
  if(now-lastReport>=250) { report(); lastReport=now; }
  delay(2);
}
