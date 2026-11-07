#include <Arduino.h>
#include <Wire.h>

// Read-only diagnosis. USB power only; SDA=21, SCL=22, OUT=34.
// Does not change sensor configuration or permanent memory.
bool ready;
bool readBytes(uint8_t reg, uint8_t *data, size_t count) {
  Wire.beginTransmission(0x36);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(uint8_t(0x36), count, true) != count) {
    while (Wire.available()) Wire.read();
    return false;
  }
  for (size_t i = 0; i < count; ++i) data[i] = Wire.read();
  return true;
}
uint16_t word(const uint8_t *p) {
  return (uint16_t(p[0]) << 8) | p[1];
}
void setup() {
  for (uint8_t pin : {uint8_t(27), uint8_t(23)}) {
    digitalWrite(pin, HIGH);
    pinMode(pin, OUTPUT);
  }
  for (uint8_t pin : {uint8_t(25), uint8_t(26), uint8_t(18), uint8_t(19)}) {
    digitalWrite(pin, LOW);
    pinMode(pin, OUTPUT);
  }
  Serial.begin(115200);
  pinMode(34, INPUT);
  analogReadResolution(12);
  analogSetPinAttenuation(34, ADC_11db);
  ready = Wire.begin(21, 22, 50000);
  Wire.setTimeOut(25);
  Serial.println("AS5600 SETTINGS: read-only; motors disabled. Use Serial Monitor at 115200.");
}
void loop() {
  uint8_t config[8], readings[5], field[3];
  if (!ready || !readBytes(0x01, config, 8) ||
      !readBytes(0x0B, readings, 5) || !readBytes(0x1A, field, 3)) {
    Serial.println("READ FAILED. Power off USB, check sensor SDA->D21, SCL->D22, VCC->3V3 and GND->GND. Reconnect USB. Retrying.");
    delay(1000);
    return;
  }
  uint16_t conf = word(config + 6);
  uint8_t mode = (conf >> 4) & 3;
  // Output_mode: 0=analog full, 1=analog reduced, 2=PWM, 3=reserved.
  static unsigned long sample = 0;
  auto line = [](const char *label, unsigned long value) {
    Serial.print(label);
    Serial.println(value);
    Serial.flush();
    delay(30);
  };
  line("Sample=", ++sample);
  line("CONF_decimal=", conf);
  line("Output_mode=", mode);
  line("Magnet_detected=", bool(readings[0] & 0x20));
  line("Field_weak=", bool(readings[0] & 0x10));
  line("Field_strong=", bool(readings[0] & 0x08));
  line("Raw_angle=", word(readings + 1) & 4095);
  line("Scaled_angle=", word(readings + 3) & 4095);
  line("AGC=", field[0]);
  line("Magnitude=", word(field + 1) & 4095);
  line("OUT_mV=", analogReadMilliVolts(34));
  line("ZPOS=", word(config) & 4095);
  line("MPOS=", word(config + 2) & 4095);
  line("MANG=", word(config + 4) & 4095);
  delay(1000);
}
