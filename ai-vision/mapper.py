"""Biomedical and municipal waste taxonomy mapping to bin colors and servo angles."""

from dataclasses import dataclass
from typing import Dict, Tuple


@dataclass(frozen=True)
class BinSpec:
    """Target disposal bin specification."""

    bin_color: str
    servo_angle: int
    category: str
    disposal_instruction: str
    bgr_color: Tuple[int, int, int]


BIN_SPECS: Dict[str, BinSpec] = {
    "YELLOW": BinSpec(
        bin_color="YELLOW",
        servo_angle=35,
        category="Infectious & Blood-Contaminated Waste",
        disposal_instruction=(
            "Deposit in YELLOW non-chlorinated biohazard bag for incineration or "
            "deep burial/autoclave treatment. Wear gloves; do not compress."
        ),
        bgr_color=(0, 215, 255),
    ),
    "RED": BinSpec(
        bin_color="RED",
        servo_angle=80,
        category="Contaminated Recyclable Plastics & Tubing",
        disposal_instruction=(
            "Place in RED autoclaveable biohazard bin for thermal disinfection "
            "and shredding before plastic recycling. Do not incinerate."
        ),
        bgr_color=(45, 45, 235),
    ),
    "WHITE": BinSpec(
        bin_color="WHITE",
        servo_angle=125,
        category="Sharps (Needles, Syringes, Blades)",
        disposal_instruction=(
            "Drop directly into puncture-proof, leak-proof WHITE translucent sharps "
            "container. Never recap, bend, or break needles by hand."
        ),
        bgr_color=(245, 245, 245),
    ),
    "BLUE": BinSpec(
        bin_color="BLUE",
        servo_angle=160,
        category="Medical Glassware, Vials & Ampoules",
        disposal_instruction=(
            "Place in puncture-proof BLUE cardboard box/container for disinfection "
            "and glass recycling. Keep cytotoxic vials separate."
        ),
        bgr_color=(235, 130, 30),
    ),
    "GREEN": BinSpec(
        bin_color="GREEN",
        servo_angle=10,
        category="General & Biodegradable Non-Hazardous Waste",
        disposal_instruction=(
            "Dispose in GREEN general/biodegradable municipal stream. Confirm no "
            "blood or body-fluid contamination before discarding."
        ),
        bgr_color=(60, 185, 65),
    ),
}

# Maps normalized medical-waste classes (manjunathsept11, Roboflow MedWaste),
# general-waste classes (boss4848/waste-detection), and COCO fallback classes
# to standardized bin colors.
CLASS_TO_BIN: Dict[str, str] = {
    # YELLOW — Infectious / blood-contaminated
    "blooded_cotton": "YELLOW",
    "blood_cotton": "YELLOW",
    "cotton": "YELLOW",
    "gauze": "YELLOW",
    "bandage": "YELLOW",
    "dressing": "YELLOW",
    "mask": "YELLOW",
    "face_mask": "YELLOW",
    "surgical_mask": "YELLOW",
    "ppe_suit": "YELLOW",
    "swab": "YELLOW",
    "biohazard_bag": "YELLOW",
    "anatomical_waste": "YELLOW",
    "hazardous_medical": "YELLOW",
    # RED — Recyclable contaminated plastics & rubber
    "iv_tube": "RED",
    "iv_tubing": "RED",
    "iv_bag": "RED",
    "saline_bottle": "RED",
    "plastic_syringe_body": "RED",
    "catheter": "RED",
    "gloves": "RED",
    "latex_gloves": "RED",
    "nitrile_gloves": "RED",
    "plastic_bottle": "RED",
    "plastic_bottle_cap": "RED",
    "plastic_bag": "RED",
    "plastic_cup": "RED",
    "plastic_cup_lid": "RED",
    "plastic_box": "RED",
    "scrap_plastic": "RED",
    "straw": "RED",
    "plastic_cultery": "RED",
    "plastic_cutlery": "RED",
    "bottle": "RED",
    "cup": "RED",
    # WHITE — Sharps
    "syringe": "WHITE",
    "needle": "WHITE",
    "scalpel": "WHITE",
    "blade": "WHITE",
    "surgical_blade": "WHITE",
    "lancet": "WHITE",
    "sharps": "WHITE",
    "scissors": "WHITE",
    "knife": "WHITE",
    # BLUE — Glassware / vials / ampoules
    "vial": "BLUE",
    "medicine_vial": "BLUE",
    "glass_vial": "BLUE",
    "ampoule": "BLUE",
    "glass_bottle": "BLUE",
    "glassware": "BLUE",
    "wine_glass": "BLUE",
    "test_tube": "BLUE",
    "medicine_bottle": "BLUE",
    # GREEN — General / biodegradable / clean paper-cardboard municipal waste
    "general_waste": "GREEN",
    "organic": "GREEN",
    "biodegradable": "GREEN",
    "food_waste": "GREEN",
    "banana": "GREEN",
    "apple": "GREEN",
    "orange": "GREEN",
    "sandwich": "GREEN",
    "cardboard": "GREEN",
    "cardboard_box": "GREEN",
    "cardboard_bowl": "GREEN",
    "paper": "GREEN",
    "scrap_paper": "GREEN",
    "reuseable_paper": "GREEN",
    "book": "GREEN",
    "stick": "GREEN",
    "can": "GREEN",
    "snack_bag": "GREEN",
    "bowl": "GREEN",
    # Non-medical hazardous from boss4848 mapped to safe isolation (YELLOW/RED)
    "battery": "YELLOW",
    "chemical_spray_can": "YELLOW",
    "chemical_plastic_bottle": "RED",
    "chemical_plastic_gallon": "RED",
    "light_bulb": "BLUE",
    "paint_bucket": "YELLOW",
}

# Keyword heuristics when a fine-tuned model emits unseen compound class names
KEYWORD_TO_BIN: Tuple[Tuple[str, str], ...] = (
    ("syringe", "WHITE"),
    ("needle", "WHITE"),
    ("sharp", "WHITE"),
    ("scalpel", "WHITE"),
    ("blade", "WHITE"),
    ("lancet", "WHITE"),
    ("vial", "BLUE"),
    ("ampoul", "BLUE"),
    ("glass", "BLUE"),
    ("blood", "YELLOW"),
    ("cotton", "YELLOW"),
    ("gauze", "YELLOW"),
    ("dress", "YELLOW"),
    ("mask", "YELLOW"),
    ("swab", "YELLOW"),
    ("infect", "YELLOW"),
    ("iv_", "RED"),
    ("tube", "RED"),
    ("tubing", "RED"),
    ("saline", "RED"),
    ("glove", "RED"),
    ("catheter", "RED"),
    ("plastic", "RED"),
    ("bottle", "RED"),
)


def normalize_label(raw_label: str) -> str:
    """Normalize raw model label to lowercase snake_case."""
    return raw_label.strip().lower().replace("-", "_").replace(" ", "_")


def resolve_bin(raw_label: str) -> BinSpec:
    """Resolve a detected object label to its standardized BinSpec."""
    normalized = normalize_label(raw_label)
    if normalized in CLASS_TO_BIN:
        return BIN_SPECS[CLASS_TO_BIN[normalized]]

    for keyword, bin_color in KEYWORD_TO_BIN:
        if keyword in normalized:
            return BIN_SPECS[bin_color]

    return BIN_SPECS["GREEN"]


def get_bin_priority_rank(bin_color: str) -> int:
    """Return safety priority (sharps/infectious take precedence on multi-item loads)."""
    priority = {"WHITE": 5, "YELLOW": 4, "RED": 3, "BLUE": 2, "GREEN": 1}
    return priority.get(bin_color, 0)
