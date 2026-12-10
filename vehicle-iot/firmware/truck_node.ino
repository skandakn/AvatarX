/*
 * ESP32 truck telemetry node.
 * Libraries: TinyGPSPlus, HX711 Arduino Library.
 * Set Wi-Fi credentials, BACKEND_URL (ESP32 needs a reachable LAN host IP),
 * and calibrate the load-cell scale factor before field use.
 */
#include <WiFi.h>
#include <HTTPClient.h>
#include <TinyGPS++.h>
#include "HX711.h"

const char *WIFI_SSID = "YOUR_WIFI_SSID";
const char *WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
// Use the backend machine's LAN IP; localhost refers to the ESP32 itself.
const char *BACKEND_URL = "http://192.168.1.10:8000/api/telemetry";
const char *TRIP_START_URL = "http://192.168.1.10:8000/api/trips/start";
const char *TRUCK_ID = "VAN-01";
const char *TRIP_ID = "TRIP-101";
const float PRE_LOAD_KG = 150.0f; // dock/HX711 measurement captured at trip start
const float LOAD_CELL_SCALE = -7050.0f; // calibrate for your load cell and mechanics

// UART2 GPS (Neo-6M), HX711, rear break-beam, tailgate reed switch, ultrasonic.
static const int GPS_RX = 16, GPS_TX = 17;
static const int HX711_DOUT = 4, HX711_SCK = 5;
static const int IR_BEAM_PIN = 27;       // LOW when beam is interrupted
static const int TAILGATE_REED_PIN = 26; // LOW when gate is open (INPUT_PULLUP)
static const int SONAR_TRIG_PIN = 25;
static const int SONAR_ECHO_PIN = 33;

TinyGPSPlus gps;
HardwareSerial gpsSerial(2);
HX711 scale;
bool tripStarted = false;
unsigned long lastSend = 0;
const unsigned long SEND_EVERY_MS = 2000;

String isoTimestamp() {
  // Backend may replace this with receive time until a network clock is set.
  // GPS date/time is preferred when valid.
  if (gps.date.isValid() && gps.time.isValid()) {
    char stamp[32];
    snprintf(stamp, sizeof(stamp), "%04d-%02d-%02dT%02d:%02d:%02dZ",
             gps.date.year(), gps.date.month(), gps.date.day(),
             gps.time.hour(), gps.time.minute(), gps.time.second());
    return String(stamp);
  }
  return "";
}

void connectWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  unsigned long started = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - started < 15000) delay(250);
}

bool postJson(const char *url, const String &body) {
  if (WiFi.status() != WL_CONNECTED) return false;
  HTTPClient http;
  http.setTimeout(1500);
  http.begin(url);
  http.addHeader("Content-Type", "application/json");
  int code = http.POST(body);
  http.end();
  return code >= 200 && code < 300;
}

float bedWeightKg() {
  if (!scale.is_ready()) return NAN;
  float kg = scale.get_units(3);
  return kg < 0 ? 0 : kg;
}

bool ultrasonicExitCrossing() {
  digitalWrite(SONAR_TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(SONAR_TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(SONAR_TRIG_PIN, LOW);
  unsigned long duration = pulseIn(SONAR_ECHO_PIN, HIGH, 12000);
  if (duration == 0) return false;
  float cm = duration * 0.0343f / 2.0f;
  // Short-range crossing observed in the rear exit plane.
  return cm > 5.0f && cm < 120.0f;
}

void setup() {
  Serial.begin(115200);
  gpsSerial.begin(9600, SERIAL_8N1, GPS_RX, GPS_TX);
  pinMode(IR_BEAM_PIN, INPUT_PULLUP);
  pinMode(TAILGATE_REED_PIN, INPUT_PULLUP);
  pinMode(SONAR_TRIG_PIN, OUTPUT);
  pinMode(SONAR_ECHO_PIN, INPUT);
  scale.begin(HX711_DOUT, HX711_SCK);
  scale.set_scale(LOAD_CELL_SCALE);
  scale.tare();
  connectWiFi();
}

void loop() {
  while (gpsSerial.available()) gps.encode(gpsSerial.read());
  connectWiFi();
  if (millis() - lastSend < SEND_EVERY_MS) { delay(10); return; }
  lastSend = millis();

  bool gpsValid = gps.location.isValid();
  double lat = gpsValid ? gps.location.lat() : 0.0;
  double lng = gpsValid ? gps.location.lng() : 0.0;
  float speed = gps.speed.isValid() ? gps.speed.kmph() : 0.0f;
  float heading = gps.course.isValid() ? gps.course.deg() : 0.0f;
  bool tailgateOpen = digitalRead(TAILGATE_REED_PIN) == LOW;
  bool objectCrossed = digitalRead(IR_BEAM_PIN) == LOW || ultrasonicExitCrossing();
  bool fallDetected = speed > 2.0f && (tailgateOpen || objectCrossed);
  float currentLoad = bedWeightKg();
  if (isnan(currentLoad)) currentLoad = 0.0f;

  if (!tripStarted) {
    String start = String("{\"truck_id\":\"") + TRUCK_ID +
      "\",\"trip_id\":\"" + TRIP_ID + "\",\"pre_load_kg\":" + String(PRE_LOAD_KG, 1) + "}";
    tripStarted = postJson(TRIP_START_URL, start);
  }

  bool weightAlert = PRE_LOAD_KG > 0 && fabs(currentLoad - PRE_LOAD_KG) / PRE_LOAD_KG > 0.03f;
  String alert = fallDetected ? "WASTE_FALL_DETECTED" :
                 weightAlert ? "WEIGHT_VARIANCE_ALERT" : "";
  String timestamp = isoTimestamp();
  String payload = String("{\"truck_id\":\"") + TRUCK_ID +
    "\",\"trip_id\":\"" + TRIP_ID + "\",\"lat\":" + String(lat, 6) +
    ",\"lng\":" + String(lng, 6) + ",\"speed_kmh\":" + String(speed, 1) +
    ",\"heading\":" + String(heading, 1) + ",\"pre_load_kg\":" + String(PRE_LOAD_KG, 1) +
    ",\"current_load_kg\":" + String(currentLoad, 1) +
    ",\"tailgate_open\":" + String(tailgateOpen ? "true" : "false") +
    ",\"exit_fall_detected\":" + String(fallDetected ? "true" : "false") +
    ",\"timestamp\":\"" + timestamp + "\"";
  if (alert.length()) payload += String(",\"alert_type\":\"") + alert + "\"";
  payload += "}";
  Serial.println(payload);
  postJson(BACKEND_URL, payload);
}
