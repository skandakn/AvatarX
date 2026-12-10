/*
 * AvatarX - Automated Roller Conveyor Waste Diverter Firmware (ESP32)
 * --------------------------------------------------------------------
 * Hardware roles:
 *   1. IR Break-Beam / Obstacle Sensor detects waste item entering scan zone
 *      and emits `{"event":"ITEM_DETECTED",...}` over USB Serial (115200 baud).
 *   2. Receives classification commands from Python host (`roller_controller.py`):
 *        - `DIVERT <angle> <bin_color>` -> actuates PWM diverter arm, returns home,
 *          and measures ultrasonic fill level of the target dustbin.
 *        - `FILL [bin_color]`           -> reports ultrasonic fill % for all 4 bins.
 *        - `HOME`                       -> returns diverter arm to neutral 90 deg.
 *        - `BELT <ON|OFF>`              -> enables/pauses conveyor motor relay.
 *        - `PING`                       -> health check handshake.
 *   3. 5x HC-SR04 Ultrasonic Sensors monitor dustbin fill levels continuously.
 *
 * Dependencies (Arduino Library Manager):
 *   - ESP32Servo by Kevin Harrington / John K. Bennett
 *
 * Note on HC-SR04 ECHO pins (GPIO 34, 35, 36, 39, 32):
 *   ESP32 GPIOs are 3.3V-tolerant. Use a 1kOhm / 2kOhm resistor divider on each
 *   5V HC-SR04 ECHO line before connecting to the ESP32 ECHO pins.
 */

#include <Arduino.h>
#include <ESP32Servo.h>

// -------------------- Pin Definitions (Safe ESP32 GPIOs) --------------------
static const int IR_SENSOR_PIN      = 27;  // Active-LOW IR obstacle/break-beam sensor (INPUT_PULLUP)
static const int SERVO_PIN          = 13;  // PWM diverter servo signal (50 Hz)
static const int CONVEYOR_RELAY_PIN = 26;  // Conveyor DC motor relay / MOSFET gate (active HIGH)
static const int STATUS_LED_PIN     = 2;   // ESP32 onboard status LED

// Bin index order (aligned with ai-vision): 0=YELLOW, 1=RED, 2=WHITE, 3=BLUE, 4=GREEN
static const int NUM_BINS = 5;
static const char* BIN_NAMES[NUM_BINS] = {"YELLOW", "RED", "WHITE", "BLUE", "GREEN"};
static const int TRIG_PINS[NUM_BINS]   = {16, 17, 18, 19, 25};  // Output-capable GPIOs
static const int ECHO_PINS[NUM_BINS]   = {34, 35, 36, 39, 32};  // Input pins (via 3.3V divider)

// -------------------- Mechanical & Sensor Calibration -----------------------
static const int SERVO_HOME_ANGLE       = 90;
static const int SERVO_MIN_US           = 500;   // 0.5 ms pulse (0 deg)
static const int SERVO_MAX_US           = 2500;  // 2.5 ms pulse (180 deg)
static const int SERVO_STEP_DELAY_MS    = 8;     // Smooth sweep speed to avoid voltage sag
static const unsigned long DIVERT_HOLD_MS = 900; // Dwell time to push item into bin chute

static const float BIN_EMPTY_CM         = 45.0f; // Sensor distance when dustbin is empty
static const float BIN_FULL_CM          = 5.0f;  // Sensor distance when dustbin is full
static const unsigned long ECHO_TIMEOUT_US = 30000UL; // ~5m max range, prevents blocking

static const unsigned long IR_DEBOUNCE_MS  = 60;
static const unsigned long IR_COOLDOWN_MS  = 2200;

// -------------------- Runtime State -----------------------------------------
Servo diverterServo;
int currentServoAngle = SERVO_HOME_ANGLE;

bool beltRunning = true;
bool irPrevActive = false;
unsigned long lastIrEdgeMs = 0;
unsigned long lastDetectSentMs = 0;

static const size_t CMD_BUF_SIZE = 128;
char cmdBuffer[CMD_BUF_SIZE];
size_t cmdLen = 0;

// -------------------- Helper Functions --------------------------------------
int clampAngle(int angle) {
    if (angle < 0) return 0;
    if (angle > 180) return 180;
    return angle;
}

void moveServoSmooth(int targetAngle) {
    int clamped = clampAngle(targetAngle);
    int step = (clamped >= currentServoAngle) ? 1 : -1;
    while (currentServoAngle != clamped) {
        currentServoAngle += step;
        diverterServo.write(currentServoAngle);
        delay(SERVO_STEP_DELAY_MS);
    }
}

void setBeltState(bool running) {
    beltRunning = running;
    digitalWrite(CONVEYOR_RELAY_PIN, running ? HIGH : LOW);
}

int resolveBinIndex(const char* name) {
    for (int i = 0; i < NUM_BINS; ++i) {
        if (strcasecmp(name, BIN_NAMES[i]) == 0) {
            return i;
        }
    }
    return 0;
}

float readSingleDistanceCm(int trigPin, int echoPin) {
    digitalWrite(trigPin, LOW);
    delayMicroseconds(2);
    digitalWrite(trigPin, HIGH);
    delayMicroseconds(10);
    digitalWrite(trigPin, LOW);

    unsigned long durationUs = pulseIn(echoPin, HIGH, ECHO_TIMEOUT_US);
    if (durationUs == 0) {
        return BIN_EMPTY_CM;  // Sensor timeout/disconnected fallback -> 0% fill
    }
    return (float)durationUs / 58.2f;
}

float measureMedianDistanceCm(int binIndex) {
    if (binIndex < 0 || binIndex >= NUM_BINS) {
        return BIN_EMPTY_CM;
    }
    float samples[3];
    for (int i = 0; i < 3; ++i) {
        samples[i] = readSingleDistanceCm(TRIG_PINS[binIndex], ECHO_PINS[binIndex]);
        delay(12);
    }
    // 3-element sort for median noise rejection
    if (samples[0] > samples[1]) { float t = samples[0]; samples[0] = samples[1]; samples[1] = t; }
    if (samples[1] > samples[2]) { float t = samples[1]; samples[1] = samples[2]; samples[2] = t; }
    if (samples[0] > samples[1]) { float t = samples[0]; samples[0] = samples[1]; samples[1] = t; }
    return samples[1];
}

float distanceToFillPct(float distanceCm) {
    float span = BIN_EMPTY_CM - BIN_FULL_CM;
    if (span <= 1.0f) return 0.0f;
    float pct = ((BIN_EMPTY_CM - distanceCm) / span) * 100.0f;
    if (pct < 0.0f) pct = 0.0f;
    if (pct > 100.0f) pct = 100.0f;
    return pct;
}

void emitAllFillLevels() {
    Serial.print("{\"event\":\"FILL_LEVELS\"");
    for (int i = 0; i < NUM_BINS; ++i) {
        float dist = measureMedianDistanceCm(i);
        float fill = distanceToFillPct(dist);
        Serial.print(",\"");
        Serial.print(BIN_NAMES[i]);
        Serial.print("\":");
        Serial.print(fill, 1);
    }
    Serial.println("}");
}

void executeDivert(int targetAngle, const char* binName) {
    int binIdx = resolveBinIndex(binName);
    int angle = clampAngle(targetAngle);

    digitalWrite(STATUS_LED_PIN, HIGH);
    moveServoSmooth(angle);
    delay(DIVERT_HOLD_MS);
    moveServoSmooth(SERVO_HOME_ANGLE);
    digitalWrite(STATUS_LED_PIN, LOW);

    // Ensure conveyor resumes after diversion
    setBeltState(true);

    float distCm = measureMedianDistanceCm(binIdx);
    float fillPct = distanceToFillPct(distCm);

    Serial.print("{\"event\":\"DIVERTED\",\"bin_color\":\"");
    Serial.print(BIN_NAMES[binIdx]);
    Serial.print("\",\"servo_angle\":");
    Serial.print(angle);
    Serial.print(",\"distance_cm\":");
    Serial.print(distCm, 1);
    Serial.print(",\"bin_fill_pct\":");
    Serial.print(fillPct, 1);
    Serial.println("}");
}

void handleSerialCommand(char* line) {
    // Trim trailing whitespace/CR
    size_t len = strlen(line);
    while (len > 0 && (line[len - 1] == '\r' || line[len - 1] == ' ' || line[len - 1] == '\t')) {
        line[--len] = '\0';
    }
    if (len == 0) return;

    char* cmd = strtok(line, " ");
    if (!cmd) return;

    if (strcasecmp(cmd, "PING") == 0) {
        Serial.println("{\"event\":\"PONG\",\"firmware\":\"roller_diverter_v1\"}");
    } else if (strcasecmp(cmd, "HOME") == 0) {
        moveServoSmooth(SERVO_HOME_ANGLE);
        Serial.print("{\"event\":\"HOMED\",\"servo_angle\":");
        Serial.print(SERVO_HOME_ANGLE);
        Serial.println("}");
    } else if (strcasecmp(cmd, "FILL") == 0) {
        emitAllFillLevels();
    } else if (strcasecmp(cmd, "BELT") == 0) {
        char* arg = strtok(nullptr, " ");
        bool turnOn = (arg != nullptr && strcasecmp(arg, "ON") == 0);
        setBeltState(turnOn);
        Serial.print("{\"event\":\"BELT\",\"running\":");
        Serial.print(beltRunning ? "true" : "false");
        Serial.println("}");
    } else if (strcasecmp(cmd, "DIVERT") == 0) {
        char* angleStr = strtok(nullptr, " ");
        char* binStr = strtok(nullptr, " ");
        int angle = angleStr ? atoi(angleStr) : SERVO_HOME_ANGLE;
        const char* binName = binStr ? binStr : "YELLOW";
        executeDivert(angle, binName);
    } else {
        Serial.print("{\"event\":\"ERROR\",\"message\":\"Unknown command: ");
        Serial.print(cmd);
        Serial.println("\"}");
    }
}

void pollSerialCommands() {
    while (Serial.available() > 0) {
        char c = (char)Serial.read();
        if (c == '\n') {
            cmdBuffer[cmdLen] = '\0';
            handleSerialCommand(cmdBuffer);
            cmdLen = 0;
        } else if (cmdLen < CMD_BUF_SIZE - 1) {
            cmdBuffer[cmdLen++] = c;
        } else {
            // Buffer overflow guard: reset line
            cmdLen = 0;
        }
    }
}

void pollIrTrigger() {
    bool irActive = (digitalRead(IR_SENSOR_PIN) == LOW);
    unsigned long now = millis();

    if (irActive && !irPrevActive) {
        lastIrEdgeMs = now;
    }

    if (irActive &&
        (now - lastIrEdgeMs) >= IR_DEBOUNCE_MS &&
        (now - lastDetectSentMs) >= IR_COOLDOWN_MS) {
        lastDetectSentMs = now;
        digitalWrite(STATUS_LED_PIN, HIGH);
        Serial.print("{\"event\":\"ITEM_DETECTED\",\"ir_triggered\":true,\"timestamp_ms\":");
        Serial.print(now);
        Serial.println("}");
        delay(30);
        digitalWrite(STATUS_LED_PIN, LOW);
    }

    irPrevActive = irActive;
}

// -------------------- Setup & Main Loop -------------------------------------
void setup() {
    Serial.begin(115200);
    delay(200);

    pinMode(IR_SENSOR_PIN, INPUT_PULLUP);
    pinMode(CONVEYOR_RELAY_PIN, OUTPUT);
    pinMode(STATUS_LED_PIN, OUTPUT);
    digitalWrite(STATUS_LED_PIN, LOW);

    for (int i = 0; i < NUM_BINS; ++i) {
        pinMode(TRIG_PINS[i], OUTPUT);
        digitalWrite(TRIG_PINS[i], LOW);
        pinMode(ECHO_PINS[i], INPUT);
    }

    ESP32PWM::allocateTimer(0);
    diverterServo.setPeriodHertz(50);
    diverterServo.attach(SERVO_PIN, SERVO_MIN_US, SERVO_MAX_US);
    diverterServo.write(SERVO_HOME_ANGLE);
    currentServoAngle = SERVO_HOME_ANGLE;

    setBeltState(true);
    Serial.println("{\"event\":\"READY\",\"firmware\":\"roller_diverter_v1\"}");
}

void loop() {
    pollSerialCommands();
    pollIrTrigger();
    delay(10);
}
