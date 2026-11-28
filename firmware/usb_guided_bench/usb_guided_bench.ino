#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <esp_system.h>
// November 28 harness ONLY. USB powered, battery and buck OUT+ disconnected.
// No motion commands, sensor configuration writes, or OLED button LED drive.
TwoWire leftBus(0), rightBus(1);
Adafruit_SSD1306 oled(128,64,&leftBus,-1,50000,50000);
const char* names[]={"oled_visual","button_three_presses","left_forward","left_backward","right_forward","right_backward","stationary","left_cable","right_cable","complete"};
const char* lines[][3]={
 {"Check text + border","All areas visible?","Press = looks OK"},
 {"Press + release","button THREE times","Each press is logged"},
 {"LEFT wheel/shaft","Turn forward slowly","Then press button"},
 {"LEFT wheel/shaft","Turn backward slowly","Then press button"},
 {"RIGHT wheel/shaft","Turn forward slowly","Then press button"},
 {"RIGHT wheel/shaft","Turn backward slowly","Then press button"},
 {"Leave both STILL","Wait 10 seconds","Then press button"},
 {"Gently flex LEFT","coiled cable, 10 sec","Hold shaft still"},
 {"Gently flex RIGHT","coiled cable, 10 sec","Hold shaft still"},
 {"USB tests recorded","Keep battery OFF","Review laptop report"}};
bool displayReady=false, busOK[2]={false,false}, running=false,displayDirty=true,buttonOnly=false;
uint8_t oledAddress=0, stage=0, presses=0;
uint32_t bootId,seq=0,lastSample=0,lastDisplay=0,stageAt=0,heartbeatAt=0;
uint32_t oledErrors=0;
bool rawButton=true,stableButton=true,buttonArmed=false;
uint32_t changedAt=0,pressedAt=0;
struct Reading{bool ok=false,field=false;int raw=-1,status=-1,agc=-1,magnitude=-1;uint32_t us=0;};
Reading readings[2];
void pollButton();
void event(const char* kind,const char* detail){Serial.printf("{\"type\":\"%s\",\"ms\":%lu,\"boot\":%lu,\"stage\":\"%s\",\"detail\":\"%s\"}\n",kind,(unsigned long)millis(),(unsigned long)bootId,names[stage],detail);}
bool registers(TwoWire &b,uint8_t reg,uint8_t* p,size_t n){
 b.beginTransmission(0x36);b.write(reg);if(b.endTransmission(false))return false;
 if(b.requestFrom(uint8_t(0x36),n,true)!=n){while(b.available())b.read();return false;}
 for(size_t i=0;i<n;i++)p[i]=b.read();return true;
}
Reading readEncoder(int side){Reading r;uint32_t start=micros();uint8_t a[3],b[3];TwoWire &bus=side?rightBus:leftBus;
 if(busOK[side] && registers(bus,0x0b,a,3) && registers(bus,0x1a,b,3)){
  r.ok=true;r.status=a[0];r.raw=((a[1]<<8)|a[2])&4095;r.agc=b[0];r.magnitude=((b[1]<<8)|b[2])&4095;r.field=(r.status&0x38)==0x20;
 }r.us=micros()-start;return r;
}
// Bounded writes with ACK checking; library display() does not expose write errors.
bool showBuffer(){
 static uint8_t sent[1024];static bool valid=false;
 for(int offset=0;offset<1024;offset+=16){
  pollButton();
  if(valid&&!memcmp(sent+offset,oled.getBuffer()+offset,16))continue;
  uint8_t page=offset/128,col=offset%128;
  uint8_t commands[]={0x21,col,uint8_t(col+15),0x22,page,page};
  leftBus.beginTransmission(oledAddress);leftBus.write(0);leftBus.write(commands,sizeof(commands));
  if(leftBus.endTransmission()){valid=false;return false;}
  pollButton();leftBus.beginTransmission(oledAddress);leftBus.write(0x40);leftBus.write(oled.getBuffer()+offset,16);
  if(leftBus.endTransmission()){valid=false;return false;}
  memcpy(sent+offset,oled.getBuffer()+offset,16);
 }valid=true;return true;
}
void screen(){if(!displayReady)return;oled.clearDisplay();oled.setTextColor(SSD1306_WHITE);oled.setTextSize(1);oled.setCursor(2,2);
 if(!running){oled.println("USB DIAGNOSTIC");oled.println("Waiting for laptop");oled.println("logger. Battery OFF");}
 else{if(stage==9)oled.println("USB TESTS FINISHED");else oled.printf("TEST %u/9  USB ONLY\n",unsigned(stage+1));for(int i=0;i<3;i++)oled.println(lines[stage][i]);
 oled.printf("L:%s R:%s\n",readings[0].ok?(readings[0].field?"OK":"FIELD"):"NO",readings[1].ok?(readings[1].field?"OK":"FIELD"):"NO");
 if(stage==1)oled.printf("Presses: %u/3",presses);else if(stage>=6&&stage<=8)oled.printf("%lus  press=next",(unsigned long)((millis()-stageAt)/1000));else if(stage<9&&stage!=0)oled.print("Hold 2s = SKIP");
 }
 oled.drawRect(0,0,128,64,SSD1306_WHITE);oled.drawPixel(124,2+(millis()/500)%5,SSD1306_WHITE);
 if(!showBuffer()){oledErrors++;event("oled_error","Display write failed; check SDA15/SCL4 and power with USB off");}
}
void enterStage(){stageAt=millis();presses=0;displayDirty=true;event("stage_start",names[stage]);lastDisplay=0;}
void advance(bool skip){if(!running||stage>=9)return;
 if(!skip && stage>=6 && millis()-stageAt<10000){event("advance_rejected","Hold still or flex the cable for at least 10 seconds");return;}
 if(!skip&&stage==1&&++presses<3){event("button_progress","Press and release again");return;}
 event("stage_end",skip?"operator_skipped":"operator_completed");stage++;if(buttonOnly&&stage==2)stage=9;enterStage();if(stage==9)event("complete","USB checks finished; no motor or power-load validation");
}
void pollButton(){
 bool current=digitalRead(33);if(current!=rawButton){rawButton=current;changedAt=millis();}
 if(millis()-changedAt>=15){if(rawButton&&stableButton)buttonArmed=true;if(stableButton!=rawButton){stableButton=rawButton;displayDirty=true;
 if(!stableButton){pressedAt=millis();event("button_down","contact closed");}else{event("button_up","contact released");if(buttonArmed){buttonArmed=false;advance(millis()-pressedAt>=2000);}}}}
}
void setup(){
 // Active-low enables HIGH; STEP LOW. GPIO25 LED lead remains disconnected/input.
 for(int pin:{17,26}){digitalWrite(pin,HIGH);pinMode(pin,OUTPUT);digitalWrite(pin,HIGH);}
 for(int pin:{16,27,2,12}){digitalWrite(pin,LOW);pinMode(pin,OUTPUT);}
 pinMode(25,INPUT);digitalWrite(32,LOW);pinMode(32,OUTPUT);pinMode(33,INPUT_PULLUP);
 Serial.begin(115200);bootId=esp_random();
 busOK[0]=leftBus.begin(15,4,50000);busOK[1]=rightBus.begin(13,14,50000);leftBus.setTimeOut(10);rightBus.setTimeOut(10);
 if(busOK[0])for(uint8_t addr:{uint8_t(0x3c),uint8_t(0x3d)}){leftBus.beginTransmission(addr);if(!leftBus.endTransmission()){oledAddress=addr;break;}}
 if(oledAddress)displayReady=oled.begin(SSD1306_SWITCHCAPVCC,oledAddress,false,false);
 oled.setRotation(2);
 rawButton=stableButton=digitalRead(33);changedAt=millis();
 Serial.printf("{\"type\":\"boot\",\"ms\":%lu,\"boot\":%lu,\"reset_reason\":%d,\"firmware\":\"usb-guided-v2\",\"oled_address\":%u,\"oled_ready\":%s,\"bus_left\":%s,\"bus_right\":%s,\"motors_disabled\":true}\n",(unsigned long)millis(),(unsigned long)bootId,int(esp_reset_reason()),oledAddress,displayReady?"true":"false",busOK[0]?"true":"false",busOK[1]?"true":"false");
 screen();
}
void loop(){
 while(Serial.available()){char c=Serial.read();if(c=='H')heartbeatAt=millis();if((c=='G'||c=='B')&&!running){buttonOnly=c=='B';running=true;heartbeatAt=millis();stage=0;enterStage();}if(c=='S')advance(true);if(c=='R'){running=true;heartbeatAt=millis();stage=0;enterStage();}}
 if(running&&stage<9&&millis()-heartbeatAt>4000){event("logger_lost","Reconnect logger; current stage must be repeated");running=false;}
 pollButton();
 if(millis()-lastSample>=100){lastSample=millis();seq++;for(int i=0;i<2;i++){
 readings[i]=readEncoder(i);Reading &r=readings[i];Serial.printf("{\"type\":\"sample\",\"ms\":%lu,\"boot\":%lu,\"seq\":%lu,\"stage\":\"%s\",\"side\":\"%s\",\"ok\":%s,\"field_ok\":%s,\"raw\":%d,\"status\":%d,\"agc\":%d,\"magnitude\":%d,\"read_us\":%lu,\"button\":%s,\"oled_errors\":%lu}\n",(unsigned long)millis(),(unsigned long)bootId,(unsigned long)seq,names[stage],i?"right":"left",r.ok?"true":"false",r.field?"true":"false",r.raw,r.status,r.agc,r.magnitude,(unsigned long)r.us,stableButton?"false":"true",(unsigned long)oledErrors);
 }}
 if(displayDirty||millis()-lastDisplay>=500){displayDirty=false;lastDisplay=millis();screen();}delay(1);
}
