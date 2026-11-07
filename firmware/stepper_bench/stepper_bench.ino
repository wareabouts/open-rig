#include <Arduino.h>

// One unloaded motor only. Driver: 16 microsteps, VREF about 0.70 V.
constexpr uint8_t STEP_PIN = 25;
constexpr uint8_t DIR_PIN = 26;
constexpr uint8_t EN_PIN = 27;
constexpr uint8_t BUTTON_PIN = 0; // On-board BOOT, active low.
constexpr uint16_t MOVE_PULSES = 400;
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
  Serial.begin(115200);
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
        else if (command[0] == 'f' || command[0] == 'r' || command[0] == 't') request = command[0];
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
    reversePhase = false;
    paused = false;
    digitalWrite(DIR_PIN, request == 'r' ? LOW : HIGH);
    pulses = 0;
    started = millis();
    nextPulse = micros() + 10000;
    digitalWrite(EN_PIN, LOW);
    moving = true;
    Serial.println(timedPair ? "FORWARD: 5 seconds" : "Moving 400 pulses; automatic stop in about 2 seconds.");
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
  if (moving && !timedPair && millis() - started >= 3000) stopMotor("TIMEOUT: motor disabled");
  if (moving && !paused && static_cast<int32_t>(micros() - nextPulse) >= 0) {
    digitalWrite(STEP_PIN, HIGH);
    delayMicroseconds(5);
    digitalWrite(STEP_PIN, LOW);
    nextPulse = micros() + PULSE_INTERVAL_US; // Never burst to catch up.
    ++pulses;
    if (!timedPair && pulses >= MOVE_PULSES) stopMotor("DONE: motor disabled");
  }
  delayMicroseconds(50);
}
