#include <Arduino.h>
#include <Wire.h>

// USB-only, stationary magnet-placement test. Never enables either motor.
// Left: STEP 25, DIR 26, EN 27, SDA 21, SCL 22.
// Right: STEP 18, DIR 19, EN 23, SDA 32, SCL 33.
constexpr uint8_t SENSOR_ADDRESS = 0x36;
TwoWire leftBus(0);
TwoWire rightBus(1);
bool leftReady = false;
bool rightReady = false;
char selection = 'l'; // Only report the first sensor until requested.
uint32_t lastSample = 0;

bool readRegisters(TwoWire &bus, uint8_t reg, uint8_t *data, size_t count) {
  bus.beginTransmission(SENSOR_ADDRESS);
  bus.write(reg); // Select a read address; never writes settings or OTP.
  if (bus.endTransmission(false) != 0) return false;
  if (bus.requestFrom(SENSOR_ADDRESS, count, true) != count) {
    while (bus.available()) bus.read();
    return false;
  }
  for (size_t i = 0; i < count; ++i) data[i] = bus.read();
  return true;
}

void reportSensor(const char *name, TwoWire &bus, bool ready) {
  Serial.print(name);
  if (!ready) {
    Serial.println(": BUS START FAILED. Check pin assignments; reset ESP32 to retry. Motors disabled.");
    return;
  }
  uint8_t status, angle[2], agc, magnitude[2];
  if (!readRegisters(bus, 0x0B, &status, 1) ||
      !readRegisters(bus, 0x0C, angle, 2) ||
      !readRegisters(bus, 0x1A, &agc, 1) ||
      !readRegisters(bus, 0x1B, magnitude, 2)) {
    Serial.println(": READ FAILED; angle unavailable. Check 3.3V/GND, SDA/SCL and pull-ups with power off. Retrying automatically.");
    return;
  }
  const bool detected = status & 0x20;
  const bool weak = status & 0x10;
  const bool strong = status & 0x08;
  const uint16_t raw = ((uint16_t(angle[0]) << 8) | angle[1]) & 0x0FFF;
  const uint16_t field = ((uint16_t(magnitude[0]) << 8) | magnitude[1]) & 0x0FFF;
  Serial.printf(": MD=%u ML=%u MH=%u | AGC=%u/128 | magnitude=%u | ",
                unsigned(detected), unsigned(weak), unsigned(strong), unsigned(agc), unsigned(field));
  const bool fieldOK = detected && !weak && !strong;
  Serial.printf("raw=%u | angle=%.2f deg [%s] | ", unsigned(raw),
                raw * (360.0 / 4096.0), fieldOK ? "field OK" : "UNTRUSTED diagnostic only");
  if (weak && strong) {
    Serial.println("CONFLICTING FLAGS: Hold magnet still and recheck wiring/supply.");
  } else if (strong) {
    Serial.println("TOO STRONG: Increase the magnet-to-chip gap.");
  } else if (!detected) {
    Serial.println("NO MAGNET: Center a diametric magnet above the chip and check its orientation/gap.");
  } else if (weak) {
    Serial.println("TOO WEAK: Move magnet closer and check centering/type.");
  } else {
    Serial.println("FIELD OK: Check a full rotation for smooth angle and stable field.");
  }
}

void setup() {
  // External 10k pull-ups keep the drivers disabled during reset as well.
  for (uint8_t pin : {uint8_t(27), uint8_t(23)}) {
    digitalWrite(pin, HIGH);
    pinMode(pin, OUTPUT);
    digitalWrite(pin, HIGH);
  }
  for (uint8_t pin : {uint8_t(25), uint8_t(26), uint8_t(18), uint8_t(19)}) {
    digitalWrite(pin, LOW);
    pinMode(pin, OUTPUT);
  }
  Serial.begin(115200);
  leftReady = leftBus.begin(21, 22, 50000);
  rightReady = rightBus.begin(32, 33, 50000);
  leftBus.setTimeOut(25);
  rightBus.setTimeOut(25);
  Serial.println("AS5600 BENCH V2: raw angle visible even on field warnings; both motors disabled.");
  Serial.println("USB serial 115200 baud. l=left, r=right, b=both. Starts with LEFT only.");
  Serial.println("FIELD OK is a strength check, not proof of angular accuracy. No permanent settings are written.");
}

void loop() {
  while (Serial.available()) {
    const char c = Serial.read();
    if (c == 'l' || c == 'r' || c == 'b') selection = c;
  }
  if (millis() - lastSample >= 250) {
    lastSample = millis();
    if (selection == 'l' || selection == 'b') reportSensor("LEFT", leftBus, leftReady);
    if (selection == 'r' || selection == 'b') reportSensor("RIGHT", rightBus, rightReady);
  }
  delay(1);
}
