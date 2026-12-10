"""FastAPI microservice for AvatarX biomedical & municipal waste computer vision."""

import base64
import json
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Dict, List, Optional

from fastapi import FastAPI, File, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from config import get_settings
from detector import WasteDetector
from mapper import BIN_SPECS


settings = get_settings()
detector = WasteDetector(settings)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Preload YOLO weights on startup when configured in auto/yolo mode."""
    detector.ensure_model_loaded()
    yield


app = FastAPI(
    title="AvatarX AI Vision Service",
    description="YOLOv8 + fallback waste classification and roller-scanner WebSocket API.",
    version="1.0.0",
    lifespan=lifespan,
)

if settings.enable_cors:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


class DetectedItem(BaseModel):
    """Single detected waste item mapped to a disposal bin."""

    label: str
    raw_class: str
    confidence: float
    bbox: List[int]
    bin_color: str
    servo_angle: int
    category: str
    disposal_instruction: str


class ClassifyResponse(BaseModel):
    """Shared AvatarX vision classification response schema."""

    request_id: str
    engine: str
    inference_ms: float
    image_size: Dict[str, int]
    primary_bin: str
    primary_servo_angle: int
    primary_disposal_instruction: str
    items: List[DetectedItem]
    annotated_image_base64: Optional[str] = None


@app.get("/health")
def health() -> Dict[str, Any]:
    """Service health and bin configuration check."""
    return {
        "status": "ok",
        "service": "ai-vision",
        "port": settings.port,
        "engine_mode": settings.vision_engine_mode,
        "model_loaded": detector.model is not None,
        "custom_medical_model": detector.is_custom_medical_model,
        "model_error": detector.model_error,
        "bins": {
            color: {"servo_angle": spec.servo_angle, "category": spec.category}
            for color, spec in BIN_SPECS.items()
        },
    }


@app.post("/api/vision/classify", response_model=ClassifyResponse)
async def classify_waste(
    file: UploadFile = File(..., description="Waste image uploaded by staff or roller camera."),
    conf: Optional[float] = Query(default=None, ge=0.05, le=0.99),
    include_image: bool = Query(default=True),
) -> Dict[str, Any]:
    """Classify an uploaded waste image and return bin color, servo angle, and annotations."""
    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        return detector.predict_image_bytes(
            image_bytes=image_bytes,
            conf_threshold=conf,
            include_image=include_image,
            filename_hint=file.filename,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _decode_ws_payload(message: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize binary or JSON/base64 WebSocket frame messages."""
    if message.get("bytes") is not None:
        return {
            "image_bytes": message["bytes"],
            "station_id": "ROLLER-01",
            "conf": None,
            "include_image": True,
            "filename_hint": None,
        }

    text = message.get("text")
    if not text:
        raise ValueError("Empty WebSocket frame.")

    payload = json.loads(text)
    raw_b64 = payload.get("frame_base64") or payload.get("image_base64") or ""
    if "," in raw_b64:
        raw_b64 = raw_b64.split(",", 1)[1]
    if not raw_b64:
        raise ValueError("JSON WebSocket message missing 'frame_base64'.")

    return {
        "image_bytes": base64.b64decode(raw_b64),
        "station_id": payload.get("station_id", "ROLLER-01"),
        "conf": payload.get("conf"),
        "include_image": bool(payload.get("include_image", True)),
        "filename_hint": payload.get("filename"),
    }


@app.websocket("/ws/scanner")
async def scanner_stream(websocket: WebSocket) -> None:
    """Real-time WebSocket stream for baggage-style roller scanner or webcam feeds."""
    await websocket.accept()
    try:
        while True:
            raw_msg = await websocket.receive()
            if raw_msg.get("type") == "websocket.disconnect":
                break

            try:
                parsed = _decode_ws_payload(raw_msg)
                result = detector.predict_image_bytes(
                    image_bytes=parsed["image_bytes"],
                    conf_threshold=parsed["conf"],
                    include_image=parsed["include_image"],
                    filename_hint=parsed["filename_hint"],
                )
                result["station_id"] = parsed["station_id"]
                result["timestamp"] = datetime.now(timezone.utc).isoformat()
                await websocket.send_json(result)
            except Exception as exc:
                await websocket.send_json({"error": str(exc)})
    except WebSocketDisconnect:
        return
