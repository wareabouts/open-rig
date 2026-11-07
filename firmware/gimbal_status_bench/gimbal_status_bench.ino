#include <Arduino.h>
#include <BLEDevice.h>
#include <atomic>
#include <esp_gattc_api.h>

// Serial r is status-only. BOOT release requests one bounded pan pulse.
static uint8_t query[] = {0xaa,0x55,0x06,0x00,0x00,0x57,0x5d,0xff};
static uint8_t buffer[1024];
static size_t used = 0;
static std::atomic<bool> received(false);
static BLEClient *client;

static void discard(size_t count) {
  memmove(buffer, buffer + count, used - count);
  used -= count;
}

static void notification(BLERemoteCharacteristic *, uint8_t *data, size_t size, bool) {
  for (size_t i = 0; i < size; ++i) {
    if (used == sizeof(buffer)) discard(1);
    buffer[used++] = data[i];
    while (used >= 2) {
      if (buffer[0] != 0xaa || buffer[1] != 0x55) { discard(1); continue; }
      if (used < 4) break;
      size_t length = (size_t(buffer[3]) << 8) + buffer[2] + 2;
      if (length < 8 || length > sizeof(buffer)) { discard(1); continue; }
      if (used < length) break;
      uint8_t checksum = 0;
      for (size_t j = 2; j < length - 2; ++j) checksum += buffer[j];
      if (buffer[length-1] != 0xff || buffer[length-2] != checksum) { discard(1); continue; }
      Serial.print("VALID_FRAME ");
      for (size_t j = 0; j < length; ++j) Serial.printf("%02x", buffer[j]);
      Serial.println();
      if (length == 24 && buffer[4] == 0 && buffer[5] == 0x57) {
        Serial.printf("STATUS_OK candidate_mode_code=%u uptime_ms=%lu\n", buffer[20], (unsigned long)millis());
        received.store(true);
      }
      discard(length);
    }
  }
}

// Use nonblocking IDF writes for the bounded pulse. Arduino writeValue waits
// indefinitely for its completion event, which cannot enforce a motion deadline.
static bool submitPan(BLERemoteCharacteristic *writer, uint8_t speed) {
  uint8_t frame[] = {0xaa,0x55,0x0c,0,0,0x67,0,speed,0,0,0,0,0,0xff};
  for (size_t i = 2; i < 12; ++i) frame[12] += frame[i];
  if (!client->isConnected()) return false;
  return esp_ble_gattc_write_char(client->getGattcIf(), client->getConnId(),
    writer->getHandle(), sizeof(frame), frame, ESP_GATT_WRITE_TYPE_NO_RSP,
    ESP_GATT_AUTH_REQ_NONE) == ESP_OK;
}

static void panPulse(BLERemoteCharacteristic *writer) {
  if (!writer->canWriteNoResponse()) {
    Serial.println("MOTION_BLOCKED: device lacks nonblocking writes. No movement sent.");
    return;
  }
  if (!submitPan(writer, 0)) {
    Serial.println("MOTION_BLOCKED: initial stop could not be queued. Reconnect and retry.");
    return;
  }
  delay(60);
  Serial.println("PAN_BEGIN: +20 raw for at most 500ms; press BOOT again to stop early.");
  uint32_t start = millis();
  bool failed = false;
  while (millis() - start < 500 && digitalRead(0) == HIGH) {
    if (!submitPan(writer, 20)) { failed = true; break; }
    uint32_t sent = millis();
    while (millis() - sent < 60 && millis() - start < 500 && digitalRead(0) == HIGH) delay(2);
  }
  unsigned stops = 0;
  for (unsigned i = 0; i < 5; ++i) { if (submitPan(writer, 0)) ++stops; delay(60); }
  Serial.printf("PAN_END: stop requests queued=%u/5, motion_write_failed=%u. Queue success does not confirm physical stopping.\n", stops, unsigned(failed));
  if (stops != 5) Serial.println("STOP_DELIVERY_ERROR: power off gimbal if still moving. Reconnect before retrying.");
}

static void runProbe(bool move = false) {
  Serial.println("SCAN: looking for SX3S-B4R2WR / E3:25:26:04:4A:0D for 10 seconds.");
  BLEScan *scan = BLEDevice::getScan();
  scan->setActiveScan(true);
  BLEScanResults *results = scan->start(10, false);
  bool found = false;
  if (results) for (uint32_t i = 0; i < results->getCount(); ++i) {
    BLEAdvertisedDevice device = results->getDevice(i);
    // Address observed in macOS Bluetooth on 2026-11-06.
    // Keep the exact-name fallback in case the peripheral rotates its address.
    String address = device.getAddress().toString();
    if (!address.equalsIgnoreCase("e3:25:26:04:4a:0d") && device.getName() != "SX3S-B4R2WR") continue;
    found = true;
    Serial.printf("FOUND %s address=%s type=%u\n", device.getName().c_str(), device.getAddress().toString().c_str(), device.getAddressType());
    if (!client->connect(device.getAddress(), device.getAddressType(), 15000)) {
      Serial.println("CONNECT_FAILED: close Hohem Joy, disconnect other Bluetooth clients, power-cycle gimbal, then send r.");
      break;
    }
    Serial.println("CONNECTED: discovering FFE0.");
    auto *service = client->getService(BLEUUID(uint16_t(0xffe0)));
    auto *writer = service ? service->getCharacteristic(BLEUUID(uint16_t(0xffe1))) : nullptr;
    auto *reader = service ? service->getCharacteristic(BLEUUID(uint16_t(0xffe2))) : nullptr;
    if (!writer || !reader || !writer->canWrite() || !reader->canNotify()) {
      Serial.println("GATT_MISMATCH: expected writable FFE1 and notifying FFE2. No query sent. Verify device and retry with r.");
      break;
    }
    reader->registerForNotify(notification);
    delay(300);
    received.store(false);
    Serial.println("STATUS_QUERY aa55060000575dff");
    if (!writer->writeValue(query, sizeof(query), true)) {
      Serial.println("WRITE_FAILED: status request failed. Send r to reconnect and retry.");
      break;
    }
    uint32_t started = millis();
    while (!received.load() && client->isConnected() && millis() - started < 10000) delay(20);
    if (!received.load()) Serial.println("STATUS_MISSING: no validated 0x57 reply. Send r to reconnect and retry; preserve this output for protocol comparison.");
    if (move && received.load() && client->isConnected() && digitalRead(0) == HIGH) panPulse(writer);
    break;
  }
  if (!found) Serial.println("NOT_FOUND: close Hohem Joy and disconnect gimbal from other hosts; power-cycle gimbal, then send r to scan again.");
  if (client->isConnected()) client->disconnect();
  scan->clearResults();
  Serial.println("IDLE: disconnected. Send r to repeat. Stepper drivers disabled.");
}

void setup() {
  // Preserve the known bench wiring's inactive state.
  for (uint8_t pin : {27, 23}) { digitalWrite(pin, HIGH); pinMode(pin, OUTPUT); digitalWrite(pin, HIGH); }
  pinMode(25, OUTPUT); digitalWrite(25, LOW);
  pinMode(0, INPUT_PULLUP);
  Serial.begin(115200);
  delay(1000);
  Serial.println("READY: r=status only. Press/release BOOT for scan, status, then 500ms pan + stop. No startup motion.");
  BLEDevice::init("Open Gimbal status probe");
  client = BLEDevice::createClient();
}
void loop() {
  static bool last = HIGH;
  static bool armed = false;
  static uint32_t changed = 0;
  bool button = digitalRead(0);
  if (button != last) { last = button; changed = millis(); }
  if (millis() - changed >= 40) {
    if (!button) armed = true;
    else if (armed) {
      armed = false;
      runProbe(true);
      // Discard button activity during the scan/move; require a fresh press.
      while (digitalRead(0) == LOW) delay(10);
      last = HIGH;
      changed = millis();
    }
  }
  if (Serial.available() && Serial.read() == 'r') runProbe();
  delay(20);
}
