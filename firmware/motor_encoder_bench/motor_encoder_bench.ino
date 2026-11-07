#include <Arduino.h>
#include <Wire.h>
// Combined bench diagnostic. f/r = 400 pulses; c/C = 6400 pulses forward/reverse; s = stop.
// Sensor is read only. Motor does not start automatically.
bool sensorReady = false;
uint32_t lastReading = 0;
uint32_t sampleNumber = 0;
bool readSensor(uint8_t reg, uint8_t *data, size_t count) {
  Wire.beginTransmission(0x36);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(uint8_t(0x36), count, true) != count) return false;
  for (size_t i = 0; i < count; ++i) data[i] = Wire.read();
  return true;
}


// One unloaded motor only. Retains existing driver current setting.
constexpr uint8_t STEP_PIN = 25;
constexpr uint8_t DIR_PIN = 26;
constexpr uint8_t EN_PIN = 27;
constexpr uint8_t BUTTON_PIN = 0; // On-board BOOT, active low.
constexpr uint16_t MOVE_PULSES = 400;
uint16_t targetPulses = MOVE_PULSES;
uint32_t moveTimeoutMs = 3000;
constexpr uint32_t PULSE_INTERVAL_US = 5000; // 200 pulses/second
bool moving = false;
bool timedPair = false;
bool reversePhase = false;
bool paused = false;
bool buttonArmed = false;
bool buttonRaw = HIGH;
bool buttonStable = HIGH;
uint32_t buttonChanged = 0;
uint16_t pulses = 0;
uint32_t nextPulse = 0;
uint32_t started = 0;
char command[16];
uint8_t commandLength = 0;
bool commandOverflow = false;

void stopMotor(const char *reason) {
  digitalWrite(EN_PIN, HIGH);
  digitalWrite(STEP_PIN, LOW);
  moving = false;
  timedPair = false;
  paused = false;
  Serial.println(reason);
}

void setup() {
  digitalWrite(EN_PIN, HIGH);
  pinMode(EN_PIN, OUTPUT);
  digitalWrite(EN_PIN, HIGH);
  pinMode(STEP_PIN, OUTPUT);
  digitalWrite(STEP_PIN, LOW);
  pinMode(DIR_PIN, OUTPUT);
  digitalWrite(DIR_PIN, LOW);
  pinMode(BUTTON_PIN, INPUT_PULLUP);
  buttonRaw = buttonStable = digitalRead(BUTTON_PIN);
  buttonChanged = millis();
  digitalWrite(23, HIGH);
  pinMode(23, OUTPUT); // Keep unused right driver disabled.
  Serial.begin(115200);
  sensorReady = Wire.begin(21, 22, 50000);
  Wire.setTimeOut(25);
  pinMode(34, INPUT);
  analogReadResolution(12);
  analogSetPinAttenuation(34, ADC_11db);
  Serial.println("READY BUTTON V1: BOOT starts 5s forward / 1s pause / 5s reverse; press again to stop. Motor disabled.");
}

void loop() {
  // Read a whole available batch, never queue motions. Stop wins over move.
  char request = 0;
  bool stopRequested = false;
  const bool raw = digitalRead(BUTTON_PIN);
  if (raw != buttonRaw) {
    buttonRaw = raw;
    buttonChanged = millis();
  }
  if (millis() - buttonChanged >= 40) {
    if (buttonRaw == HIGH) buttonArmed = true;
    if (buttonStable != buttonRaw) {
      buttonStable = buttonRaw;
      if (buttonStable == LOW && buttonArmed) {
        buttonArmed = false;
        if (moving) stopRequested = true;
        else request = 't';
      }
    }
  }
  while (Serial.available()) {
    const char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (!commandOverflow && commandLength == 1) {
        if (command[0] == 's') stopRequested = true;
        else if (command[0] == 'f' || command[0] == 'r' || command[0] == 't' || command[0] == 'c' || command[0] == 'C') request = command[0];
        else if (command[0] == '?') Serial.println(moving ? "MOVING" : "IDLE: motor disabled");
      }
      commandLength = 0;
      commandOverflow = false;
    } else if (commandLength < sizeof(command)) command[commandLength++] = c;
    else commandOverflow = true;
  }
  if (stopRequested) stopMotor("STOPPED: motor disabled");
  else if (request && !moving) {
    timedPair = request == 't';
    targetPulses = (request == 'c' || request == 'C') ? 6400 : MOVE_PULSES;
    moveTimeoutMs = (request == 'c' || request == 'C') ? 40000 : 3000;
    reversePhase = false;
    paused = false;
    digitalWrite(DIR_PIN, (request == 'r' || request == 'C') ? LOW : HIGH);
    pulses = 0;
    started = millis();
    nextPulse = micros() + 10000;
    digitalWrite(EN_PIN, LOW);
    moving = true;
    Serial.println(timedPair ? "FORWARD: 5 seconds" : (request == 'c' || request == 'C') ? "TWO REVOLUTIONS: 6400 pulses, automatic stop, 40s timeout." : "Moving 400 pulses; automatic stop in about 2 seconds.");
  }
  if (moving && timedPair) {
    const uint32_t elapsed = millis() - started;
    if (elapsed >= 11000) stopMotor("DONE: motor disabled");
    else if (elapsed >= 6000 && !reversePhase) {
      reversePhase = true;
      paused = false;
      digitalWrite(DIR_PIN, LOW);
      digitalWrite(EN_PIN, LOW);
      nextPulse = micros() + PULSE_INTERVAL_US;
      Serial.println("REVERSE: 5 seconds");
    } else if (elapsed >= 5000 && !reversePhase && !paused) {
      paused = true;
      digitalWrite(EN_PIN, HIGH);
      Serial.println("PAUSE: 1 second, motor disabled");
    }
  }
  if (moving && !timedPair && millis() - started >= moveTimeoutMs) stopMotor("TIMEOUT: motor disabled");
  if (moving && !paused && static_cast<int32_t>(micros() - nextPulse) >= 0) {
    digitalWrite(STEP_PIN, HIGH);
    delayMicroseconds(5);
    digitalWrite(STEP_PIN, LOW);
    nextPulse = micros() + PULSE_INTERVAL_US; // Never burst to catch up.
    ++pulses;
    if (!timedPair && pulses >= targetPulses) stopMotor("DONE: motor disabled");
  }
  if (millis() - lastReading >= 250) {
    lastReading = millis();
    uint8_t data[5], field[3];
    if (sensorReady && readSensor(0x0B, data, 5) && readSensor(0x1A, field, 3)) {
      unsigned angle = ((unsigned(data[1]) << 8) | data[2]) & 4095;
      unsigned magnitude = ((unsigned(field[1]) << 8) | field[2]) & 4095;
      Serial.printf("N=%lu move=%u pulses=%u MD=%u ML=%u MH=%u raw=%u AGC=%u mag=%u out_mV=%lu\n",
        (unsigned long)++sampleNumber, unsigned(moving), unsigned(pulses),
        unsigned(bool(data[0]&32)), unsigned(bool(data[0]&16)), unsigned(bool(data[0]&8)),
        angle, unsigned(field[0]), magnitude, (unsigned long)analogReadMilliVolts(34));
    } else {
      if (moving) stopMotor("STOP: sensor read failed");
      Serial.println("Sensor read failed. Power off and check SDA21/SCL22, 3V3 and GND. Retrying.");
    }
  }
  delayMicroseconds(50);
}
