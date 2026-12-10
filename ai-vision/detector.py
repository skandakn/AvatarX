"""Unified YOLOv8 + fallback waste detector and frame annotator."""

import base64
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from config import Settings
from demo_fallback import run_fallback_detection
from mapper import BIN_SPECS, CLASS_TO_BIN, get_bin_priority_rank, normalize_label, resolve_bin


# COCO classes irrelevant to waste sorting (ignored when running stock yolov8n.pt)
IGNORED_COCO_CLASSES = {
    "person",
    "dining_table",
    "chair",
    "couch",
    "bed",
    "tv",
    "laptop",
    "keyboard",
    "mouse",
    "tie",
    "handbag",
    "suitcase",
}

MEDICAL_NATIVE_CLASSES = {
    "syringe",
    "blooded_cotton",
    "blood_cotton",
    "vial",
    "iv_tube",
    "iv_tubing",
    "mask",
    "surgical_mask",
    "gloves",
    "scalpel",
    "ampoule",
}


class WasteDetector:
    """Thread-safe waste detector supporting Ultralytics YOLOv8n and heuristic fallback."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.model: Any = None
        self.model_error: Optional[str] = None
        self.is_custom_medical_model = False
        self._load_attempted = False

    def ensure_model_loaded(self) -> bool:
        """Lazily load Ultralytics YOLO weights unless fallback-only mode is configured."""
        if self.settings.vision_engine_mode.lower() == "fallback":
            return False
        if self._load_attempted:
            return self.model is not None

        self._load_attempted = True
        try:
            from ultralytics import YOLO

            model_path = self.settings.vision_model_path
            candidate = Path(model_path)
            if not candidate.is_absolute():
                local_candidate = Path(__file__).resolve().parent / model_path
                if local_candidate.exists():
                    model_path = str(local_candidate)

            self.model = YOLO(model_path)
            names = {normalize_label(str(v)) for v in (self.model.names or {}).values()}
            self.is_custom_medical_model = bool(names & MEDICAL_NATIVE_CLASSES)
            return True
        except Exception as exc:  # pragma: no cover - graceful offline degradation
            self.model_error = str(exc)
            self.model = None
            return False

    def _run_yolo(self, image_bgr: np.ndarray, conf_threshold: float) -> List[Dict[str, Any]]:
        """Run Ultralytics YOLOv8 inference and map detections to bin taxonomy."""
        if not self.ensure_model_loaded() or self.model is None:
            return []

        results = self.model.predict(
            source=image_bgr,
            conf=conf_threshold,
            iou=self.settings.iou_threshold,
            verbose=False,
        )
        if not results:
            return []

        result = results[0]
        names = result.names or {}
        detections: List[Dict[str, Any]] = []

        for box in result.boxes:
            cls_id = int(box.cls[0].item())
            conf = float(box.conf[0].item())
            raw_name = str(names.get(cls_id, f"class_{cls_id}"))
            norm_name = normalize_label(raw_name)

            # When running stock COCO yolov8n.pt, skip background human/furniture classes
            if not self.is_custom_medical_model and norm_name in IGNORED_COCO_CLASSES:
                continue
            if not self.is_custom_medical_model and norm_name not in CLASS_TO_BIN:
                continue

            x1, y1, x2, y2 = [int(round(v)) for v in box.xyxy[0].tolist()]
            spec = resolve_bin(raw_name)
            detections.append(
                {
                    "label": norm_name,
                    "raw_class": raw_name,
                    "confidence": round(conf, 4),
                    "bbox": [x1, y1, x2, y2],
                    "bin_color": spec.bin_color,
                    "servo_angle": spec.servo_angle,
                    "category": spec.category,
                    "disposal_instruction": spec.disposal_instruction,
                }
            )

        return detections

    @staticmethod
    def _annotate_image(image_bgr: np.ndarray, items: List[Dict[str, Any]]) -> str:
        """Draw color-coded bounding boxes and return base64 JPEG data URL."""
        canvas = image_bgr.copy()
        for item in items:
            x1, y1, x2, y2 = item["bbox"]
            bin_color = item["bin_color"]
            bgr = BIN_SPECS[bin_color].bgr_color

            cv2.rectangle(canvas, (x1, y1), (x2, y2), bgr, 3)
            tag = f"{item['label']} -> {bin_color} ({item['confidence']:.0%})"
            (tw, th), _ = cv2.getTextSize(tag, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
            label_y = max(th + 10, y1)
            cv2.rectangle(canvas, (x1, label_y - th - 10), (x1 + tw + 12, label_y), bgr, -1)

            text_color = (20, 20, 20) if bin_color in {"YELLOW", "WHITE"} else (255, 255, 255)
            cv2.putText(
                canvas,
                tag,
                (x1 + 6, label_y - 6),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                text_color,
                2,
                cv2.LINE_AA,
            )

        ok, encoded = cv2.imencode(".jpg", canvas, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
        if not ok:
            return ""
        b64 = base64.b64encode(encoded.tobytes()).decode("ascii")
        return f"data:image/jpeg;base64,{b64}"

    @staticmethod
    def decode_image_bytes(image_bytes: bytes) -> np.ndarray:
        """Decode JPEG/PNG bytes into OpenCV BGR array."""
        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        image_bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if image_bgr is None:
            raise ValueError("Unable to decode uploaded image bytes.")
        return image_bgr

    def predict_image_bytes(
        self,
        image_bytes: bytes,
        conf_threshold: Optional[float] = None,
        include_image: bool = True,
        filename_hint: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Classify image bytes using YOLO or demo fallback and return contract payload."""
        start = time.perf_counter()
        image_bgr = self.decode_image_bytes(image_bytes)
        conf = conf_threshold if conf_threshold is not None else self.settings.conf_threshold
        mode = self.settings.vision_engine_mode.lower()

        engine_used = "yolov8n"
        items: List[Dict[str, Any]] = []

        if mode in {"auto", "yolo"}:
            items = self._run_yolo(image_bgr, conf)

        if not items and mode in {"auto", "fallback"}:
            engine_used = "demo_fallback"
            items = run_fallback_detection(
                image_bgr,
                conf_threshold=conf,
                filename_hint=filename_hint,
            )

        # Pick highest-risk bin when multiple objects appear on the belt/photo
        if items:
            primary_item = max(
                items,
                key=lambda item: (get_bin_priority_rank(item["bin_color"]), item["confidence"]),
            )
            primary_bin = primary_item["bin_color"]
            primary_angle = primary_item["servo_angle"]
            primary_instruction = primary_item["disposal_instruction"]
        else:
            default_spec = resolve_bin("general_waste")
            primary_bin = default_spec.bin_color
            primary_angle = default_spec.servo_angle
            primary_instruction = default_spec.disposal_instruction

        annotated = self._annotate_image(image_bgr, items) if include_image else None
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)

        return {
            "request_id": uuid.uuid4().hex[:12],
            "engine": engine_used,
            "inference_ms": elapsed_ms,
            "image_size": {"width": int(image_bgr.shape[1]), "height": int(image_bgr.shape[0])},
            "primary_bin": primary_bin,
            "primary_servo_angle": primary_angle,
            "primary_disposal_instruction": primary_instruction,
            "items": items,
            "annotated_image_base64": annotated,
        }
