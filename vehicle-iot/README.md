# Vehicle IoT: Garbage Van Tracking

ESP32 firmware and a live Python simulator for GPS route telemetry, rear exit fall detection, and pre-load versus in-truck weight verification. Telemetry follows the shared backend shape and posts every two seconds to `POST /api/telemetry`; each run also attempts `POST /api/trips/start` with the dock weight.

The event fields are `truck_id`, `trip_id`, `lat`, `lng`, `speed_kmh`, `heading`, `pre_load_kg`, `current_load_kg`, `tailgate_open`, `exit_fall_detected`, and ISO 8601 `timestamp`. `alert_type` is included when a rule fires: `WASTE_FALL_DETECTED`, `WEIGHT_VARIANCE_ALERT`, or `UNAUTHORIZED_DUMPING_STOP`.

The schema draws on the [AI4WASTE waste collection dataset](https://github.com/AI4WASTE/Dataset), which describes vehicle-mounted GPS, RFID, radar, and accelerometer sensor records with annotated collection events. Its CC BY 4.0 terms apply to that dataset; this module does not include dataset files.

## Python simulator

Python 3.10+; runtime uses only the standard library.

```powershell
python vehicle-iot/simulator.py
```

Set backend and dock load as needed:

```powershell
python vehicle-iot/simulator.py --backend http://localhost:8000 --pre-load-kg 150
```

The default route interpolates waypoints around Bengaluru. In an interactive terminal, press:

| Key | Demo action |
| --- | --- |
| `1` | Normal transit |
| `2` | Simulate a bag crossing the rear exit plane while moving |
| `3` | Drop the simulated load by 5 kg (weight variance alert) |
| `4` | Stop at an off-route point to simulate unauthorized dumping |
| `q` | Quit |

CLI switches `--fall`, `--weight-drop-kg 5`, and `--unauthorized-off-route-stop` start in an event state. `--once` sends one telemetry sample, useful for checking payload shape. A successful trip-start request records `pre_load_kg`; if the endpoint is unavailable, telemetry continues and prints the connection error.

## ESP32 hardware

Install Arduino libraries **TinyGPSPlus** and **HX711**. In `firmware/truck_node.ino`, configure Wi-Fi, the backend machine's LAN IP, trip identifiers, dock weight, and calibrated HX711 scale factor. Wiring defaults: Neo-6M UART2 RX/TX 16/17; HX711 DOUT/SCK 4/5; tailgate reed switch 26; IR beam 27; ultrasonic trigger/echo 25/33. Switch polarities and load-cell calibration depend on the installed hardware.

The ESP32 samples GPS, bed load, reed switch, beam and ultrasonic input every two seconds. It flags a fall when the tailgate opens or the exit plane is crossed while speed exceeds 2 km/h, and flags weight variance when the absolute difference from the recorded dock weight exceeds 3%. It retries Wi-Fi and trip start. The host must be reachable over the LAN; `localhost` on the ESP32 is the ESP32 itself.

## Backend contract

- `POST /api/trips/start`: `{ "truck_id": "VAN-01", "trip_id": "TRIP-101", "pre_load_kg": 150.0, "timestamp": "..." }`
- `POST /api/telemetry`: the shared telemetry fields above, plus optional `alert_type`.

The simulator sends `heading` along with the requested payload. Backend-specific validation or authentication can be added through the backend contract; this module currently sends plain JSON over HTTP.
