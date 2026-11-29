#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
// Transistor EMITTER and 100k return must use real GND, not GPIO32.
// LED+ uses the 5V supply; GPIO25 -> 1k -> base. No flash writes or motor motion.
TwoWire bus(0);
Adafruit_SSD1306 oled(128,64,&bus,-1,50000,50000);
bool ledOn=false,raw=true,stable=true,armed=false,displayReady=false,dirty=true;
uint32_t changed=0,presses=0,lastStatus=0;uint8_t address=0;
void pollButton(){
 bool value=digitalRead(33);
 if(value!=raw){raw=value;changed=millis();}
 if(millis()-changed<15)return;
 if(raw&&stable)armed=true;
 if(raw==stable)return;
 stable=raw;
 if(!stable&&armed){
  armed=false;ledOn=!ledOn;digitalWrite(25,ledOn?HIGH:LOW);presses++;dirty=true;
  Serial.printf("{\"type\":\"toggle\",\"ms\":%lu,\"presses\":%lu,\"led_command\":%s}\n",(unsigned long)millis(),(unsigned long)presses,ledOn?"true":"false");
 }
}
bool transfer(){
 static uint8_t sent[1024];static bool valid=false;
 for(int offset=0;offset<1024;offset+=16){
  pollButton();if(valid&&!memcmp(sent+offset,oled.getBuffer()+offset,16))continue;
  uint8_t page=offset/128,col=offset%128,cmd[]={0x21,col,uint8_t(col+15),0x22,page,page};
  bus.beginTransmission(address);bus.write(0);bus.write(cmd,sizeof(cmd));if(bus.endTransmission()){valid=false;return false;}
  pollButton();bus.beginTransmission(address);bus.write(0x40);bus.write(oled.getBuffer()+offset,16);if(bus.endTransmission()){valid=false;return false;}
  memcpy(sent+offset,oled.getBuffer()+offset,16);
 }valid=true;return true;
}
void draw(){
 if(!displayReady)return;
 oled.clearDisplay();oled.setTextColor(SSD1306_WHITE);oled.setTextSize(1);oled.setCursor(5,3);oled.print("BUTTON LED TEST");
 oled.setTextSize(3);oled.setCursor(5,18);oled.print(ledOn?"ON":"OFF");
 oled.setTextSize(1);oled.setCursor(5,46);oled.printf("Presses: %lu",(unsigned long)presses);oled.setCursor(5,56);oled.print("Tap button to toggle");
 if(!transfer())Serial.println("{\"type\":\"oled_error\",\"detail\":\"Check SDA15/SCL4 and power\"}");
}
void setup(){
 digitalWrite(25,LOW);pinMode(25,OUTPUT);digitalWrite(25,LOW);
 for(int pin:{17,26}){digitalWrite(pin,HIGH);pinMode(pin,OUTPUT);}
 for(int pin:{16,27,2,12}){digitalWrite(pin,LOW);pinMode(pin,OUTPUT);}
 digitalWrite(32,LOW);pinMode(32,OUTPUT);pinMode(33,INPUT_PULLUP);
 raw=stable=digitalRead(33);changed=millis();Serial.begin(115200);
 if(bus.begin(15,4,50000)){bus.setTimeOut(5);for(uint8_t a:{uint8_t(0x3c),uint8_t(0x3d)}){bus.beginTransmission(a);if(!bus.endTransmission()){address=a;break;}}}
 if(address)displayReady=oled.begin(SSD1306_SWITCHCAPVCC,address,false,false);oled.setRotation(2);
 Serial.printf("{\"type\":\"boot\",\"firmware\":\"button-led-v1\",\"oled_ready\":%s,\"led_command\":false,\"motors_disabled\":true}\n",displayReady?"true":"false");
}
void loop(){
 pollButton();
 if(dirty){dirty=false;draw();}
 if(millis()-lastStatus>2000){lastStatus=millis();Serial.printf("{\"type\":\"status\",\"ms\":%lu,\"presses\":%lu,\"led_command\":%s,\"gpio25\":%d}\n",(unsigned long)millis(),(unsigned long)presses,ledOn?"true":"false",digitalRead(25));}
 delay(1);
}
