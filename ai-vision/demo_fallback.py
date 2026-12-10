"""Lightweight CPU heuristic fallback detector for offline/demo execution."""

from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

from mapper import resolve_bin


FILENAME_CLASS_HINTS: Tuple[Tuple[str, str], ...] = (
    ("syringe", "syringe"),
    ("needle", "needle"),
    ("scalpel", "scalpel"),
    ("blade", "blade"),
    ("blooded", "blooded_cotton"),
    ("cotton", "blooded_cotton"),
    ("gauze", "gauze"),
    ("mask", "surgical_mask"),
    ("iv_tube", "iv_tube"),
    ("tubing", "iv_tube"),
    ("saline", "saline_bottle"),
    ("glove", "gloves"),
    ("vial", "vial"),
    ("ampoule", "ampoule"),
    ("organic", "organic"),
    ("banana", "banana"),
    ("cardboard", "cardboard_box"),
    ("paper", "paper"),
    ("general", "general_waste"),
)


def _extract_foreground_bboxes(image_bgr: np.ndarray) -> List[List[int]]:
    """Segment primary foreground waste object(s) via edge + saturation energy."""
    height, width = image_bgr.shape[:2]
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blurred, 35, 120)

    hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
    sat_mask = (hsv[:, :, 1] > 28).astype(np.uint8) * 255

    # Also capture dark details on white backgrounds (e.g. grey metal, dark caps)
    border_lum = float(np.median(np.concatenate([gray[0, :], gray[-1, :], gray[:, 0], gray[:, -1]])))
    diff_mask = (np.abs(gray.astype(np.float32) - border_lum) > 18).astype(np.uint8) * 255

    combined = cv2.bitwise_or(edges, cv2.bitwise_or(sat_mask, diff_mask))
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (11, 11))
    closed = cv2.morphologyEx(combined, cv2.MORPH_CLOSE, kernel, iterations=2)

    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    min_area = max(400, int(0.015 * width * height))

    boxes: List[Tuple[int, List[int]]] = []
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < min_area:
            continue
        x, y, w, h = cv2.boundingRect(cnt)
        # Skip full-frame border artifacts
        if w > 0.98 * width and h > 0.98 * height:
            continue
        boxes.append((int(area), [int(x), int(y), int(x + w), int(y + h)]))

    boxes.sort(key=lambda item: item[0], reverse=True)
    if boxes:
        return [box for _, box in boxes[:3]]

    # Default centered ROI when background contrast is uniform
    return [[int(0.18 * width), int(0.18 * height), int(0.82 * width), int(0.82 * height)]]


def _classify_roi(
    roi_bgr: np.ndarray,
    bbox: List[int],
    filename_hint: Optional[str],
) -> Tuple[str, float]:
    """Infer waste class from color distribution, aspect ratio, and optional filename hint."""
    hsv = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    total_px = max(1, roi_bgr.shape[0] * roi_bgr.shape[1])

    red_mask = (((h <= 10) | (h >= 165)) & (s > 70) & (v > 45))
    cyan_blue_mask = ((h >= 85) & (h <= 125) & (s > 45) & (v > 50))
    amber_mask = ((h >= 11) & (h <= 28) & (s > 60) & (v > 45))
    green_mask = ((h >= 32) & (h <= 80) & (s > 45) & (v > 45))
    white_mask = ((s < 35) & (v > 205))

    red_ratio = float(np.sum(red_mask)) / total_px
    cyan_blue_ratio = float(np.sum(cyan_blue_mask)) / total_px
    amber_ratio = float(np.sum(amber_mask)) / total_px
    green_ratio = float(np.sum(green_mask)) / total_px
    white_ratio = float(np.sum(white_mask)) / total_px

    box_w = max(1, bbox[2] - bbox[0])
    box_h = max(1, bbox[3] - bbox[1])
    aspect = max(box_w / box_h, box_h / box_w)

    # Check explicit filename hint first if provided (useful for deterministic sample demos)
    if filename_hint:
        stem = Path(filename_hint).stem.lower()
        for token, mapped_label in FILENAME_CLASS_HINTS:
            if token in stem:
                return mapped_label, 0.93

    # Visual heuristic priority
    if red_ratio > 0.04 and white_ratio > 0.12:
        return "blooded_cotton", min(0.94, 0.78 + red_ratio)
    if aspect >= 2.8 and white_ratio > 0.08 and green_ratio < 0.15:
        return "syringe", 0.89
    if green_ratio > 0.08 or amber_ratio > 0.18:
        if amber_ratio > 0.15 and box_h >= box_w:
            return "vial", 0.86
        return "organic", 0.84
    if cyan_blue_ratio > 0.14:
        # Coiled tubing leaves hollow background interior inside its bounding box,
        # whereas a surgical mask is mostly solid blue/cyan across the ROI.
        if cyan_blue_ratio < 0.40 and aspect < 1.8:
            return "iv_tube", 0.85
        if box_h > box_w * 1.15:
            return "vial", 0.86
        return "surgical_mask", 0.87
    if red_ratio > 0.08:
        return "blooded_cotton", 0.85

    return "general_waste", 0.76


def run_fallback_detection(
    image_bgr: np.ndarray,
    conf_threshold: float = 0.25,
    filename_hint: Optional[str] = None,
) -> List[Dict]:
    """Run lightweight CV segmentation + classification without external weights."""
    bboxes = _extract_foreground_bboxes(image_bgr)
    detections: List[Dict] = []

    for idx, bbox in enumerate(bboxes):
        x1, y1, x2, y2 = bbox
        roi = image_bgr[y1:y2, x1:x2]
        if roi.size == 0:
            continue

        # Only apply filename hint to the primary (largest) contour
        hint = filename_hint if idx == 0 else None
        raw_label, conf = _classify_roi(roi, bbox, hint)
        if conf < conf_threshold:
            continue

        spec = resolve_bin(raw_label)
        detections.append(
            {
                "label": raw_label,
                "raw_class": raw_label,
                "confidence": round(float(conf), 4),
                "bbox": bbox,
                "bin_color": spec.bin_color,
                "servo_angle": spec.servo_angle,
                "category": spec.category,
                "disposal_instruction": spec.disposal_instruction,
            }
        )

    return detections
