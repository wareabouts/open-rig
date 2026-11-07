#include <Arduino.h>

// USB-only test. AS5600 VCC=3.3V, GND=GND, OUT=GPIO34, DIR=GND.
// PGO remains unconnected. No motor movement, sensor configuration, or OTP writes.
// This plots measured voltage, not a calibrated angle. ESP32 ADC clips near
// the ends of the sensor's 0..3.3V output range. A disconnected OUT can float.
constexpr uint8_t ANALOG_PIN = 34;

void setup() {
  for (uint8_t pin : {uint8_t(27), uint8_t(23)}) {
    digitalWrite(pin, HIGH);
    pinMode(pin, OUTPUT);
    digitalWrite(pin, HIGH);
  }
  for (uint8_t pin : {uint8_t(25), uint8_t(26), uint8_t(18), uint8_t(19)}) {
    digitalWrite(pin, LOW);
    pinMode(pin, OUTPUT);
  }
  pinMode(ANALOG_PIN, INPUT);
  analogReadResolution(12);
  analogSetPinAttenuation(ANALOG_PIN, ADC_11db);
  Serial.begin(115200);
}

void loop() {
  // One unsmoothed measurement every 50ms: show noise rather than conceal it.
  const uint32_t millivolts = analogReadMilliVolts(ANALOG_PIN);
  Serial.printf("OUT_mV:%lu\tZero:0\tSupply_reference:3300\n",
                static_cast<unsigned long>(millivolts));
  delay(50);
}
