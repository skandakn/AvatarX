# AvatarX — AI Vision Waste Segregation Service (`ai-vision/`)

FastAPI + Ultralytics YOLOv8n inference service (with CPU heuristic fallback) for biomedical and municipal waste identification, color-coded bin mapping, and real-time roller-scanner streaming.

Adapted from open-source patterns in:
- [`fikriaf/AI-Vision-Web`](https://github.com/fikriaf/AI-Vision-Web) (FastAPI + WebSocket + YOLOv8 pipeline)
- [`manjunathsept11/Medical-Waste-Object-Detection-Using-YOLO`](https://github.com/manjunathsept11/Medical-Waste-Object-Detection-Using-YOLO) (medical waste classes)
- [`boss4848/waste-detection`](https://github.com/boss4848/waste-detection) (recyclable / non-recyclable / hazardous taxonomy)

---

## Standardized Bin & Servo Diverter Mapping

| Bin Color | Servo Angle | Waste Category | Example Items |
| :--- | :--- | :--- | :--- |
| `YELLOW` | `35°` | Infectious / Blood-Contaminated | Blooded cotton, gauze, dressings, surgical masks |
| `RED` | `80°` | Contaminated Recyclable Plastics | IV tubing, saline bottles, gloves, plastic bottles |
| `WHITE` | `125°` | Sharps Waste | Syringes, needles, scalpels, blades |
| `BLUE` | `160°` | Medical Glassware | Vials, ampoules, glass bottles |
| `GREEN` | `10°` | General / Biodegradable Waste | Organic waste, clean paper/cardboard |

---

## Quick Start (Local CPU / Dev)

```bash
cd ai-vision

# 1. Create virtual environment & install dependencies (CPU PyTorch + Ultralytics)
uv venv --python 3.11
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

uv pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision
uv pip install -r requirements.txt

# 2. (Optional) Regenerate sample test images
python generate_samples.py

# 3. Start API server on port 8001
uvicorn main:app --host 0.0.0.0 --port 8001 --reload
```

> **Offline / Zero-Download Instant Demo:**  
> Set `VISION_ENGINE_MODE=fallback` in `.env` (or pass `VISION_ENGINE_MODE=fallback uvicorn main:app --port 8001`) to bypass downloading `yolov8n.pt` and run the built-in OpenCV heuristic classifier immediately.

---

## API & Curl Test Commands

### 1. Health Check
```bash
curl -s http://localhost:8001/health | python -m json.tool
```

### 2. Classify Uploaded Waste Image (`POST /api/vision/classify`)
```bash
# White bin (Sharps - Syringe)
curl -s -X POST "http://localhost:8001/api/vision/classify" \
  -F "file=@samples/sample_white_syringe.jpg"

# Yellow bin (Infectious - Blooded Cotton)
curl -s -X POST "http://localhost:8001/api/vision/classify" \
  -F "file=@samples/sample_yellow_blooded_cotton.jpg"

# Red bin (Contaminated Recyclable - IV Tube)
curl -s -X POST "http://localhost:8001/api/vision/classify" \
  -F "file=@samples/sample_red_iv_tube.jpg"

# Blue bin (Glassware - Vial)
curl -s -X POST "http://localhost:8001/api/vision/classify" \
  -F "file=@samples/sample_blue_vial.jpg"
```

### 3. Real-Time Roller Scanner Stream (`WS /ws/scanner`)
Accepts either **raw JPEG/PNG bytes** (from Raspberry Pi / OpenCV) or **JSON** (`{"frame_base64": "...", "station_id": "ROLLER-01"}`):

```python
import asyncio, websockets

async def test_ws():
    async with websockets.connect("ws://localhost:8001/ws/scanner") as ws:
        with open("samples/sample_white_syringe.jpg", "rb") as f:
            await ws.send(f.read())
        print(await ws.recv())

asyncio.run(test_ws())
```

---

## Fine-Tuning YOLOv8 on Medical & Municipal Waste (`train.py`)

```bash
# Option A: Train on a local YOLO dataset (data.yaml)
python train.py --data path/to/data.yaml --weights yolov8n.pt --epochs 30 --device cpu

# Option B: Download & train directly from Roboflow Universe
export ROBOFLOW_API_KEY="your_key"
python train.py --roboflow-workspace YOUR_WS --roboflow-project YOUR_PROJ --roboflow-version 1

# Option C: Scaffold an empty starter dataset folder
python train.py --init-dataset-dir ./datasets/custom_medwaste
```

Trained weights are exported to `weights/best.pt`. Point `VISION_MODEL_PATH=weights/best.pt` in `.env` to activate them automatically.

---

## Docker Run

```bash
docker build -t avatarx-ai-vision .
docker run -p 8001:8001 avatarx-ai-vision
```

## Run Automated Tests

```bash
pytest -v
```
