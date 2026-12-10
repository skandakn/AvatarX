"""Generate deterministic, realistic sample waste images for all 5 disposal bins."""

from pathlib import Path
import cv2
import numpy as np


SAMPLES_DIR = Path(__file__).resolve().parent / "samples"


def _base_conveyor_bg(width: int = 640, height: int = 480) -> np.ndarray:
    """Create a light neutral roller/table surface background."""
    img = np.full((height, width, 3), (232, 235, 238), dtype=np.uint8)
    for x in range(0, width, 64):
        cv2.line(img, (x, 0), (x, height), (218, 222, 226), 1)
    return img


def make_blooded_cotton(path: Path) -> None:
    img = _base_conveyor_bg()
    cv2.ellipse(img, (320, 240), (140, 95), 12, 0, 360, (252, 252, 252), -1)
    cv2.ellipse(img, (320, 240), (140, 95), 12, 0, 360, (205, 208, 212), 2)
    # Blood stains
    cv2.circle(img, (300, 235), 42, (28, 28, 175), -1)
    cv2.ellipse(img, (345, 250), (35, 24), -25, 0, 360, (35, 35, 195), -1)
    cv2.circle(img, (275, 260), 16, (40, 40, 200), -1)
    cv2.imwrite(str(path), img)


def make_surgical_mask(path: Path) -> None:
    img = _base_conveyor_bg()
    cv2.rectangle(img, (180, 155), (460, 325), (225, 175, 95), -1)
    cv2.rectangle(img, (180, 155), (460, 325), (185, 135, 65), 3)
    for y in (195, 235, 275):
        cv2.line(img, (185, y), (455, y), (175, 125, 60), 2)
    cv2.ellipse(img, (180, 240), (35, 65), 0, 90, 270, (245, 245, 245), 4)
    cv2.ellipse(img, (460, 240), (35, 65), 0, -90, 90, (245, 245, 245), 4)
    cv2.imwrite(str(path), img)


def make_iv_tube(path: Path) -> None:
    img = _base_conveyor_bg()
    # Coiled translucent blue-tinted IV tubing
    cv2.ellipse(img, (315, 245), (135, 105), 0, 0, 360, (220, 170, 80), 14)
    cv2.ellipse(img, (325, 235), (105, 80), 15, 0, 360, (240, 200, 120), 10)
    cv2.rectangle(img, (430, 225), (485, 255), (210, 125, 35), -1)
    cv2.imwrite(str(path), img)


def make_syringe(path: Path) -> None:
    img = _base_conveyor_bg()
    # Long horizontal syringe assembly (high aspect ratio)
    cv2.rectangle(img, (85, 228), (195, 252), (240, 240, 240), -1)
    cv2.rectangle(img, (75, 212), (90, 268), (220, 220, 220), -1)
    cv2.rectangle(img, (195, 216), (405, 264), (248, 248, 250), -1)
    cv2.rectangle(img, (195, 216), (405, 264), (165, 170, 175), 2)
    for x in range(215, 395, 25):
        cv2.line(img, (x, 220), (x, 236), (110, 115, 120), 2)
    cv2.rectangle(img, (405, 230), (435, 250), (30, 145, 225), -1)
    cv2.line(img, (435, 240), (555, 240), (130, 135, 140), 4)
    cv2.imwrite(str(path), img)


def make_vial(path: Path) -> None:
    img = _base_conveyor_bg()
    # Vertical glass vial with metallic crimp cap
    cv2.rectangle(img, (275, 145), (365, 355), (50, 115, 185), -1)
    cv2.rectangle(img, (275, 145), (365, 355), (35, 80, 130), 3)
    cv2.rectangle(img, (295, 115), (345, 145), (200, 205, 210), -1)
    cv2.rectangle(img, (288, 95), (352, 120), (210, 120, 40), -1)
    cv2.rectangle(img, (280, 210), (360, 295), (248, 248, 248), -1)
    cv2.imwrite(str(path), img)


def make_organic(path: Path) -> None:
    img = _base_conveyor_bg()
    # Organic green leaf/peel + kraft paper cup
    cv2.ellipse(img, (320, 240), (120, 75), -20, 0, 360, (55, 165, 65), -1)
    cv2.ellipse(img, (335, 245), (90, 48), 10, 0, 360, (45, 195, 95), -1)
    cv2.imwrite(str(path), img)


def generate_all() -> None:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    make_blooded_cotton(SAMPLES_DIR / "sample_yellow_blooded_cotton.jpg")
    make_surgical_mask(SAMPLES_DIR / "sample_yellow_mask.jpg")
    make_iv_tube(SAMPLES_DIR / "sample_red_iv_tube.jpg")
    make_syringe(SAMPLES_DIR / "sample_white_syringe.jpg")
    make_vial(SAMPLES_DIR / "sample_blue_vial.jpg")
    make_organic(SAMPLES_DIR / "sample_green_organic.jpg")
    print(f"Generated 6 sample images in {SAMPLES_DIR}")


if __name__ == "__main__":
    generate_all()
