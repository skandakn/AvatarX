# AvatarX — Roller Conveyor Scanner & Diverter (`roller-iot`)

Automated airport-baggage-style garbage conveyor scanner that detects waste items, classifies them via Member 1's Vision API (`:8001`), actuates a PWM diverter arm into the matching dustbin (`YELLOW`, `RED`, `WHITE`, `BLUE`, `GREEN`), monitors ultrasonic bin fill levels, and streams real-time segregation events to Member 5's Backend API (`:8000`).

---

## Run Simulator Mode in 1 Command (No Hardware Needed)

From inside `roller-iot/`:

```bash
pip install -r requirements.txt && python roller_controller.py
```

By default, `SIMULATION_MODE=true` is active when `.env` is absent (or copied from `.env.example`), so the controller immediately:
1. Cycles through bundled sample waste images in `sample_images/` every 3 seconds (and immediately prioritizes any image you drop into `watch_drop/`).
2. Calls Member 1's `POST http://localhost:8001/api/vision/classify` — and automatically falls back to the built-in offline classifier if the vision server isn't running yet.
3. Simulates the conveyor belt state machine (`IDLE -> SCANNING -> PUSHING_TO_<BIN> -> IDLE`) and updates ultrasonic bin fill percentages.
4. Pushes every segregation event to Member 5's `POST http://localhost:8000/api/scanner/events`.

Useful one-off demo flags:

```bash
# Single scan and exit
python roller_controller.py --once

# Run 5 fast cycles (0.5s apart)
python roller_controller.py --max-cycles 5 --interval 0.5
```

Interactive Simulator Keys (when running in a terminal):
- `[t]` Trigger an immediate manual scan
- `[e]` Empty all simulated dustbins back to `0%`
- `[p]` Pause / resume conveyor belt
- `[q]` Quit cleanly

---

## Architecture & Conveyor State Machine

```
  [IR Sensor / Watch Folder]
              |
              v
           (IDLE) ---> [Item Detected] ---> (SCANNING)
                                                |
                              POST /api/vision/classify (:8001)
                                                |
                                                v
      (IDLE) <--- [Read Ultrasonic Fill %] <--- (PUSHING_TO_<BIN>)
         |
         +---> POST /api/scanner/events (:8000)
```

### Bin & Servo Angle Mapping (Aligned with `ai-vision/mapper.py`)

| Bin Color | Waste Stream | Diverter Servo Angle |
|---|---|---|
| `GREEN` | General, Paper/Cardboard & Biodegradable Waste | `10°` |
| `YELLOW` | Infectious & Blood-Contaminated Waste | `35°` |
| `RED` | Contaminated Recyclable Plastics & Tubing | `80°` |
| *(Home)* | *Neutral Pass-Through Position* | *`90°`* |
| `WHITE` | Sharps (Needles, Syringes, Blades) | `125°` |
| `BLUE` | Medical Glassware, Vials & Ampoules | `160°` |

### Backend Event JSON Contract (`POST /api/scanner/events`)

```json
{
  "station_id": "ROLLER-01",
  "item_label": "surgical_mask",
  "confidence": 0.92,
  "bin_color": "YELLOW",
  "servo_angle": 35,
  "bin_fill_pct": 42.5,
  "timestamp": "2026-12-10T10:05:00+00:00"
}
```

---

## Hardware Mode & Wiring Pins

Copy `.env.example` to `.env` and switch to hardware mode:

```dotenv
SIMULATION_MODE=false
DRIVER_BACKEND=serial   # or "gpio" for direct Raspberry Pi control
SERIAL_PORT=COM3        # e.g. /dev/ttyUSB0 on Linux / Raspberry Pi
```

### 1. ESP32 Firmware (`firmware/roller_diverter.ino`)

Flash `firmware/roller_diverter.ino` via Arduino IDE (install **`ESP32Servo`** from Library Manager, baud `115200`).

| Component | Signal | ESP32 GPIO | Notes |
|---|---|---|---|
| IR Break-Beam / Obstacle Sensor | `OUT` | `GPIO 27` | Configured `INPUT_PULLUP` (active-LOW trigger) |
| Diverter Servo (MG996R / SG90) | `PWM` | `GPIO 13` | 50 Hz PWM (`0.5–2.5 ms`); power servo from external 5V BEC + common GND |
| Conveyor Motor Relay / MOSFET | `CTRL` | `GPIO 26` | Active-HIGH relay/driver enable |
| Status LED | `LED` | `GPIO 2` | Onboard ESP32 blue indicator |
| `YELLOW` Bin HC-SR04 | `TRIG` / `ECHO` | `GPIO 16` / `GPIO 34` | Use 1kΩ / 2kΩ voltage divider on 5V `ECHO` to 3.3V |
| `RED` Bin HC-SR04 | `TRIG` / `ECHO` | `GPIO 17` / `GPIO 35` | Use 1kΩ / 2kΩ voltage divider on 5V `ECHO` to 3.3V |
| `WHITE` Bin HC-SR04 | `TRIG` / `ECHO` | `GPIO 18` / `GPIO 36` | Use 1kΩ / 2kΩ voltage divider on 5V `ECHO` to 3.3V |
| `BLUE` Bin HC-SR04 | `TRIG` / `ECHO` | `GPIO 19` / `GPIO 39` | Use 1kΩ / 2kΩ voltage divider on 5V `ECHO` to 3.3V |
| `GREEN` Bin HC-SR04 | `TRIG` / `ECHO` | `GPIO 25` / `GPIO 32` | Use 1kΩ / 2kΩ voltage divider on 5V `ECHO` to 3.3V |

#### Serial Protocol (`115200` baud, newline-delimited JSON)
- **ESP32 -> Host:** `{"event":"ITEM_DETECTED","ir_triggered":true,"timestamp_ms":12345}`
- **Host -> ESP32:** `DIVERT 35 YELLOW` -> ESP32 sweeps servo to `35°`, holds 900 ms, returns to `90°`, reads bin ultrasonic sensor, replies `{"event":"DIVERTED","bin_color":"YELLOW","servo_angle":35,"distance_cm":28.0,"bin_fill_pct":42.5}`
- **Host -> ESP32:** `FILL` -> replies `{"event":"FILL_LEVELS","YELLOW":42.5,"RED":29.0,"WHITE":14.0,"BLUE":22.5,"GREEN":31.0}`
- **Host -> ESP32:** `HOME` / `BELT ON` / `BELT OFF` / `PING`

### 2. Direct Raspberry Pi GPIO Mode (`DRIVER_BACKEND=gpio`)

If wiring sensors directly to a Raspberry Pi (uncomment `RPi.GPIO` in `requirements.txt`), default BCM pins (configurable in `.env`) are:

| Component | BCM Pin | Physical Pin |
|---|---|---|
| IR Sensor (`INPUT_PULLUP`) | `GPIO 17` | Pin 11 |
| Diverter Servo (50 Hz PWM) | `GPIO 26` | Pin 37 |
| Ultrasonic `TRIG` | `GPIO 23` | Pin 16 |
| Ultrasonic `ECHO` (3.3V divided) | `GPIO 24` | Pin 18 |
| USB / Pi Camera | USB / CSI | `CAMERA_INDEX=0` |

---

## Running Tests

```bash
python -m pytest tests/ -v
```
